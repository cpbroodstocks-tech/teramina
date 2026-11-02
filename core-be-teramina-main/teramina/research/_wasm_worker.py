"""Trusted standalone worker. Guest code runs only inside the WASM interpreter."""
import json
import resource
import sys
import threading

from micropython_wasm import default_wasm_path
from wasmtime import Config, Engine, ExitTrap, Linker, Module, Store, Trap, WasiConfig


def execute(packet):
    resource.setrlimit(resource.RLIMIT_CPU, (6, 7))
    config = Config()
    config.consume_fuel = True
    config.epoch_interruption = True
    config.wasm_exceptions = True
    config.max_wasm_stack = 256 * 1024
    engine = Engine(config)
    store = Store(engine)
    store.set_limits(memory_size=32 * 1024 * 1024, instances=1, memories=1, tables=8, table_elements=10000)
    store.set_fuel(packet["fuel"])
    store.set_epoch_deadline(1)
    streams = {"stdout": bytearray(), "stderr": bytearray()}
    overflow = [False]
    def capture(name):
        def write(data):
            if sum(len(buffer) for buffer in streams.values()) + len(data) > 256 * 1024:
                overflow[0] = True
                engine.increment_epoch()
                return -1
            streams[name].extend(data)
            return len(data)
        return write
    wasi = WasiConfig()
    wasi.argv = ["micropython", "-c", packet["program"]]
    wasi.env = []
    wasi.stdout_custom = capture("stdout")
    wasi.stderr_custom = capture("stderr")
    store.set_wasi(wasi)  # No inherited streams, preopened directories or network capabilities.
    linker = Linker(engine)
    linker.define_wasi()
    module = Module.from_file(engine, str(default_wasm_path()))
    def deny_host(*args):
        raise Trap("Host callbacks are disabled")
    for entry in module.imports:
        if entry.module == "micropython_wasm":
            linker.define_func(entry.module, entry.name, entry.type, deny_host)
    timer = threading.Timer(4, engine.increment_epoch)
    timer.daemon = True
    timer.start()
    try:
        linker.instantiate(store, module).exports(store)["_start"](store)
    except ExitTrap as exc:
        if exc.code:
            raise ValueError("Guest exited unsuccessfully") from exc
    finally:
        timer.cancel()
        timer.join()
    if overflow[0]:
        raise ValueError("Guest output limit exceeded")
    if streams["stderr"]:
        raise ValueError("Guest reported an error")
    return {"stdout": streams["stdout"].decode("utf-8"), "fuel_used": packet["fuel"] - store.get_fuel()}


if __name__ == "__main__":
    try:
        print(json.dumps(execute(json.loads(sys.stdin.read(512 * 1024)))))
    except Exception as exc:
        print(json.dumps({"error": f"Sandbox execution failed: {type(exc).__name__}"}))

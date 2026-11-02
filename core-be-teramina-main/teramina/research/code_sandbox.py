"""Host boundary for source artifacts: no eval/exec of candidate code in Python."""
import ast
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

MAX_SOURCE_BYTES = 16000
FUEL_PER_CALL = 100000000
WORKER = Path(__file__).with_name("_wasm_worker.py")


def validate_source(source):
    if not isinstance(source, str) or not source.strip() or len(source.encode()) > MAX_SOURCE_BYTES:
        raise ValueError("Agent source must be non-empty Python of at most 16,000 bytes")
    try:
        tree = ast.parse(source)
    except (SyntaxError, RecursionError) as exc:
        raise ValueError("Invalid Python agent source") from exc
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    if not {"solve", "propose"}.issubset(functions):
        raise ValueError("Agent source must define solve(task) and propose(source, feedback, count, generation, seed)")
    return source


def sandbox_provenance():
    from micropython_wasm import default_wasm_path
    return {"runtime": "micropython-wasm", "packages": {name: importlib.metadata.version(name) for name in ("micropython-wasm", "wasmtime")},
            "python": platform.python_version(),
            "artifact_sha256": hashlib.sha256(default_wasm_path().read_bytes()).hexdigest(),
            "worker_sha256": hashlib.sha256(WORKER.read_bytes()).hexdigest(),
            "linear_memory_bytes": 32 * 1024 * 1024, "fuel_per_call": FUEL_PER_CALL,
            "wall_seconds_per_call": 8, "output_bytes_per_call": 256 * 1024,
            "host_filesystem": False, "network": False, "host_callbacks": False}


def run_agent(source, operation, payload, *, timeout=8, fuel=FUEL_PER_CALL):
    validate_source(source)
    if operation not in {"solve", "propose"}:
        raise ValueError("Unknown agent operation")
    encoded = json.dumps(payload, allow_nan=False)
    if len(encoded.encode()) > 128 * 1024:
        raise ValueError("Sandbox input exceeds 128 KB")
    invocation = "[ns['solve'](task) for task in payload]" if operation == "solve" else "ns['propose'](source, **payload)"
    program = f"import json\nsource = {source!r}\npayload = json.loads({encoded!r})\nns = {{}}\nexec(source, ns)\nprint(json.dumps({invocation}))"
    started = time.monotonic()
    try:
        process = subprocess.run([sys.executable, "-I", str(WORKER)],
            input=json.dumps({"program": program, "fuel": fuel}), capture_output=True, text=True,
            timeout=min(8, timeout), env={"PATH": os.defpath, "LANG": "C.UTF-8"}, close_fds=True)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Sandbox wall time exhausted") from exc
    try:
        packet = json.loads(process.stdout)
        if process.returncode or packet.get("error"):
            raise ValueError(packet.get("error", "Sandbox worker exited unsuccessfully"))
        result = json.loads(packet["stdout"])
    except (KeyError, json.JSONDecodeError) as exc:
        raise ValueError("Sandbox returned invalid JSON") from exc
    return result, {"fuel_used": packet["fuel_used"], "elapsed_seconds": time.monotonic() - started}

"""Build, test and install a repository-independent app for this Mac."""
import fcntl
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "desktop/dist"
APP = Path.home() / "Applications/Teramina.app"


def copy_runtime(destination, binaries):
    """Copy only application inputs, never the backend workspace or its secrets."""
    backend = destination / "core-be-teramina-main"
    backend.mkdir(parents=True)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".env", ".env.*", "*.pem", "*.key", "*firebase-adminsdk*", "*credentials*.json")
    shutil.copytree(ROOT / "core-be-teramina-main/teramina", backend / "teramina", ignore=ignore)
    for name in ("manage.py", ".env.example"):
        shutil.copy2(ROOT / "core-be-teramina-main" / name, backend / name)
    desktop = destination / "desktop"
    desktop.mkdir()
    for name in ("runtime.py", "settings.py"):
        shutil.copy2(ROOT / "desktop" / name, desktop / name)
    shutil.copytree(DIST / "web", desktop / "dist/web")
    binary_directory = destination / "bin"
    binary_directory.mkdir()
    for name, source in binaries.items():
        shutil.copy2(source, binary_directory / name)
    (desktop / "dist/paths.json").write_text(json.dumps({name: f"bin/{name}" for name in binaries}))
    # Recreate the venv at its destination; copying the source venv would retain
    # scripts and activation paths pointing back into the repository.
    source_python = ROOT / "core-be-teramina-main/.venv/bin/python"
    subprocess.run([str(source_python), "-m", "venv", "--without-pip", str(backend / ".venv")], check=True)
    version = subprocess.check_output([str(source_python), "-c", "import sys; print(f'python{sys.version_info.major}.{sys.version_info.minor}')"], text=True).strip()
    packages = Path("lib") / version / "site-packages"
    shutil.copytree(ROOT / "core-be-teramina-main/.venv" / packages,
                    backend / ".venv" / packages, dirs_exist_ok=True, ignore=ignore)


def activate(candidate):
    backup = APP.with_name(f"Teramina.previous-{time.time_ns()}.app")
    if APP.exists():
        APP.rename(backup)
    try:
        candidate.rename(APP)
    except Exception:
        if backup.exists():
            backup.rename(APP)
        raise
    return backup if backup.exists() else None


def main():
    python = ROOT / "core-be-teramina-main/.venv/bin/python"
    local_redis = DIST / "deps/redis-7.2.16/src/redis-server"
    binaries = {"mongod": shutil.which("mongod"),
                "redis": shutil.which("redis-server") or (str(local_redis) if local_redis.exists() else None),
                "node": shutil.which("node")}
    if not python.exists() or not all(binaries.values()):
        raise SystemExit("Install the backend .venv, Node, MongoDB and Redis first. See desktop/README.md.")
    if shutil.disk_usage(APP.parent).free < 2 * 1024**3:
        raise SystemExit("At least 2 GB of free space is required to stage this app safely.")
    DIST.mkdir(parents=True, exist_ok=True)
    env = {key: value for key, value in os.environ.items() if not key.startswith("VITE_")}
    env["VITE_ENDPOINT"] = "http://127.0.0.1:18000/api"
    subprocess.run(["yarn", "vite", "build", "--config", "../desktop/vite.config.mjs"],
                   cwd=ROOT / "fe-teramina-main", env=env, check=True)
    candidate = Path(tempfile.mkdtemp(prefix=".Teramina-candidate-", suffix=".app", dir=APP.parent))
    try:
        executable = candidate / "Contents/MacOS"
        resources = candidate / "Contents/Resources"
        executable.mkdir(parents=True)
        resources.mkdir(parents=True)
        copy_runtime(resources / "runtime", binaries)
        subprocess.run(["swiftc", str(ROOT / "desktop/Teramina.swift"), str(ROOT / "desktop/main.swift"),
                        "-o", str(executable / "Teramina"), "-framework", "Cocoa", "-framework", "WebKit"], check=True)
        with (candidate / "Contents/Info.plist").open("wb") as stream:
            plistlib.dump({"CFBundleExecutable": "Teramina", "CFBundleIdentifier": "local.teramina.desktop",
                          "CFBundleName": "Teramina", "CFBundlePackageType": "APPL", "CFBundleVersion": "2",
                          "NSHighResolutionCapable": True,
                          "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True}}, stream)
        (resources / "paths.json").write_text(json.dumps({
            "python": "runtime/core-be-teramina-main/.venv/bin/python", "runtime": "runtime/desktop/runtime.py"}))
        # Relocation catches embedded build-directory paths before replacing the app.
        relocated = candidate.with_name(candidate.name.replace("candidate", "verified"))
        candidate.rename(relocated)
        candidate = relocated
        if APP.exists():
            subprocess.run(["osascript", "-e", f"tell application {json.dumps(str(APP))} to quit"], check=True)
        lock_path = Path.home() / "Library/Application Support/Teramina/runtime.lock"
        with lock_path.open("a") as lock:
            deadline = time.monotonic() + 60
            while True:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() > deadline:
                        raise RuntimeError("Teramina has not finished shutting down; the current app was not replaced.")
                    time.sleep(.25)
        subprocess.run([str(python), str(ROOT / "desktop/test_native.py"), "--app", str(candidate)], check=True)
        backup = activate(candidate)
        print(f"Installed {APP}. Previous app retained at {backup}", flush=True)
        subprocess.run(["open", str(APP)], check=True)
    finally:
        if candidate.exists():
            shutil.rmtree(candidate)


if __name__ == "__main__":
    main()

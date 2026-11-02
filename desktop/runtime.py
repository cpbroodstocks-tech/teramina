"""Own the local services for one desktop session; never attach to existing ports."""
import functools
import http.server
import json
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
DATA = Path.home() / "Library/Application Support/Teramina"
PORTS = (28117, 16379, 18000, 15173)


def environment():
    from dotenv import dotenv_values
    env = {key: value for key, value in os.environ.items()
           if key in {"HOME", "PATH", "TMPDIR", "USER", "LOGNAME"}}
    # Block implicit loading of the existing development/cloud configuration.
    for key in {**dotenv_values(ROOT / "core-be-teramina-main/.env.example"),
                **dotenv_values(ROOT / "core-be-teramina-main/.env")}:
        env[key] = ""
    env["PYTHON_DOTENV_DISABLED"] = "1"
    secret_file = DATA / "secrets.json"
    if not secret_file.exists():
        secret_file.write_text(json.dumps({key: secrets.token_urlsafe(48) for key in (
            "DJANGO_SECRET_KEY", "JWT_SECRET_KEY")}))
        secret_file.chmod(0o600)
    env.update(json.loads(secret_file.read_text()))
    env.update({
        "DJANGO_SETTINGS_MODULE": "desktop.settings", "DJANGO_DEBUG": "False",
        "DJANGO_ALLOWED_HOSTS": "127.0.0.1", "DJANGO_SECURE_SSL_REDIRECT": "False",
        "CORS_ALLOWED_ORIGINS": "http://127.0.0.1:15173",
        "CSRF_TRUSTED_ORIGINS": "http://127.0.0.1:15173",
        "MONGODB_URI": "mongodb://127.0.0.1:28117/teramina_desktop",
        "CELERY_BROKER_URL": "redis://127.0.0.1:16379/0",
        "CELERY_RESULT_BACKEND": "redis://127.0.0.1:16379/0",
        "CACHE_REDIS_URL": "redis://127.0.0.1:16379/1",
        "CELERY_BEAT_SCHEDULER": "celery.beat:PersistentScheduler",
        "SENTRY_DSN": "", "DEV_BYPASS_TOKEN": "",
        "TERAMINA_DESKTOP_DATA": str(DATA),
        "PYTHONPATH": os.pathsep.join((str(ROOT), str(ROOT / "core-be-teramina-main"))),
        "MPLCONFIGDIR": str(DATA / "matplotlib"),
        "LANG": "en_US.UTF-8", "LC_ALL": "en_US.UTF-8",
    })
    return env


class Frontend(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if not Path(self.translate_path(self.path)).is_file() and "." not in self.path.rsplit("/", 1)[-1]:
            self.path = "/index.html"
        super().do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


def main():
    import fcntl
    DATA.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.umask(0o077)
    lock = (DATA / "runtime.lock").open("w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    ready = DATA / "ready.json"
    ready.unlink(missing_ok=True)
    children = []
    server = None

    def stop(*_):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    env = environment()
    binaries = json.loads((ROOT / "desktop/dist/paths.json").read_text())
    binaries = {name: str(ROOT / path) for name, path in binaries.items()}
    env["PATH"] = str(Path(binaries["node"]).parent) + os.pathsep + env.get("PATH", "/usr/bin:/bin")

    def start(name, args):
        log = (DATA / f"{name}.log").open("a")
        child = subprocess.Popen(args, cwd=ROOT / "core-be-teramina-main", env=env,
                                 stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        log.close()
        children.append(child)
        return child

    def wait_for(check):
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if any(child.poll() is not None for child in children):
                raise RuntimeError(f"A local service stopped. See logs in {DATA}")
            try:
                if check():
                    return
            except Exception:
                pass
            time.sleep(0.25)
        raise RuntimeError("Local service did not become ready")

    try:
        for port in PORTS:
            with socket.socket() as probe:
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                probe.bind(("127.0.0.1", port))
                probe.listen(1)
        (DATA / "mongo").mkdir(exist_ok=True)
        (DATA / "redis").mkdir(exist_ok=True)
        start("mongo", [binaries["mongod"], "--bind_ip", "127.0.0.1", "--port", "28117",
                        "--dbpath", str(DATA / "mongo"), "--wiredTigerCacheSizeGB", "0.25"])
        start("redis", [binaries["redis"], "--bind", "127.0.0.1", "--port", "16379",
                        "--dir", str(DATA / "redis"), "--appendonly", "yes"])
        from pymongo import MongoClient
        import redis
        mongo = MongoClient(env["MONGODB_URI"], serverSelectionTimeoutMS=500)
        wait_for(lambda: mongo.admin.command("ping"))
        mongo.close()
        wait_for(lambda: redis.Redis(port=16379).ping())
        os.environ.clear()
        os.environ.update(env)
        sys.path[:0] = [str(ROOT), str(ROOT / "core-be-teramina-main")]
        import django
        django.setup()
        from teramina.user.models.user_model import User
        from teramina.authentication.services.token_service import create_session_tokens
        user = User.objects(email="owner@teramina.local").first()
        if user is None:
            user = User(email="owner@teramina.local", name="Local Owner", role_user="admin").save()
        tokens = create_session_tokens(user)
        start("backend", [sys.executable, "manage.py", "runserver", "127.0.0.1:18000", "--noreload"])
        def healthy():
            with urllib.request.urlopen("http://127.0.0.1:18000/health/", timeout=2) as response:
                return response.status == 200
        wait_for(healthy)
        start("worker", [sys.executable, "-m", "celery", "-A", "teramina", "worker",
                         "--loglevel=warning", "--pool=solo"])
        start("beat", [sys.executable, "-m", "celery", "-A", "teramina", "beat",
                       "--loglevel=warning", f"--schedule={DATA / 'celerybeat'}", "--pidfile="])
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 15173), functools.partial(
            Frontend, directory=str(ROOT / "desktop/dist/web")))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        temporary = DATA / "ready.tmp"
        temporary.write_text(json.dumps({**tokens, "pid": str(os.getpid())}))
        temporary.replace(ready)
        while True:
            if any(child.poll() is not None for child in children):
                raise RuntimeError("A local service stopped; reopen Teramina and check its logs.")
            time.sleep(1)
    finally:
        ready.unlink(missing_ok=True)
        if server:
            server.shutdown()
        for child in reversed(children):
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait()


if __name__ == "__main__":
    main()

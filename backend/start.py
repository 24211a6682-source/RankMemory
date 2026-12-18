"""Production entrypoint: configures optional CA file, colocated private analyzer, and Uvicorn."""
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"


def _prepare_ca_file() -> None:
    pem = os.environ.get("DATABASE_CA_PEM", "").strip()
    if pem and not os.environ.get("DATABASE_CA_FILE"):
        normalized = pem.replace("\\n", "\n")
        fd, path = tempfile.mkstemp(prefix="rankmemory-ca-", suffix=".crt")
        os.chmod(path, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(normalized)
        os.environ["DATABASE_CA_FILE"] = path


def _wait_for_analyzer(token: str, proc: subprocess.Popen) -> None:
    req = Request("http://127.0.0.1:8001/health", headers={"Authorization": f"Bearer {token}"})
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"Colocated analyzer exited early with code {proc.returncode}")
        try:
            with urlopen(req, timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.25)
    raise RuntimeError("Colocated analyzer failed health check")


def _stop_analyzer(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def main() -> int:
    # Uvicorn replays captured signals after graceful shutdown. Unwind finally.
    def shutdown(_signum, _frame):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    _prepare_ca_file()
    os.environ.setdefault("RM_ENV", "production")
    port = int(os.environ.get("PORT", "8000"))
    host = os.environ.get("RM_BIND_HOST", "0.0.0.0")

    analyzer_proc: subprocess.Popen | None = None
    if os.environ.get("RM_AUDIT_MODE") == "real" and os.environ.get("RM_COLOCATE_ANALYZER", "1") == "1":
        token = os.environ.get("RM_AUDIT_TOKEN") or secrets.token_urlsafe(48)
        os.environ["RM_AUDIT_TOKEN"] = token
        os.environ["RM_DEV_LOOPBACK"] = "1"
        os.environ["RM_AUDIT_ORIGIN"] = "http://127.0.0.1:8001"
        if not os.environ.get("RM_ANALYZER_HOSTS") and os.environ.get("RM_AUDIT_TARGET"):
            target = os.environ["RM_AUDIT_TARGET"].removeprefix("https://").rstrip("/")
            os.environ["RM_ANALYZER_HOSTS"] = target

        env = {key: os.environ[key] for key in (
            "PATH", "SYSTEMROOT", "TEMP", "TMP", "LANG", "PYTHONUNBUFFERED",
            "RM_AUDIT_TOKEN", "RM_ANALYZER_HOSTS",
        ) if key in os.environ}
        env["PYTHONPATH"] = f"{BACKEND}{os.pathsep}{ROOT}"
        analyzer_proc = subprocess.Popen(
            [
                sys.executable, "-B", "-m", "uvicorn", "analyzer.api:app",
                "--host", "127.0.0.1", "--port", "8001", "--no-access-log",
            ],
            cwd=str(ROOT),
            env=env,
        )
        try:
            _wait_for_analyzer(token, analyzer_proc)
        except BaseException:
            _stop_analyzer(analyzer_proc)
            raise

    try:
        import uvicorn
        uvicorn.run("api:app", host=host, port=port, proxy_headers=True)
    finally:
        if analyzer_proc is not None:
            _stop_analyzer(analyzer_proc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

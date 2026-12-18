"""Launch and stop the MiniCase app on a free port with an isolated database."""

import os
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Service:
    base_url: str
    db_path: Path
    log_path: Path
    process: subprocess.Popen


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _log_tail(path: Path, lines: int = 40) -> str:
    try:
        return "\n".join(path.read_text(errors="replace").splitlines()[-lines:])
    except OSError:
        return "(no log)"


@contextmanager
def running_service(work_dir: Path, *, coverage: bool = True, startup_timeout: float = 30.0):
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    db_path = work_dir / "minicase.db"
    log_path = work_dir / "service.log"
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"

    cmd = [sys.executable]
    if coverage:
        cmd += ["-m", "coverage", "run", "--rcfile", str(PROJECT_ROOT / ".coveragerc")]
    cmd += ["-m", "uvicorn", "minicase.main:app", "--app-dir", "app",
            "--host", "127.0.0.1", "--port", str(port)]
    env = {**os.environ, "MINICASE_DB": str(db_path)}

    with open(log_path, "wb") as log:
        process = subprocess.Popen(cmd, cwd=PROJECT_ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        deadline = time.monotonic() + startup_timeout
        while True:
            if process.poll() is not None:
                raise RuntimeError(f"service exited during startup:\n{_log_tail(log_path)}")
            try:
                if requests.get(base_url + "/health", timeout=0.5).ok:
                    break
            except requests.RequestException:
                pass
            if time.monotonic() >= deadline:
                raise RuntimeError(f"service not ready after {startup_timeout}s:\n{_log_tail(log_path)}")
            try:
                process.wait(timeout=0.2)
            except subprocess.TimeoutExpired:
                pass
        yield Service(base_url, db_path, log_path, process)
    finally:
        process.terminate()
        try:
            process.wait(10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

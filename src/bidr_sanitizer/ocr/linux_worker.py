"""Launch the local OCR worker using a separate Linux Python interpreter."""

from __future__ import annotations

from multiprocessing.connection import Connection
import os
from pathlib import Path
import socket
import subprocess
import sys


def configured_worker_python() -> Path | None:
    value = os.environ.get("BIDR_PADDLE_PYTHON")
    if not value:
        return None
    if sys.platform != "linux":
        raise ValueError("BIDR_PADDLE_PYTHON is supported on Linux.")

    # Keep the virtual environment path even when its interpreter is a symlink.
    python = Path(value).expanduser()
    if not python.is_absolute() or not python.is_file() or not os.access(python, os.X_OK):
        raise ValueError("BIDR_PADDLE_PYTHON must be an absolute path to an executable Python.")
    return python


class _WorkerProcess(subprocess.Popen):
    def join(self, timeout: float) -> None:
        try:
            self.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            pass

    def is_alive(self) -> bool:
        return self.poll() is None


def launch_worker(python: Path, device: str | None) -> tuple[Connection, _WorkerProcess]:
    parent, child = socket.socketpair()
    with parent, child:
        worker = _WorkerProcess(
            [str(python), "-I", "-m", __spec__.name, str(child.fileno()), device or ""],
            pass_fds=(child.fileno(),),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return Connection(parent.detach()), worker


if __name__ == "__main__":
    from bidr_sanitizer.ocr.paddle_adapter import _paddle_worker

    descriptor, device = sys.argv[1:]
    _paddle_worker(Connection(int(descriptor)), device or None)

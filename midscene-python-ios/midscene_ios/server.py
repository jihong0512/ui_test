"""
Helpers for managing the PyAutoGUI Flask server.

This wraps the bundled ``auto_server.py`` module in this package so
Python users can start and health-check the server easily, without
manually managing a background process.

Design notes
------------

- The server is started as a child Python process running
  ``auto_server.py`` with a configurable port argument.
- ServerProcess is a small handle that allows polite termination of
  that child process (terminate -> wait -> kill on timeout).
- ensure_server_running() uses a health check on ``/health`` to decide
  whether to spawn a new server. It is safe to call from multiple
  scripts as long as only one instance ends up owning the process.

Typical usage
-------------

    from midscene_ios.server import ensure_server_running
    from midscene_ios.device import IOSDevice

    ensure_server_running(port=1412)
    device = IOSDevice(server_port=1412, auto_start_server=False)
    device.connect()
"""

from __future__ import annotations

import subprocess
import sys
import time
from dataclasses import dataclass
import os
from pathlib import Path
from typing import Optional

import requests


DEFAULT_PORT = 1412


@dataclass
class ServerProcess:
    """Handle to a spawned PyAutoGUI server process."""

    process: subprocess.Popen
    port: int
    script_path: Path

    def terminate(self, timeout: float = 5.0) -> None:
        """Terminate the server process gracefully if possible."""
        if self.process.poll() is not None:
            return

        try:
            self.process.terminate()
            try:
                self.process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                self.process.kill()
        except Exception:
            # Best‑effort cleanup; the caller usually runs in a short‑lived script
            pass


def _default_server_script() -> Path:
    """
    Resolve the location of ``auto_server.py`` inside this package.
    """

    here = Path(__file__).resolve()
    script = here.parent / "auto_server.py"
    return script


def start_pyautogui_server(
    port: int = DEFAULT_PORT,
    *,
    python_executable: Optional[str] = None,
    script_path: Optional[Path] = None,
    wait_for_ready: float = 3.0,
) -> ServerProcess:
    """
    Spawn the PyAutoGUI Flask server in the background.

    Parameters
    ----------
    port:
        Port to bind the Flask app on (default 1412).
    python_executable:
        Python interpreter to use.  Defaults to ``sys.executable``.
    script_path:
        Path to ``auto_server.py``.  If omitted, the function assumes the
        current repo layout and locates it automatically.
    wait_for_ready:
        Seconds to wait before returning, so the server has time to start.
    """

    if python_executable is None:
        python_executable = sys.executable

    if script_path is None:
        script_path = _default_server_script()

    script_path = script_path.resolve()
    if not script_path.exists():
        raise FileNotFoundError(
            f"auto_server.py not found at {script_path}. "
            "Ensure you are running inside the midscene-ios repo or "
            "pass an explicit script_path."
        )

    proc = subprocess.Popen(
        [python_executable, str(script_path), str(port)],
        cwd=str(script_path.parent),
        env={
            **os.environ,
            "PYTHONUNBUFFERED": "1",
        },
        stdout=sys.stdout,
        stderr=sys.stderr,
    )

    if wait_for_ready > 0:
        time.sleep(wait_for_ready)

    return ServerProcess(process=proc, port=port, script_path=script_path)


def _healthcheck(base_url: str, timeout: float = 2.0) -> bool:
    """Return True if the server at ``base_url`` responds to /health."""
    try:
        resp = requests.get(f"{base_url}/health", timeout=timeout)
        return resp.ok
    except Exception:
        return False


def ensure_server_running(
    port: int = DEFAULT_PORT,
    *,
    base_url: Optional[str] = None,
    python_executable: Optional[str] = None,
    script_path: Optional[Path] = None,
    wait_for_ready: float = 3.0,
) -> Optional[ServerProcess]:
    """
    Ensure there is a PyAutoGUI server listening on the given port.

    If a server is already healthy, this is a no‑op and returns ``None``.
    Otherwise it tries to spawn one with :func:`start_pyautogui_server`
    and returns a :class:`ServerProcess` handle.
    """

    if base_url is None:
        base_url = f"http://localhost:{port}"

    if _healthcheck(base_url):
        return None

    proc = start_pyautogui_server(
        port=port,
        python_executable=python_executable,
        script_path=script_path,
        wait_for_ready=wait_for_ready,
    )

    # Final sanity check
    if not _healthcheck(base_url, timeout=5.0):
        proc.terminate()
        raise RuntimeError(
            f"PyAutoGUI server did not become healthy on {base_url} "
            "after startup."
        )

    return proc

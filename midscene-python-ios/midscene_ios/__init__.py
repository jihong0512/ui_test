"""
Python port of the midscene-ios SDK.

This module provides a thin, Pythonic wrapper around the existing
PyAutoGUI/Flask server in ``packages/ios/idb/auto_server.py`` so you can
control a mirrored iOS device directly from Python, without using Node.js.

Typical usage::

    from midscene_ios import IOSDevice, start_pyautogui_server

    # Optionally start the server (if not already running)
    start_pyautogui_server(port=1412)

    device = IOSDevice(server_port=1412)
    device.connect()
    device.tap(100, 200)
    device.type_text("Hello")
"""

from .server import start_pyautogui_server, ensure_server_running
from .device import IOSDevice, MirrorConfig
from .agent import IOSAgent, IOSAgentConfig, LLMClient

__all__ = [
    "IOSDevice",
    "MirrorConfig",
    "start_pyautogui_server",
    "ensure_server_running",
    "IOSAgent",
    "IOSAgentConfig",
    "LLMClient",
]

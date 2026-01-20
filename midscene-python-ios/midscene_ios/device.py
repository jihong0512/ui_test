"""
Python implementation of the midscene iOS device wrapper.

Architecturally, this module sits between user code and the low-level
automation server:

    your code  ->  IOSDevice  ->  HTTP /run  ->  auto_server.py  ->  PyAutoGUI

Key responsibilities:

- Provide a high-level, Pythonic API for device actions: tap, drag,
  type_text, scroll, screenshot, etc.
- Handle server lifecycle (via ensure_server_running) and health checks.
- Hide HTTP and JSON details behind simple methods and IOSDeviceError.
- Implement higher-level gestures that are not exposed directly by the
  server, such as pull_down / pull_up and scroll_until_* helpers.

The **coordinate mapping** between iOS logical coordinates and macOS
screen coordinates is implemented entirely on the server side
(`auto_server.py`). IOSDevice always talks in iOS coordinates:

- For pointer-like actions it sends `{action: "click", "x": ..., "y": ...}`.
- The server transforms these to macOS coordinates using ios_config.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple
import subprocess
import sys

import requests

from .server import DEFAULT_PORT, ensure_server_running


@dataclass
class MirrorConfig:
    """Configuration of the mirrored iOS window on macOS."""

    mirror_x: int
    mirror_y: int
    mirror_width: int
    mirror_height: int


class IOSDeviceError(RuntimeError):
    """Base error for IOSDevice failures."""


class IOSDevice:
    """
    High‑level wrapper over the PyAutoGUI server.

    The device talks to the Flask server via HTTP and exposes convenient
    methods like :meth:`tap`, :meth:`type_text`, :meth:`scroll`,
    :meth:`screenshot_base64`, etc.
    """

    def __init__(
        self,
        *,
        server_url: Optional[str] = None,
        server_port: int = DEFAULT_PORT,
        auto_start_server: bool = True,
        auto_detect_mirror: bool = True,
        mirror_config: Optional[MirrorConfig] = None,
    ) -> None:
        self.server_port = server_port
        self.server_url = server_url or f"http://localhost:{server_port}"
        self.auto_start_server = auto_start_server
        self.auto_detect_mirror = auto_detect_mirror
        self.mirror_config = mirror_config

        self._server_process = None  # set if we spawn the server ourselves
        self._screen_size: Optional[Tuple[int, int]] = None
        self._uri: Optional[str] = None

    # ------------------------------------------------------------------
    # Connection / initialization
    # ------------------------------------------------------------------
    def connect(self) -> None:
        """
        Ensure the PyAutoGUI server is running and initialize device state.
        """

        if self.auto_start_server:
            self._server_process = ensure_server_running(
                port=self.server_port,
                base_url=self.server_url,
            )
        else:
            self._check_health()

        # Optionally configure mirror coordinates
        if self.mirror_config is not None:
            self.configure_mirror(self.mirror_config)
        elif self.auto_detect_mirror:
            try:
                self.activate_and_detect_mirror()
            except Exception:
                # Auto‑detection is best‑effort; the caller can always
                # configure explicit mirror coordinates later.
                pass

        # Cache screen size
        width, height = self.get_screen_size()
        self._screen_size = (width, height)

    def _check_health(self) -> None:
        try:
            resp = requests.get(f"{self.server_url}/health", timeout=5.0)
        except Exception as exc:
            raise IOSDeviceError(
                f"Failed to contact PyAutoGUI server at {self.server_url}"
            ) from exc

        if not resp.ok:
            raise IOSDeviceError(
                f"PyAutoGUI server health check failed: HTTP {resp.status_code}"
            )

    # ------------------------------------------------------------------
    # HTTP helpers
    # ------------------------------------------------------------------
    def _run_action(self, action: Dict[str, Any]) -> Dict[str, Any]:
        """
        Send a single action payload to the /run endpoint.
        """

        try:
            resp = requests.post(
                f"{self.server_url}/run", json=action, timeout=15.0
            )
        except Exception as exc:
            raise IOSDeviceError(
                f"Failed to POST to {self.server_url}/run"
            ) from exc

        if not resp.ok:
            raise IOSDeviceError(
                f"PyAutoGUI server returned HTTP {resp.status_code}"
            )

        data = resp.json()
        if isinstance(data, dict) and data.get("status") == "error":
            raise IOSDeviceError(
                f"PyAutoGUI error for action {action.get('action')}: "
                f"{data.get('error')}"
            )
        return data

    # ------------------------------------------------------------------
    # Mirror configuration
    # ------------------------------------------------------------------
    def configure_mirror(self, config: MirrorConfig) -> Dict[str, Any]:
        """
        Configure the iOS mirror region on macOS.
        """

        payload = {
            "mirrorX": config.mirror_x,
            "mirrorY": config.mirror_y,
            "mirrorWidth": config.mirror_width,
            "mirrorHeight": config.mirror_height,
        }

        try:
            resp = requests.post(
                f"{self.server_url}/configure",
                json=payload,
                timeout=10.0,
            )
        except Exception as exc:
            raise IOSDeviceError("Failed to configure iOS mirror") from exc

        if not resp.ok:
            raise IOSDeviceError(
                f"Mirror configuration failed: HTTP {resp.status_code}"
            )

        data = resp.json()
        if data.get("status") != "ok":
            raise IOSDeviceError(
                f"Mirror configuration failed: {data.get('error')}"
            )
        return data

    def activate_and_detect_mirror(self) -> Dict[str, Any]:
        """
        Bring the iPhone Mirroring app to the foreground and auto‑detect
        the device content area.
        """

        try:
            resp = requests.post(
                f"{self.server_url}/activate-mirror", timeout=20.0
            )
        except Exception as exc:
            raise IOSDeviceError("Failed to activate iPhone Mirroring app") from exc

        if not resp.ok:
            raise IOSDeviceError(
                f"activate-mirror failed: HTTP {resp.status_code}"
            )
        return resp.json()

    def get_configuration(self) -> Dict[str, Any]:
        """Return the current server‑side iOS configuration."""

        resp = requests.get(f"{self.server_url}/config", timeout=5.0)
        if not resp.ok:
            raise IOSDeviceError(
                f"Failed to get configuration: HTTP {resp.status_code}"
            )
        return resp.json()

    # ------------------------------------------------------------------
    # Basic device info
    # ------------------------------------------------------------------
    def get_screen_size(self) -> Tuple[int, int]:
        """
        Return the logical iOS screen size as reported by the server.
        """

        result = self._run_action({"action": "get_screen_size"})
        width = int(result.get("width", 0))
        height = int(result.get("height", 0))
        if not width or not height:
            raise IOSDeviceError(
                f"Invalid screen size returned from server: {result}"
            )
        return width, height

    # ------------------------------------------------------------------
    # High‑level automation helpers
    # ------------------------------------------------------------------
    def launch(self, uri: str) -> None:
        """
        Launch an app or URL on macOS.

        The semantics follow the TypeScript version:

        - ``http://`` / ``https://``: open in default browser
        - otherwise: treat as a macOS application name and use ``open -a``.
        """

        self._uri = uri
        try:
            if uri.startswith("http://") or uri.startswith("https://"):
                subprocess.run(
                    ["open", uri],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            else:
                subprocess.run(
                    ["open", "-a", uri],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
        except subprocess.CalledProcessError as exc:
            raise IOSDeviceError(f"Failed to launch {uri}") from exc

    # Mouse / touch primitives -----------------------------------------
    def tap(self, x: int, y: int) -> None:
        """Tap (click) at iOS coordinates (x, y)."""
        self._run_action({"action": "click", "x": int(x), "y": int(y)})

    def long_press(self, x: int, y: int, duration_ms: int = 1000) -> None:
        """Long‑press at (x, y) for ``duration_ms`` milliseconds."""
        self._run_action(
            {
                "action": "longpress",
                "x": int(x),
                "y": int(y),
                "duration": float(duration_ms) / 1000.0,
            }
        )

    def move(self, x: int, y: int, duration_ms: int = 200) -> None:
        """Move pointer to (x, y) over ``duration_ms`` milliseconds."""
        self._run_action(
            {
                "action": "move",
                "x": int(x),
                "y": int(y),
                "duration": float(duration_ms) / 1000.0,
            }
        )

    def drag(
        self,
        from_x: int,
        from_y: int,
        to_x: int,
        to_y: int,
        duration_ms: int = 500,
    ) -> None:
        """Drag from (from_x, from_y) to (to_x, to_y)."""
        self._run_action(
            {
                "action": "drag",
                "x": int(from_x),
                "y": int(from_y),
                "x2": int(to_x),
                "y2": int(to_y),
                "duration": float(duration_ms) / 1000.0,
            }
        )

    # Keyboard helpers -------------------------------------------------
    def type_text(self, text: str, interval: float = 0.05) -> None:
        """
        Type text into the focused field.

        The server chooses a sane default interval for iOS keyboard
        responsiveness; the ``interval`` parameter allows overriding it.
        """

        self._run_action(
            {
                "action": "type",
                "text": text,
                "interval": float(interval),
            }
        )

    def key_press(self, key: str) -> None:
        """
        Press a single key.

        Keys follow the PyAutoGUI naming (``"enter"``, ``"tab"``, etc.).
        """

        self._run_action({"action": "key", "key": key})

    def hotkey(self, *keys: str) -> None:
        """
        Press a key combination, for example::

            device.hotkey("command", "1")
        """

        self._run_action({"action": "hotkey", "keys": list(keys)})

    # Scrolling --------------------------------------------------------
    def scroll(
        self,
        direction: str,
        *,
        distance: Optional[int] = None,
        x: Optional[int] = None,
        y: Optional[int] = None,
    ) -> None:
        """
        Scroll in the given direction: ``"up"``, ``"down"``, ``"left"``,
        or ``"right"``.

        The server uses ``distance`` (in pixels) as a hint to compute
        how many discrete scroll events to emit.
        """

        if direction not in {"up", "down", "left", "right"}:
            raise ValueError(f"Invalid scroll direction: {direction}")

        # Default to center of screen if no coordinates are given
        if x is None or y is None:
            if self._screen_size is None:
                width, height = self.get_screen_size()
            else:
                width, height = self._screen_size
            x = width // 2
            y = height // 2

        action: Dict[str, Any] = {
            "action": "scroll",
            "x": int(x),
            "y": int(y),
            "direction": direction,
        }
        if distance is not None:
            action["distance"] = int(distance)

        self._run_action(action)

    def scroll_up(self, distance: Optional[int] = None) -> None:
        self.scroll("up", distance=distance)

    def scroll_down(self, distance: Optional[int] = None) -> None:
        self.scroll("down", distance=distance)

    def scroll_left(self, distance: Optional[int] = None) -> None:
        self.scroll("left", distance=distance)

    def scroll_right(self, distance: Optional[int] = None) -> None:
        self.scroll("right", distance=distance)

    # Screenshot --------------------------------------------------------
    def screenshot_base64(self) -> str:
        """
        Take a screenshot and return a ``data:image/png;base64,...`` URL.

        The server takes care of cropping to the iOS mirror region
        if mapping is configured; otherwise it falls back to full
        desktop screenshots.
        """

        result = self._run_action({"action": "screenshot"})
        data_url = result.get("data_url")
        if not isinstance(data_url, str):
            raise IOSDeviceError(
                f"Unexpected screenshot response payload: {result}"
            )
        return data_url

    def screenshot_info(self) -> Dict[str, Any]:
        """
        Take a screenshot and return the full payload from the server.

        The dict includes keys like:

        - ``data_url``: ``data:image/png;base64,...`` string
        - ``screenshot_size``: ``{\"width\": int, \"height\": int}``
        - ``ios_region`` / ``region_info``: mirror region info when available
        """

        result = self._run_action({"action": "screenshot"})
        if result.get("status") != "ok":
            raise IOSDeviceError(f"Screenshot failed: {result}")
        return result

    # Misc --------------------------------------------------------------
    def sleep(self, seconds: float) -> None:
        """Delegate to the server's sleep action."""
        self._run_action({"action": "sleep", "seconds": float(seconds)})

    @property
    def url(self) -> str:
        """Last uri passed to :meth:`launch`, if any."""
        return self._uri or ""

    # Higher-level navigation helpers -----------------------------------
    def back(self) -> None:
        """
        Navigate "back" using a common iOS simulator shortcut.

        In the TS SDK this is implemented via ``cmd+[``.
        """

        self.hotkey("command", "[")

    def home(self) -> None:
        """
        Navigate to the home screen.

        On iOS simulator / mirroring setups this is commonly ``CMD+1``.
        """

        self.hotkey("command", "1")

    def recent_apps(self) -> None:
        """
        Open the recent apps / app switcher.

        On iOS simulator / mirroring setups this is commonly ``CMD+2``.
        """

        self.hotkey("command", "2")

    # Pull-to-refresh style helpers -------------------------------------
    def _screen_size_or_raise(self) -> Tuple[int, int]:
        if self._screen_size is None:
            self._screen_size = self.get_screen_size()
        return self._screen_size

    def pull_down(
        self,
        *,
        distance: Optional[int] = None,
        duration_ms: Optional[int] = None,
    ) -> None:
        """
        Simulate a pull-down gesture (e.g. pull-to-refresh).
        """

        width, height = self._screen_size_or_raise()
        start_x = width // 2
        start_y = height // 4
        end_y = start_y + int(distance or height / 3)

        self.drag(
            from_x=start_x,
            from_y=start_y,
            to_x=start_x,
            to_y=end_y,
            duration_ms=duration_ms or 500,
        )

    def pull_up(
        self,
        *,
        distance: Optional[int] = None,
        duration_ms: Optional[int] = None,
    ) -> None:
        """
        Simulate a pull-up gesture (e.g. scroll to load more).
        """

        width, height = self._screen_size_or_raise()
        start_x = width // 2
        start_y = (height * 3) // 4
        end_y = start_y - int(distance or height / 3)

        self.drag(
            from_x=start_x,
            from_y=start_y,
            to_x=start_x,
            to_y=end_y,
            duration_ms=duration_ms or 500,
        )

    # Scroll-to-edge helpers --------------------------------------------
    def scroll_until_top(self, *, steps: int = 10) -> None:
        """
        Scroll upwards several times to reach the top of a scroll view.
        """

        width, height = self._screen_size_or_raise()
        for _ in range(max(1, steps)):
            self.scroll("up", distance=int(height / 3))

    def scroll_until_bottom(self, *, steps: int = 10) -> None:
        """
        Scroll downwards several times to reach the bottom of a scroll view.
        """

        width, height = self._screen_size_or_raise()
        for _ in range(max(1, steps)):
            self.scroll("down", distance=int(height / 3))

    def scroll_until_left(self, *, steps: int = 10) -> None:
        """
        Scroll left several times to reach the leftmost content.
        """

        width, height = self._screen_size_or_raise()
        for _ in range(max(1, steps)):
            self.scroll("left", distance=int(width / 3))

    def scroll_until_right(self, *, steps: int = 10) -> None:
        """
        Scroll right several times to reach the rightmost content.
        """

        width, height = self._screen_size_or_raise()
        for _ in range(max(1, steps)):
            self.scroll("right", distance=int(width / 3))

    def destroy(self) -> None:
        """
        Clean up any resources owned by this IOSDevice instance.

        In particular, terminate the spawned server if we started it.
        """

        if self._server_process is not None:
            self._server_process.terminate()
            self._server_process = None

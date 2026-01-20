"""
Simple Flask-based playground for the IOSDevice / IOSAgent.

This module provides a lightweight, self-contained web UI for manual
testing and demos. It is intentionally minimal and embeds the HTML/JS
template directly in Python so there is no separate frontend build
step.

Architecture overview
---------------------

- A global PlaygroundState holds a single IOSDevice instance and cached
  screen size. This is sufficient for local, single-user usage.
- The Flask app exposes:
  - ``GET /``: serves a small HTML page with an <img> and buttons.
  - ``POST /api/connect``: creates IOSDevice(), connects, and caches size.
  - ``GET /api/screenshot``: returns a fresh screenshot data URL and
    some metadata (region info, size).
  - ``POST /api/tap``: receives normalized coordinates from the browser,
    converts them to device coordinates, and calls device.tap().
  - ``POST /api/scroll``: maps simple direction commands to device.scroll().

Front-end behaviour
-------------------

- The browser displays the screenshot in an <img> tag.
- When the user clicks on the image, JavaScript:
  - computes the click position relative to the image,
  - normalizes it to [0, 1] x [0, 1],
  - sends those values to /api/tap.
- The server then maps normalized coordinates to iOS logical coordinates
  using the cached screen size and triggers a tap action.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

from flask import Flask, jsonify, render_template_string, request

from .device import IOSDevice, IOSDeviceError


app = Flask(__name__)


@dataclass
class PlaygroundState:
    device: Optional[IOSDevice] = None
    screen_size: Optional[Tuple[int, int]] = None


state = PlaygroundState()


INDEX_HTML = """
<!doctype html>
<html>
  <head>
    <meta charset="utf-8" />
    <title>Midscene iOS Python Playground</title>
    <style>
      body { font-family: sans-serif; margin: 16px; }
      #screenshot { border: 1px solid #ccc; cursor: crosshair; max-width: 400px; }
      button { margin-right: 8px; margin-bottom: 8px; }
      #log { white-space: pre-wrap; font-size: 12px; border: 1px solid #eee; padding: 8px; max-width: 640px; max-height: 200px; overflow: auto; }
    </style>
  </head>
  <body>
    <h1>Midscene iOS Python Playground</h1>
    <div>
      <button onclick="connectDevice()">Connect</button>
      <button onclick="refreshScreenshot()">Screenshot</button>
      <button onclick="scroll('up')">Scroll Up</button>
      <button onclick="scroll('down')">Scroll Down</button>
    </div>
    <div>
      <img id="screenshot" src="" alt="Screenshot will appear here" />
    </div>
    <h3>Log</h3>
    <div id="log"></div>

    <script>
      const logEl = document.getElementById('log');
      const imgEl = document.getElementById('screenshot');

      function log(msg) {
        const now = new Date().toISOString();
        logEl.textContent += `[${now}] ${msg}\\n`;
        logEl.scrollTop = logEl.scrollHeight;
      }

      async function connectDevice() {
        log('Connecting to device...');
        const res = await fetch('/api/connect', { method: 'POST' });
        const data = await res.json();
        log('Connect response: ' + JSON.stringify(data));
      }

      async function refreshScreenshot() {
        const res = await fetch('/api/screenshot');
        const data = await res.json();
        if (data.ok) {
          imgEl.src = data.data_url;
          log('Screenshot updated.');
        } else {
          log('Screenshot failed: ' + data.error);
        }
      }

      async function scroll(direction) {
        const res = await fetch('/api/scroll', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ direction }),
        });
        const data = await res.json();
        log('Scroll ' + direction + ': ' + JSON.stringify(data));
      }

      imgEl.addEventListener('click', async (evt) => {
        if (!imgEl.src) return;
        const rect = imgEl.getBoundingClientRect();
        const relX = evt.clientX - rect.left;
        const relY = evt.clientY - rect.top;
        const imgWidth = imgEl.naturalWidth || rect.width;
        const imgHeight = imgEl.naturalHeight || rect.height;

        const normX = relX / rect.width;
        const normY = relY / rect.height;

        const res = await fetch('/api/tap', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            norm_x: normX,
            norm_y: normY,
            img_width: imgWidth,
            img_height: imgHeight,
          }),
        });
        const data = await res.json();
        log('Tap: ' + JSON.stringify(data));
      });
    </script>
  </body>
</html>
"""


@app.route("/")
def index() -> str:
    return render_template_string(INDEX_HTML)


@app.route("/api/connect", methods=["POST"])
def api_connect():
    try:
        device = IOSDevice()
        device.connect()
        state.device = device
        state.screen_size = device.get_screen_size()
        return jsonify({"ok": True, "screen_size": state.screen_size})
    except Exception as exc:  # noqa: BLE001
        return jsonify({"ok": False, "error": str(exc)})


@app.route("/api/screenshot", methods=["GET"])
def api_screenshot():
    if state.device is None:
        return jsonify({"ok": False, "error": "Device not connected"})
    try:
        info = state.device.screenshot_info()
        return jsonify(
            {
                "ok": True,
                "data_url": info.get("data_url"),
                "meta": {
                    "ios_region": info.get("ios_region"),
                    "region_info": info.get("region_info"),
                    "screenshot_size": info.get("screenshot_size"),
                },
            }
        )
    except IOSDeviceError as exc:
        return jsonify({"ok": False, "error": str(exc)})


@app.route("/api/tap", methods=["POST"])
def api_tap():
    if state.device is None:
        return jsonify({"ok": False, "error": "Device not connected"})

    data = request.get_json(force=True) or {}
    norm_x = float(data.get("norm_x", 0.0))
    norm_y = float(data.get("norm_y", 0.0))

    width, height = state.screen_size or state.device.get_screen_size()
    x = int(width * norm_x)
    y = int(height * norm_y)

    try:
        state.device.tap(x, y)
        return jsonify({"ok": True, "x": x, "y": y})
    except IOSDeviceError as exc:
        return jsonify({"ok": False, "error": str(exc)})


@app.route("/api/scroll", methods=["POST"])
def api_scroll():
    if state.device is None:
        return jsonify({"ok": False, "error": "Device not connected"})

    data = request.get_json(force=True) or {}
    direction = data.get("direction", "down")
    try:
        state.device.scroll(direction)
        return jsonify({"ok": True, "direction": direction})
    except (IOSDeviceError, ValueError) as exc:
        return jsonify({"ok": False, "error": str(exc)})


def main() -> None:
    """
    Entry point for running the playground.

    You can launch it with:

        python -m midscene_ios.playground_app
    """

    app.run(host="127.0.0.1", port=5000, debug=True)


if __name__ == "__main__":
    main()

"""
Flask + PyAutoGUI automation server for iOS mirroring.

This module is the low-level bridge between HTTP requests and actual
mouse/keyboard events on macOS. It is started as a separate process by
midscene_ios.server.start_pyautogui_server() and communicates with
clients (IOSDevice, playground, etc.) via JSON over HTTP.

Key concepts
------------

- ios_config:
    A global dict that stores the mapping between *logical* iOS
    coordinates and *physical* macOS screen coordinates. It is filled
    either by:
      - auto-detection of the "iPhone Mirroring" window
      - or manual configuration via /configure or configure_ios action.

- transform_ios_coordinates():
    Uses ios_config to convert iOS (x, y) into macOS (x, y) by scaling
    relative to the detected mirror rectangle.

- handle_action():
    Core dispatcher that interprets JSON payloads posted to /run and
    calls PyAutoGUI for:
      click, longpress, move, drag, type, key, hotkey, scroll,
      screenshot, get_screen_size, configure_ios, detect_ios_mirror,
      sleep.

External APIs
-------------

- /health:
    Basic liveness check and screen size info.

- /run:
    Main control endpoint. Expects either a dict (single action) or a
    list of dicts (batch). Returns action results or error payloads.

- /detect, /configure, /config, /activate-mirror:
    Convenience endpoints for configuring and inspecting the iOS mirror.
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import pyautogui
import time
import traceback
import sys
import subprocess
import base64
import io
import re

app = Flask(__name__)
CORS(app)  # Enable CORS for all routes


def safe_print(*args, **kwargs):
    try:
        print(*args, **kwargs)
    except BrokenPipeError:
        pass


pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.1

ios_config = {
    "enabled": False,
    "mirror_x": 0,
    "mirror_y": 0,
    "mirror_width": 0,
    "mirror_height": 0,
    "ios_aspect_ratio": None,
    "estimated_ios_width": None,
    "estimated_ios_height": None,
}


def execute_applescript(script):
    try:
        proc = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return proc.returncode == 0, proc.stdout, proc.stderr
    except Exception as e:  # noqa: BLE001
        return False, "", str(e)


def detect_and_configure_ios_mirror():
    """Automatically detect iPhone Mirroring app window and configure mapping"""
    try:
        applescript = '''
        tell application "System Events"
            try
                set mirrorApp to first application process whose name contains "iPhone Mirroring"
                set mirrorWindow to first window of mirrorApp
                set windowPosition to position of mirrorWindow
                set windowSize to size of mirrorWindow

                set windowX to item 1 of windowPosition
                set windowY to item 2 of windowPosition
                set windowWidth to item 1 of windowSize
                set windowHeight to item 2 of windowSize

                try
                    set appName to name of mirrorApp
                    set bundleId to bundle identifier of mirrorApp
                    set visibleFrame to "{" & quote & "found" & quote & ":true," & quote & "x" & quote & ":" & windowX & "," & quote & "y" & quote & ":" & windowY & "," & quote & "width" & quote & ":" & windowWidth & "," & quote & "height" & quote & ":" & windowHeight & "," & quote & "app" & quote & ":" & quote & appName & quote & "," & quote & "bundle" & quote & ":" & quote & bundleId & quote & "}"
                    return visibleFrame
                on error
                    return "{" & quote & "found" & quote & ":true," & quote & "x" & quote & ":" & windowX & "," & quote & "y" & quote & ":" & windowY & "," & quote & "width" & quote & ":" & windowWidth & "," & quote & "height" & quote & ":" & windowHeight & "}"
                end try

            on error errMsg
                return "{" & quote & "found" & quote & ":false," & quote & "error" & quote & ":" & quote & errMsg & quote & "}"
            end try
        end tell
        '''

        success, stdout, stderr = execute_applescript(applescript)
        if not success:
            return {
                "status": "error",
                "error": "Failed to execute AppleScript",
                "details": stderr,
            }

        result_str = stdout.strip()
        found_match = re.search(r'"found":(\w+)', result_str)
        if not found_match or found_match.group(1) != "true":
            error_match = re.search(r'"error":"([^"]*)"', result_str)
            error_msg = error_match.group(1) if error_match else "iPhone Mirroring app not found"
            return {
                "status": "error",
                "error": "iPhone Mirroring app not found or not active",
                "details": error_msg,
                "suggestion": "Please make sure iPhone Mirroring app is open and visible",
            }

        x_match = re.search(r'"x":(\d+)', result_str)
        y_match = re.search(r'"y":(\d+)', result_str)
        width_match = re.search(r'"width":(\d+)', result_str)
        height_match = re.search(r'"height":(\d+)', result_str)

        if not all([x_match, y_match, width_match, height_match]):
            return {
                "status": "error",
                "error": "Failed to parse window dimensions",
                "raw_output": result_str,
            }

        window_x = int(x_match.group(1))
        window_y = int(y_match.group(1))
        window_width = int(width_match.group(1))
        window_height = int(height_match.group(1))

        setup_ios_mapping(window_x, window_y, window_width, window_height)
        return {"status": "ok", "mirror_x": window_x, "mirror_y": window_y, "mirror_width": window_width, "mirror_height": window_height}
    except Exception as e:  # noqa: BLE001
        return {
            "status": "error",
            "error": str(e),
            "traceback": traceback.format_exc(),
        }


def setup_ios_mapping(mirror_x, mirror_y, mirror_width, mirror_height):
    mirror_aspect_ratio = mirror_height / mirror_width
    ios_devices = [
        {"name": "iPhone 15 Pro", "width": 393, "height": 852},
        {"name": "iPhone 15 Plus", "width": 428, "height": 926},
        {"name": "iPhone 12/13/14", "width": 390, "height": 844},
        {"name": "iPhone 11 Pro Max", "width": 414, "height": 896},
        {"name": "iPhone X/XS", "width": 375, "height": 812},
        {"name": "iPad Pro 12.9", "width": 1024, "height": 1366},
        {"name": "iPad Pro 11", "width": 834, "height": 1194},
    ]

    best_match = min(
        ios_devices,
        key=lambda d: abs((d["height"] / d["width"]) - mirror_aspect_ratio),
    )

    ios_config.update(
        {
            "enabled": True,
            "mirror_x": mirror_x,
            "mirror_y": mirror_y,
            "mirror_width": mirror_width,
            "mirror_height": mirror_height,
            "ios_aspect_ratio": mirror_aspect_ratio,
            "estimated_ios_width": best_match["width"],
            "estimated_ios_height": best_match["height"],
        }
    )

    try:
        print(
            f"📱 iOS mapping configured: Estimated {best_match['name']} ({best_match['width']}x{best_match['height']}) -> {mirror_width}x{mirror_height} at ({mirror_x},{mirror_y})"
        )
        print(
            f"   Aspect ratio: {mirror_aspect_ratio:.3f}, Device: {best_match['name']}"
        )
        print("   ✅ iOS coordinate transformation is now ENABLED")
    except BrokenPipeError:
        pass


def transform_ios_coordinates(ios_x, ios_y):
    if not ios_config["enabled"]:
        return ios_x, ios_y

    scale_x = ios_config["mirror_width"] / ios_config["estimated_ios_width"]
    scale_y = ios_config["mirror_height"] / ios_config["estimated_ios_height"]

    mac_x = ios_config["mirror_x"] + (ios_x * scale_x)
    mac_y = ios_config["mirror_y"] + (ios_y * scale_y)

    return int(mac_x), int(mac_y)


def get_ios_screenshot_region():
    if not ios_config["enabled"]:
        return None
    return (
        ios_config["mirror_x"],
        ios_config["mirror_y"],
        ios_config["mirror_width"],
        ios_config["mirror_height"],
    )


def handle_action(action):
    try:
        act = action.get("action")
        if act == "click":
            x = int(action["x"])
            y = int(action["y"])
            mac_x, mac_y = transform_ios_coordinates(x, y)
            pyautogui.click(mac_x, mac_y)
            return {"status": "ok", "action": "click", "ios_coords": [x, y], "mac_coords": [mac_x, mac_y]}

        if act == "longpress":
            x = int(action["x"])
            y = int(action["y"])
            mac_x, mac_y = transform_ios_coordinates(x, y)
            duration = float(action.get("duration", 1.0))
            pyautogui.mouseDown(mac_x, mac_y)
            time.sleep(duration)
            pyautogui.mouseUp()
            return {"status": "ok", "action": "longpress", "ios_coords": [x, y], "duration": duration}

        if act == "move":
            x = int(action["x"])
            y = int(action["y"])
            duration = float(action.get("duration", 0.2))
            mac_x, mac_y = transform_ios_coordinates(x, y)
            pyautogui.moveTo(mac_x, mac_y, duration=duration)
            return {"status": "ok", "action": "move", "ios_coords": [x, y], "mac_coords": [mac_x, mac_y]}

        if act == "drag":
            x = int(action["x"])
            y = int(action["y"])
            x2 = int(action["x2"])
            y2 = int(action["y2"])
            duration = float(action.get("duration", 0.5))
            mac_x, mac_y = transform_ios_coordinates(x, y)
            mac_x2, mac_y2 = transform_ios_coordinates(x2, y2)
            pyautogui.moveTo(mac_x, mac_y)
            pyautogui.dragTo(mac_x2, mac_y2, duration=duration)
            return {
                "status": "ok",
                "action": "drag",
                "ios_from": [x, y],
                "ios_to": [x2, y2],
                "mac_from": [mac_x, mac_y],
                "mac_to": [mac_x2, mac_y2],
            }

        if act == "type":
            pyautogui.hotkey("command", "a")
            text = action["text"]
            interval = float(action.get("interval", 0.02))
            safe_print(f"📱 iOS Type: '{text}' with interval {interval}s")
            try:
                escaped_text = text.replace('"', '\\"').replace("\\", "\\\\")
                applescript = f'''
                tell application "System Events"
                    keystroke "{escaped_text}"
                end tell
                '''
                success, stdout, stderr = execute_applescript(applescript)
                if success:
                    safe_print("   ✅ Used AppleScript keystroke for text input")
                    return {"status": "ok", "action": "type", "text": text, "method": "applescript"}
                else:
                    safe_print(f"   ⚠️ AppleScript input failed, falling back to PyAutoGUI: {stderr}")
            except Exception as e:  # noqa: BLE001
                safe_print(f"   ⚠️ AppleScript input failed with exception: {e}, falling back to PyAutoGUI")

            pyautogui.typewrite(text, interval=interval)
            return {"status": "ok", "action": "type", "text": text, "method": "pyautogui"}

        if act == "key":
            key = action["key"]
            safe_print(f"⌨️ Key press: {key}")
            pyautogui.press(key)
            return {"status": "ok", "action": "key", "key": key}

        if act == "hotkey":
            keys = action.get("keys", [])
            safe_print(f"⌨️ Hotkey: {keys}")
            pyautogui.hotkey(*keys)
            return {"status": "ok", "action": "hotkey", "keys": keys}

        if act == "scroll":
            x = int(action["x"])
            y = int(action["y"])
            direction = action.get("direction", "down")
            distance = int(action.get("distance", 100))
            mac_x, mac_y = transform_ios_coordinates(x, y)
            if direction in ["up", "down"]:
                clicks = max(5, int(distance / 10))
            else:
                clicks = max(10, int(distance / 15))
            pyautogui.moveTo(mac_x, mac_y)
            if direction in ["left", "right"]:
                if hasattr(pyautogui, "hscroll"):
                    for _ in range(clicks):
                        amount = 20 if direction == "left" else -20
                        pyautogui.hscroll(amount, x=mac_x, y=mac_y)
                else:
                    raise NotImplementedError("Horizontal scrolling not supported on this platform")
            else:
                for _ in range(clicks):
                    amount = 20 if direction == "up" else -20
                    pyautogui.scroll(amount, x=mac_x, y=mac_y)
            return {"status": "ok", "action": "scroll", "direction": direction, "clicks": clicks}

        if act == "screenshot":
            region = get_ios_screenshot_region()
            safe_print(f"📸 Taking screenshot with region: {region}")
            if region:
                screenshot = pyautogui.screenshot(region=region)
            else:
                screenshot = pyautogui.screenshot()
            buffer = io.BytesIO()
            screenshot.save(buffer, format="PNG")
            buffer.seek(0)
            img_base64 = base64.b64encode(buffer.read()).decode("utf-8")
            data_url = f"data:image/png;base64,{img_base64}"
            temp_path = f"/tmp/screenshot_{int(time.time())}.png"
            screenshot.save(temp_path)
            return {
                "status": "ok",
                "action": "screenshot",
                "path": temp_path,
                "data_url": data_url,
                "ios_region": region is not None,
                "region_info": region if region else None,
                "screenshot_size": {"width": screenshot.size[0], "height": screenshot.size[1]},
            }

        if act == "get_screen_size":
            if ios_config["enabled"]:
                return {
                    "status": "ok",
                    "action": "get_screen_size",
                    "width": ios_config["estimated_ios_width"],
                    "height": ios_config["estimated_ios_height"],
                    "mode": "ios",
                }
            size = pyautogui.size()
            return {
                "status": "ok",
                "action": "get_screen_size",
                "width": size.width,
                "height": size.height,
                "mode": "mac",
            }

        if act == "configure_ios":
            mirror_x = int(action["mirror_x"])
            mirror_y = int(action["mirror_y"])
            mirror_width = int(action["mirror_width"])
            mirror_height = int(action["mirror_height"])
            setup_ios_mapping(mirror_x, mirror_y, mirror_width, mirror_height)
            return {"status": "ok", "action": "configure_ios", "config": ios_config}

        if act == "detect_ios_mirror":
            return detect_and_configure_ios_mirror()

        if act == "sleep":
            seconds = float(action["seconds"])
            time.sleep(seconds)
            return {"status": "ok", "action": "sleep", "seconds": seconds}

        return {"status": "error", "error": f"Unknown action: {act}"}
    except Exception as e:  # noqa: BLE001
        return {
            "status": "error",
            "error": str(e),
            "traceback": traceback.format_exc(),
        }


@app.route("/health", methods=["GET"])
def health_check():
    try:
        screen_size = pyautogui.size()
        return jsonify(
            {
                "status": "ok",
                "message": "PyAutoGUI server is running",
                "screen_size": {"width": screen_size.width, "height": screen_size.height},
                "pyautogui_version": getattr(pyautogui, "__version__", "unknown"),
            }
        )
    except Exception as e:  # noqa: BLE001
        return jsonify({"status": "error", "error": str(e)}), 500


@app.route("/detect", methods=["POST"])
def detect_ios_mirror_route():
    try:
        result = handle_action({"action": "detect_ios_mirror"})
        return jsonify(result)
    except Exception as e:  # noqa: BLE001
        return jsonify({"status": "error", "error": str(e), "traceback": traceback.format_exc()})


@app.route("/configure", methods=["POST"])
def configure_ios():
    try:
        data = request.get_json()
        mirror_x = data.get("mirror_x") or data.get("mirrorX")
        mirror_y = data.get("mirror_y") or data.get("mirrorY")
        mirror_width = data.get("mirror_width") or data.get("mirrorWidth")
        mirror_height = data.get("mirror_height") or data.get("mirrorHeight")
        result = handle_action(
            {
                "action": "configure_ios",
                "mirror_x": mirror_x,
                "mirror_y": mirror_y,
                "mirror_width": mirror_width,
                "mirror_height": mirror_height,
            }
        )
        return jsonify(result)
    except Exception as e:  # noqa: BLE001
        return jsonify({"status": "error", "error": str(e), "traceback": traceback.format_exc()})


@app.route("/config", methods=["GET"])
def get_config():
    return jsonify({"status": "ok", "config": ios_config})


@app.route("/activate-mirror", methods=["POST"])
def activate_mirror():
    try:
        safe_print("🔍 Activating iPhone Mirroring app...")
        applescript_activate = '''
        tell application "iPhone Mirroring" to activate
        '''
        result = subprocess.run(
            ["osascript", "-e", applescript_activate],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode != 0:
            safe_print(f"⚠️ Warning: Failed to activate iPhone Mirroring app: {result.stderr}")
        else:
            safe_print("✅ iPhone Mirroring app activated")
        time.sleep(1.5)
        safe_print("🔍 Re-detecting window position...")
        detect_result = detect_and_configure_ios_mirror()
        return jsonify(detect_result)
    except Exception as e:  # noqa: BLE001
        safe_print(f"❌ Error activating mirror: {str(e)}")
        return jsonify({"status": "error", "error": str(e), "traceback": traceback.format_exc()})


@app.route("/run", methods=["POST"])
def run_actions():
    try:
        data = request.get_json()
        if isinstance(data, list):
            results = [handle_action(act) for act in data]
            return jsonify({"status": "done", "results": results})
        if isinstance(data, dict):
            result = handle_action(data)
            return jsonify(result)
        return jsonify({"status": "error", "error": "Invalid input format"})
    except Exception as e:  # noqa: BLE001
        return jsonify({"status": "error", "error": str(e), "traceback": traceback.format_exc()})


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 1412
    print(f"Starting PyAutoGUI server on port {port}")
    print(f"Screen size: {pyautogui.size()}")
    print(f"Health check available at: http://localhost:{port}/health")
    app.run(host="0.0.0.0", port=port, debug=True, use_reloader=False, threaded=True)


if __name__ == "__main__":
    main()

# Midscene iOS (Python)

Python iOS automation SDK and simple playground, based on a PyAutoGUI
server and macOS iPhone Mirroring.

## Quick Start

### 1. Install Python dependencies

This project requires Python 3 and several Python packages for iOS device automation:

```bash
pip3 install flask pyautogui pillow requests
```

### 2. Configure system permissions

#### macOS Accessibility Permissions

For automation to work, you need to grant accessibility permissions:

1. Open **System Preferences** → **Security & Privacy** → **Privacy**
2. Select **Accessibility** from the left sidebar
3. Add your **Terminal** application to the list
4. If using VS Code or other IDEs, add them as well

#### Screen Recording Permissions

For screenshot functionality, you also need screen recording permissions:

1. In the same **Privacy** panel, select **Screen Recording**
2. Add your **Terminal** application and any IDEs you're using
3. Restart the applications after granting permissions

## Requirements

- **Python 3** with pip
- **macOS** (required for iOS device mirroring)
- **iOS device** with screen mirroring support
- **System permissions**: Accessibility and Screen Recording permissions for your terminal/IDE
- **Midscene AI model configuration**

## Usage

### Basic iOS Automation (Python)

You can drive a mirrored iOS device directly from Python using the
`IOSDevice` class and the bundled PyAutoGUI server.

```python
from midscene_ios import IOSDevice, start_pyautogui_server

# Optionally start the Flask + PyAutoGUI server (if not already running)
start_pyautogui_server(port=1412)

device = IOSDevice(server_port=1412)
device.connect()

# Simple interactions
device.tap(100, 200)
device.type_text("Hello from Python")
png_data_url = device.screenshot_base64()
print("Screenshot data URL:", png_data_url[:80], "...")
```

## Architecture

At a high level the system is split into three layers:

1. **Automation Server (low-level control)**
   - Implemented in `midscene_ios/auto_server.py`.
   - A Flask + PyAutoGUI HTTP server running on macOS.
   - Responsibilities:
     - Detect and configure the iPhone Mirroring window via AppleScript.
     - Maintain a coordinate mapping between iOS logical coordinates and macOS screen coordinates.
     - Expose a `/run` endpoint that executes actions like `click`, `drag`, `type`, `scroll`, `screenshot`, etc.
     - Provide health and configuration endpoints (`/health`, `/config`, `/configure`, `/activate-mirror`).

2. **Python SDK (device abstraction)**
   - Implemented in:
     - `midscene_ios/server.py` – process management helpers for `auto_server.py`.
     - `midscene_ios/device.py` – high-level `IOSDevice` abstraction.
   - Responsibilities:
     - Start and health-check the automation server (or attach to an existing one).
     - Provide a clean, imperative Python API for device operations:
       `tap`, `long_press`, `drag`, `type_text`, `scroll`, `back`, `home`, `pull_down`, etc.
     - Hide HTTP details and error handling behind Python exceptions (`IOSDeviceError`).

3. **AI Layer & Playground (high-level usage)**
   - Implemented in:
     - `midscene_ios/agent.py` – minimal `IOSAgent` that uses an LLM to choose coordinates and answer questions.
     - `midscene_ios/playground_app.py` – a small Flask web app with a simple HTML/JS UI.
   - Responsibilities:
     - `IOSAgent`:
       - Take screenshots via `IOSDevice`.
       - Ask an LLM where to tap or which field to focus (prompt + image).
       - Parse JSON responses from the LLM and turn them into device actions.
     - Playground:
       - Provide a web UI to connect, screenshot, tap, and scroll without writing code.

The typical data flow for a tap initiated from the playground is:

1. User clicks on the screenshot in the browser.
2. Browser sends normalized coordinates to `/api/tap`.
3. Playground converts them to iOS coordinates and calls `IOSDevice.tap`.
4. `IOSDevice` POSTs `{"action": "click", "x": ..., "y": ...}` to `auto_server.py` at `/run`.
5. `auto_server.py` converts iOS coordinates to macOS coordinates and uses PyAutoGUI to click.

### Using the Playground

The Python playground provides a minimal web interface for interactive testing:

```bash
python -m midscene_ios.playground_app
```

Then open `http://127.0.0.1:5000` in your browser to:

- connect to the device
- take screenshots
- click on the screenshot to tap
- perform simple scroll operations

## Key Technical Details

- **Coordinate Mapping**
  - `midscene_ios/auto_server.py` maintains a global `ios_config` that stores:
    - Mirror window origin (`mirror_x`, `mirror_y`) and size (`mirror_width`, `mirror_height`).
    - Estimated iOS device resolution (e.g. 393×852 for iPhone 15 Pro).
  - It computes scale factors to map between logical iOS coordinates and macOS screen pixels.
  - All pointer-related actions (`click`, `drag`, `scroll`) use this mapping.

- **iPhone Mirroring Detection**
  - Uses AppleScript via `osascript` to:
    - Find the “iPhone Mirroring” app window.
    - Read its position and size.
  - This is used both for:
    - Calculating the mirror region for mapping.
    - Cropping screenshots to the iOS area.

- **Server Lifecycle & Health Checks**
  - `midscene_ios/server.py` provides:
    - `start_pyautogui_server(...)` – spawn `auto_server.py` in a background process.
    - `ensure_server_running(...)` – check `/health` and auto-start if needed.
  - `IOSDevice.connect()` uses these helpers by default when `auto_start_server=True`.

- **AI Integration**
  - `IOSAgent` does not depend on any specific LLM provider.
  - You implement `LLMClient.complete(prompt, image_data_url=None)` and plug it in.
  - `IOSAgent` builds prompts that instruct the model to return a small JSON object
    (e.g. `{"x": 123, "y": 456}`) and retries parsing on failure.

- **Playground**
  - The playground is intentionally minimal:
    - Single Python module with a small Flask app.
    - Inline HTML/JS using `<img>` to display screenshots and `click` handlers
      to send coordinates back to the server.

## Troubleshooting

### Permission Issues

If you encounter permission errors:

1. **Verify Accessibility Permissions**:
   - Check that your terminal/IDE is listed in System Preferences → Security & Privacy → Privacy → Accessibility
   - Try removing and re-adding the application
   - Restart the application after granting permissions

2. **Verify Screen Recording Permissions**:
   - Check that your terminal/IDE is listed in System Preferences → Security & Privacy → Privacy → Screen Recording
   - Screenshots and screen mirroring require these permissions

### Python Dependencies

If Python package installation fails:

```bash
# Update pip first
pip3 install --upgrade pip

# Install packages with user flag if needed
pip3 install --user flask pyautogui pillow requests

# On some systems, you might need to use python instead of python3
python -m pip install flask pyautogui pillow requests
```

### macOS Security Warnings

If you see security warnings about Python or terminal access:

1. Click "Open Anyway" in System Preferences → Security & Privacy → General
2. Or temporarily disable Gatekeeper: `sudo spctl --master-disable` (remember to re-enable it later)

### Port Already in Use

If the default port is occupied, you can pass a different port when
starting the server/device:

```python
from midscene_ios import IOSDevice, start_pyautogui_server

start_pyautogui_server(port=1413)
device = IOSDevice(server_port=1413)
device.connect()
```

## License

MIT

<p align="center">
  <h1 align="center">LeapController</h1>
  <p align="center">
    <strong>Full-featured gesture-based mouse controller for Ultraleap Leap Motion</strong>
  </p>
  <p align="center">
    <a href="https://github.com/vhaloo/LeapController/releases"><img src="https://img.shields.io/github/v/release/vhaloo/LeapController?style=flat-square&color=00cc66" alt="Release"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="License: MIT"></a>
    <img src="https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+">
    <img src="https://img.shields.io/badge/platform-Windows%2010%2F11-0078D4?style=flat-square&logo=windows&logoColor=white" alt="Windows">
    <img src="https://img.shields.io/badge/Ultraleap-Leap%20Motion-00E5A0?style=flat-square" alt="Leap Motion">
    <img src="https://img.shields.io/badge/status-beta-orange?style=flat-square" alt="Beta">
  </p>
</p>

---

Control your mouse, scroll, click, drag, pan, and zoom -- all with your hands in the air. LeapController turns an Ultraleap Leap Motion sensor into a complete touchless desktop interface, with a settings GUI, system tray integration, live hand visualization, audio feedback, and fully configurable gesture thresholds.

## Table of Contents

- [Features](#features)
- [Demo](#demo)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Controls](#controls)
- [Configuration](#configuration)
- [Profiles](#profiles)
- [Architecture](#architecture)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [License](#license)
- [Credits](#credits)

---

## Features

### Core Input
- **Cursor control** -- move your right hand to move the mouse
- **Sticky pinch click** -- pinch to press, release to let go (with hysteresis)
- **Double-click** -- quick double-pinch within a configurable time window
- **Right-click** -- pinch with a configurable finger (default: middle)
- **Click & drag** -- hold a pinch past the drag delay threshold

### Multi-Hand Gestures
- **Scroll mode** -- left fist + right open hand: move right hand up/down to scroll
- **Pan mode** -- both hands open: move to pan in any direction
- **Zoom mode** -- both fists: spread hands apart to zoom in, bring together to zoom out
- **Exit gesture** -- hold both fists still for 2 seconds to gracefully shut down

### Interface & UX
- **System tray** -- runs quietly with a tray icon; right-click for quick access
- **Live hand overlay** -- translucent on-screen visualization of tracked hand skeleton
- **Dark-mode settings GUI** -- tabbed tkinter interface for all configuration options
- **Audio feedback** -- sound cues for gesture recognition and state changes
- **Desktop notifications** -- optional toast notifications for mode changes

### Customization
- **Sensitivity, smoothing, and dead zones** -- fine-tune cursor feel
- **Interaction box** -- define the 3D tracking volume (X/Y/Z min/max)
- **Pinch thresholds** -- separate engage/release values for crisp hysteresis
- **Profile management** -- save, load, export, and import named configuration profiles
- **Auto-start with Windows** -- optional startup registration

### Power User
- **Global hotkeys** -- `Ctrl+Alt+L` toggle tracking, `Ctrl+Alt+O` toggle overlay
- **Per-window targeting** -- future support for app-specific profiles
- **Silent launcher** -- `run_silent.pyw` runs without a console window
- **Configurable via JSON** -- `default.json` ships defaults, `user.json` holds overrides

---

## Demo

> Screenshots and demo GIFs coming soon.
> To try it yourself, see [Quick Start](#quick-start) below.

---

## Requirements

| Component | Version / Details |
|---|---|
| **OS** | Windows 10 or 11 (x64) |
| **Python** | 3.10 or newer |
| **Hardware** | Ultraleap Leap Motion Controller (Gen 1 or Gen 2) |
| **Tracking Software** | [Ultraleap Gemini Tracking](https://www.ultraleap.com/tracking/) (v5.x+) -- available via [Steam](https://store.steampowered.com/app/2318750/Ultraleap_Tracking/) or standalone installer |
| **Build Tools** | C compiler (MSVC / Build Tools for Visual Studio) -- required to compile `leapc-python-bindings` |

---

## Installation

### 1. Install Ultraleap Gemini Tracking Software

Download from [Ultraleap's site](https://www.ultraleap.com/tracking/) or install via Steam. Make sure the tracking service is running and your Leap Motion device shows as connected in the Ultraleap Control Panel.

### 2. Clone this repository

```bash
git clone https://github.com/vhaloo/LeapController.git
cd LeapController
```

### 3. Create a virtual environment

```bash
python -m venv .venv
.venv\Scripts\activate
```

### 4. Install `leapc-python-bindings`

This step **requires a C compiler** (Visual Studio Build Tools) because the bindings compile against your local Leap SDK.

```bash
# Set the SDK location (adjust if you installed outside Steam)
set LEAPSDK_INSTALL_LOCATION=C:\Program Files (x86)\Steam\steamapps\common\Ultraleap Gemini\LeapSDK

# Clone and install the bindings
git clone https://github.com/ultraleap/leapc-python-bindings.git
pip install leapc-python-bindings/leapc-cffi
pip install leapc-python-bindings/leapc-python-api
```

> **Note:** If you installed the Gemini tracking software to a custom path, update `LEAPSDK_INSTALL_LOCATION` accordingly. The `run.bat` script defaults to the Steam install path.

### 5. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 6. Run

```bash
python -m src.main
```

Or use the provided batch file:

```bash
run.bat
```

---

## Quick Start

**Option A -- Batch file (recommended):**
```
run.bat
```
Detects your virtual environment automatically, sets the SDK path, and launches with a console for log output.

**Option B -- Silent mode (no console window):**
```
pythonw run_silent.pyw
```
Runs entirely in the background. Access controls via the system tray icon.

**Option C -- Direct module:**
```bash
python -m src.main
```

Once running, the app appears in your system tray. Move your right hand over the Leap Motion sensor -- the cursor follows.

---

## Controls

### Right Hand Only

| Gesture | Action |
|---|---|
| Move hand | Move cursor |
| Pinch (index + thumb) | Left click (press on pinch, release on open) |
| Pinch (middle + thumb) | Right click |
| Quick double pinch | Double-click |
| Hold pinch + move | Click and drag |

### Two Hands

| Left Hand | Right Hand | Action |
|---|---|---|
| Fist | Open, move up/down | **Scroll** vertically |
| Open | Open, move freely | **Pan** in any direction |
| Fist | Fist, spread apart | **Zoom in** |
| Fist | Fist, bring together | **Zoom out** |
| Fist (hold still) | Fist (hold still) | **Exit** (after 2s hold) |

### Global Hotkeys

| Hotkey | Action |
|---|---|
| `Ctrl + Alt + L` | Toggle tracking on/off |
| `Ctrl + Alt + O` | Toggle hand overlay on/off |

---

## Configuration

LeapController uses a layered JSON configuration system:

```
config/
  default.json    <-- Ships with the app. Do not edit.
  user.json       <-- Your overrides. Created automatically. Gitignored.
  profiles/       <-- Named profiles. Gitignored.
```

Settings in `user.json` are merged on top of `default.json` at startup. You can edit `user.json` by hand or use the built-in Settings GUI (right-click the tray icon > **Settings**).

### Example: `default.json`

```json
{
  "general": {
    "enabled": true,
    "start_minimized": false,
    "tracking_mode": "desktop",
    "show_overlay": true,
    "sound_feedback": true,
    "show_notifications": true
  },
  "cursor": {
    "sensitivity": 1.5,
    "sensitivity_x": 1.5,
    "sensitivity_y": 1.5,
    "smoothing": 0.3,
    "dead_zone": 3,
    "acceleration": 1.0,
    "confined_to_screen": true
  },
  "gestures": {
    "click_mode": "pinch",
    "right_click_finger": "middle",
    "pinch_engage": 0.7,
    "pinch_release": 0.3,
    "pinch_smoothing": 0.5,
    "grab_threshold": 0.8,
    "open_threshold": 0.4,
    "drag_delay": 0.15,
    "double_click_window": 0.4,
    "scroll_sensitivity": 0.05,
    "zoom_sensitivity": 0.02,
    "exit_hold_time": 2.0,
    "wall_z_threshold": -30.0,
    "wall_z_hysteresis": 15.0
  },
  "interaction_box": {
    "x_min": -150, "x_max": 150,
    "y_min": 100,  "y_max": 350,
    "z_min": -100, "z_max": 100
  },
  "overlay": {
    "enabled": true,
    "opacity": 0.7,
    "hand_color": "#00ff88",
    "joint_color": "#ffffff",
    "bone_color": "#00cc66",
    "background_color": "#1a1a2e",
    "size": 220,
    "position": "bottom_right",
    "show_confidence": true,
    "show_gestures": true
  },
  "keybinds": {
    "toggle_tracking": "ctrl+alt+l",
    "toggle_overlay": "ctrl+alt+o"
  }
}
```

### Key Settings Explained

| Setting | Default | Description |
|---|---|---|
| `cursor.sensitivity_x` | `1.5` | Horizontal cursor movement speed factor |
| `cursor.sensitivity_y` | `1.5` | Vertical cursor movement speed factor |
| `cursor.smoothing` | `0.3` | Exponential smoothing factor (0 = none, 1 = max) for cursor position |
| `cursor.dead_zone` | `3` | Pixel threshold below which small movements are ignored |
| `gestures.click_mode` | `"pinch"` | Click activation mode: `"pinch"` (thumb/index pinch) or `"wall"` (touchscreen-like push forward) |
| `gestures.right_click_finger` | `"middle"` | Right-click trigger mode: `"middle"` (thumb/middle pinch on active hand) or `"left_hand"` (left hand index pinch) |
| `gestures.pinch_engage` | `0.7` | Pinch strength to trigger a click (0-1) |
| `gestures.pinch_release` | `0.3` | Pinch strength to release a click (hysteresis) |
| `gestures.pinch_smoothing` | `0.5` | Click pinch strength smoothing factor to eliminate jitter |
| `gestures.wall_z_threshold` | `-30.0` | Z-coordinate depth threshold (mm) to trigger a click in wall mode |
| `gestures.wall_z_hysteresis` | `15.0` | Distance (mm) you must pull your hand back to release a click in wall mode |
| `gestures.drag_delay` | `0.15` | Seconds to hold pinch/wall touch before entering drag mode |
| `gestures.double_click_window` | `0.4` | Max seconds between touch/pinches to register double-click |
| `gestures.exit_hold_time` | `2.0` | Seconds both fists must be held still to trigger exit |
| `interaction_box.*` | varies | 3D bounding box (mm) defining the active tracking volume |
| `overlay.position` | `bottom_right` | Screen corner for the overlay (`bottom_right`, `bottom_left`, `top_right`, `top_left`) |

---

## Profiles

Profiles let you save and switch between different configuration sets.

**Via the Settings GUI:**
1. Open **Settings** from the tray icon
2. Adjust settings to your liking
3. Click **Save Profile** and give it a name
4. Switch between profiles from the **Profiles** tab

**Via the filesystem:**
- Profiles are stored as JSON files in `config/profiles/`
- Export a profile to share it: copy the JSON file
- Import a profile: drop a JSON file into `config/profiles/` and restart

The active profile is tracked in the `profiles.active` config key.

---

## Architecture

```
LeapController/
├── src/
│   ├── __init__.py          # Package metadata (__version__, etc.)
│   ├── main.py              # Entry point & CLI argument parsing
│   ├── app.py               # Application orchestrator (lifecycle, threads)
│   ├── controller.py        # Leap tracking → mouse movement translation
│   ├── gestures.py          # Gesture detection engine (pinch, grab, scroll, etc.)
│   ├── config_manager.py    # Layered JSON config (default + user merge)
│   ├── profiles.py          # Profile save / load / switch logic
│   ├── overlay.py           # Translucent hand skeleton visualization (tkinter)
│   ├── tray.py              # System tray icon & menu (pystray)
│   ├── audio.py             # Sound feedback for gesture events
│   ├── utils.py             # Screen geometry, math helpers, logging setup
│   └── gui/
│       ├── __init__.py      # GUI package exports
│       ├── settings.py      # Tabbed settings window (dark theme)
│       └── about.py         # About dialog
├── config/
│   └── default.json         # Default configuration (do not edit)
├── assets/                  # Icons, sounds, and other resources
├── logs/                    # Runtime log files (gitignored)
├── tests/                   # Test suite
├── run.bat                  # Windows launcher with venv detection
├── run_silent.pyw           # Console-less launcher
├── requirements.txt         # pip dependencies
├── pyproject.toml           # PEP 621 project metadata
└── LICENSE                  # MIT License
```

### Data Flow

```
Leap Motion Sensor
       │
       ▼
  leapc-cffi (C bindings)
       │
       ▼
  controller.py ──► gestures.py
       │                 │
       ▼                 ▼
  pynput (mouse)    State machine
       │            (click/drag/scroll/zoom/pan)
       ▼
  Screen cursor
```

---

## Troubleshooting

### Leap Motion not detected

- Make sure the **Ultraleap Tracking Service** is running (check Task Manager or the Ultraleap Control Panel)
- Verify the device shows as connected in the Ultraleap Control Panel
- Try unplugging and re-plugging the USB cable
- USB 3.0 port recommended (USB 2.0 works but with reduced performance)

### `leapc-cffi` fails to compile

- Install **Visual Studio Build Tools** with the "Desktop development with C++" workload
- Ensure `LEAPSDK_INSTALL_LOCATION` is set correctly:
  ```
  set LEAPSDK_INSTALL_LOCATION=C:\Program Files (x86)\Steam\steamapps\common\Ultraleap Gemini\LeapSDK
  ```
- Verify the path contains `LeapSDK/include/` and `LeapSDK/lib/`

### Cursor jumps or jitters

- Increase `cursor.smoothing` (try `0.5` -- `0.7`)
- Increase `cursor.dead_zone` (try `5` -- `10`)
- Reduce `cursor.sensitivity` if movements feel too amplified
- Make sure there's adequate lighting and no reflective surfaces near the sensor

### Clicks register too easily / not at all

- Adjust `gestures.pinch_engage` (higher = harder to trigger, range 0-1)
- Adjust `gestures.pinch_release` (lower = must open fingers more to release)
- The gap between engage and release values creates hysteresis -- keep at least 0.2 difference

### Overlay not showing

- Press `Ctrl+Alt+O` to toggle
- Check that `overlay.enabled` is `true` in your config
- The overlay requires a compositor / DWM (standard on Windows 10/11)

### Application won't start

- Check `logs/` for error output
- Verify all dependencies: `pip install -r requirements.txt`
- Run with the console visible (`run.bat` or `python -m src.main`) to see error output

---

## Contributing

Contributions are welcome. To get started:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/your-feature`)
3. Commit your changes (`git commit -m "Add your feature"`)
4. Push to your branch (`git push origin feature/your-feature`)
5. Open a Pull Request

Please keep PRs focused and include a clear description of what changed and why.

---

## License

This project is licensed under the **MIT License** -- see the [LICENSE](LICENSE) file for details.

```
Copyright (c) 2026 Vhaloo
```

---

## Credits

- **[Ultraleap](https://www.ultraleap.com/)** -- Leap Motion hardware and the Gemini tracking SDK
- **[leapc-python-bindings](https://github.com/ultraleap/leapc-python-bindings)** -- Official Python bindings for the Leap Motion C API
- **[pynput](https://github.com/moses-palmer/pynput)** -- Cross-platform mouse and keyboard control
- **[pystray](https://github.com/moses-palmer/pystray)** -- System tray icon support
- **[Pillow](https://python-pillow.org/)** -- Image processing for icons and overlays
- **[NumPy](https://numpy.org/)** -- Fast array math for tracking data
- **[screeninfo](https://github.com/rr-/screeninfo)** -- Multi-monitor screen geometry
- **[pywinctl](https://github.com/Kalmat/PyWinCtl)** -- Window targeting and management
- Built with **Python** and **tkinter**

---

<p align="center">
  <sub>Made with hands (literally) by <a href="https://github.com/vhaloo">Vhaloo</a></sub>
</p>

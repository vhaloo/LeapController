# LeapController

Control the Windows pointer with an Ultraleap Leap Motion camera. Point with either hand, pinch to click or drag, and use both hands to scroll, pan, or zoom.

[Download LeapController 0.0.3 for Windows x64](https://github.com/vhaloo/LeapController/releases/download/v0.0.3/LeapController-0.0.3-windows-x64.zip) · [Release notes and SHA-256](https://github.com/vhaloo/LeapController/releases/tag/v0.0.3)

![LeapController Overview showing the practice pointer and simulated hands in Demo mode](docs/overview.png)

## Start here

1. Install [Ultraleap Hand Tracking](https://www.ultraleap.com/downloads/) for your camera and select the SDK component. For the original Leap Motion Controller, use a compatible Gemini build. The Steam Gemini installation works with the 0.0.3 runtime.
2. Connect the camera and confirm tracking in the Ultraleap Control Panel. Place a tabletop camera flat in front of your keyboard with the tracking surface facing up. [Ultraleap tabletop setup](https://docs.ultraleap.com/hand-tracking/desktop-setup.html)
3. Extract the entire ZIP and open **LeapController.exe**. The Windows ZIP includes the application runtime. Keep the `_internal` folder beside the executable.
4. Wait for **Camera ready** and move an open hand into view. Choose **Practice with your hand** to try the gestures with the pointer inside **Hand view**, or choose **Resume tracking** to control Windows. Fresh settings launch paused.

Use **Ctrl + Alt + L** to pause or resume from another app. Reopen the window from the notification-area icon. The window’s Close button sends it to the tray when the icon is available. **Quit** exits the controller.

### Requirements

- 64-bit Windows 10 or 11, an Ultraleap camera, and its compatible Gemini or Hyperion Tracking Service with the LeapC SDK.
- A USB connection that supports your camera. Start with a direct port if the camera repeatedly disappears.
- Python 3.10 or later with Tkinter is needed for a source install. The Windows ZIP includes Python and Tkinter.

### Live camera preview

**Overview → Hand view** shows the Leap Motion's real grayscale infrared feed with the hand skeleton drawn over it. The app pairs each image and pose by the SDK frame and device IDs. It projects the joints through the left camera's measured pose and lens model, then scales the video and drawing together.

Use **Skeleton view** to switch to the diagram. Choose **Live camera** to return to video. The app requests infrared images only while this view is visible. Pixels are processed in memory. Preview supports the SDK's 8-bit infrared stream and the [LeapC camera calibration functions](https://docs.ultraleap.com/api-reference/tracking-api/leapc-guide/images.html).

To open live preview with a practice pointer, run `leapcontroller --preview` or `.\LeapController.exe --preview`. Use `--demo` for simulated hands without a sensor.

## Gestures

Use a single hand for pointing and clicks. The **Preferred hand** setting determines which hand points when both are visible. A lone hand can point even when you prefer the other side.

| Do this | Action |
| --- | --- |
| Move one open hand | Move the pointer |
| Pinch thumb and index, then release | Left click at the point where the pinch started |
| Make two quick pinches over the same target | Double-click using Windows’ double-click timing |
| Hold an index pinch until the drag begins | Hold the left button. Move your hand, then release to drop |
| Pinch thumb and middle finger, then release | Right click |
| Hold your other hand in a fist and move the open pointing hand up or down | Vertical scroll |
| Move two open hands together | Pan using the middle mouse button |
| Spread two fists apart or bring them together | Zoom using Ctrl + mouse wheel |
| Hold two fists still | Quit after the configured time when the quit gesture is enabled |

Applications decide what middle-button drag and Ctrl + wheel do. In **Gestures**, choose **Other-hand pinch** as an alternate right click, disable two-hand gestures, or turn off the quit gesture. **Touch plane** mode uses forward depth to press the left button and withdrawal to release it.

### Global shortcuts

| Shortcut | Action |
| --- | --- |
| Ctrl + Alt + L | Pause or resume pointer input |
| Ctrl + Alt + O | Show or hide the floating hand overlay |
| Ctrl + S while the settings window is focused | Apply settings |

## Tune your setup

- **Calibrate reach** on the **Pointer** tab. Use one relaxed hand to capture comfortable lower-left and upper-right positions. The cursor pauses while you calibrate. The new range is applied immediately. Resume from **Overview** after checking it in Practice.
- **Target display** switches between the primary display and all displays. Horizontal and vertical reach can be tuned independently.
- **Stability** filters small movements and adapts to faster motion. **Dead zone** ignores small pointer changes in pixels. Start by calibrating, then increase stability if the pointer still jitters.
- **Pinch engage** sets how firmly to close the pinch. **Pinch release** sets how far to open it again. Keep release below engage. Increase the hold time if quick clicks are becoming drags.
- **Preferences** controls the overlay, sounds, tray notifications, and Windows sign-in. **Resume tracking on launch** saves your startup preference. The Overview button pauses or resumes the current session.
- **Profiles** saves reusable settings as JSON. Use **Import** to add an existing profile and **Load** to apply it. Launch preferences and global hotkeys stay with your installation when you load a profile.

### Settings and upgrades

Open **Help → Settings folder** to find the files on your machine. A fresh install stores settings at `%LOCALAPPDATA%\LeapController\config\user.json` and profiles in `%LOCALAPPDATA%\LeapController\config\profiles\`. An upgraded source checkout reads its existing `config\user.json` and profiles in place. To bring a configuration to a separate portable copy, put the old `config` folder beside its executable or launch with `--config` pointing at the old folder.

Settings are layered over the [shipped defaults](src/default.json). Edits are validated before saving. If a settings file is unreadable or has invalid values, the application shows a message and saves a recovery copy when you next apply settings.

Edit JSON while LeapController is closed. Common options include `interaction_box` X/Y limits in millimeters, `gestures.pinch_engage`, `gestures.pinch_release`, `gestures.exit_hold_time`, `overlay.hand_color`, and the two `keybinds` strings. Use forms such as `ctrl+alt+l` or an empty string to disable that shortcut. The current profile contains the full settings snapshot.

## Diagnose a problem

| What you see | What to check |
| --- | --- |
| **LeapC runtime missing** | Re-run the tracking installer with its SDK component. For a custom installation, set `LEAPSDK_INSTALL_LOCATION` to the absolute LeapSDK directory or the x64 `LeapC.dll`. |
| **Tracking service unavailable** | Open the Ultraleap Control Panel and check that its Tracking Service is running. The app retries the connection. |
| **Waiting for a camera** | Plug the camera directly into the PC and confirm it appears in the Control Panel. |
| **Waiting for frames** | Check that the Control Panel shows tracking and that your camera orientation matches **Pointer → Camera orientation**. |
| **Background tracking is off** | Turn on **Allow Background Apps** in the Ultraleap Control Panel so the tracker can work while another app is focused. |
| **Waiting for IR** in Hand view | Confirm tracking in the Ultraleap Control Panel. Enable **Allow Images** if your tracking software offers that setting. Use **Skeleton view** to check poses while troubleshooting. |
| **Camera ready** with **Tracking paused** | Choose **Resume tracking** or press Ctrl + Alt + L. |
| Target window stays inactive | The `--window` filter checks the foreground window title. Windows accepts injected input in same- or lower-integrity applications. [Microsoft input documentation](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput) |
| Pointer returns jumpily at the edge of a display | Calibrate X and Y reach, check your selected display, and keep **Keep the pointer on a display** enabled when your layout has gaps. |
| You need a log | **Help → Open log** opens the rotating log. Logs include runtime paths and errors. The app processes joint coordinates in memory. |

Run `leapcontroller --doctor` from a source install, or `.\LeapController.exe --doctor` from a portable folder. The check reports runtime, camera count, and tracking rate without starting pointer control. For an equipment-free demonstration, launch with `--demo`.

## Run from source

Install x64 Python with Tkinter. From a PowerShell window in the checkout:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m src
```

`run.bat` automatically uses the checkout's `.venv` when present. Open `run_silent.pyw` for a console-free source launch. Both entry points use the installed LeapC runtime directly.

```powershell
.\.venv\Scripts\leapcontroller.exe --version
.\.venv\Scripts\leapcontroller.exe --doctor
.\.venv\Scripts\leapcontroller.exe --preview
.\.venv\Scripts\leapcontroller.exe --demo
.\.venv\Scripts\leapcontroller.exe --paused --window "MeshLab"
.\.venv\Scripts\leapcontroller.exe --config "D:\LeapController Settings" --no-tray
```

Use `--help` for all flags, including `--minimized`, `--no-overlay`, and `--verbose`. A portable launch takes the same flags after `LeapController.exe`.

## Develop and build

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m pip install 'pyinstaller>=6,<7'
.\.venv\Scripts\python.exe tools/build_windows.py
```

The build produces a Windows x64 ZIP and SHA-256 file in `dist\`. The ZIP uses the installed Ultraleap runtime. Dependencies and their license notices ship with the app. Verify the extracted app with `--demo`, `--doctor`, and `--preview` with a camera attached. Use **Practice with your hand** before checking live pointer input.

- [`tracking.py`](src/tracking.py) binds to the local LeapC API. [`session.py`](src/session.py) handles reconnects, frame pairing and timeout. [`camera.py`](src/camera.py) projects joints into the camera's frame.
- [`gestures.py`](src/gestures.py) recognizes poses and emits motion and button actions. [`controller.py`](src/controller.py) applies them and maps sensor coordinates to displays.
- [`app.py`](src/app.py) connects tracking, hotkeys, tray, sounds, and the Tk interface. [`tests/`](tests) exercises gesture timing, button release, displays, migration, the LeapC event layouts, and pixel alignment in the preview.

The reference points for 0.0.3 were the [LeapC API guide](https://docs.ultraleap.com/api-reference/tracking-api/leapc-guide.html), the [1 € filter’s speed-dependent smoothing](https://github.com/casiez/OneEuroFilter), and [Ultraleap TouchFree’s calibration and touch-plane code](https://github.com/ultraleap/TouchFree/tree/develop/TF_Service_dotNet/TouchFree). LeapController uses its own Windows interface and gesture implementation.

[Report an issue](https://github.com/vhaloo/LeapController/issues) · [Version history](PROJECT_HISTORY.md) · [MIT license](LICENSE)

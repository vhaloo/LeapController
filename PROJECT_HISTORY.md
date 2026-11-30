# LeapController version history

## 0.0.3 · 2026-11-30

- Added a portable Windows x64 release and direct support for the installed Ultraleap LeapC runtime. Source installs use standard Python dependencies.
- Rebuilt the settings window around camera status, live hand feedback, pause/resume, and a virtual pointer for practice. Added two-point reach calibration and a simulated preview for users without a camera.
- Composited the hand skeleton on real infrared video using matching SDK frame IDs and camera calibration.
- Added display-aware cursor mapping, velocity-adaptive smoothing, immediate click delivery with pinch aim stabilization, and distinct index and middle-finger pinches.
- Added fractional accumulation for scroll and zoom, restored middle-button motion in pan mode, and used Ctrl + wheel for zoom.
- Added automatic reconnection and button release on lost or stalled tracking, pause, and focus changes when using a window filter.
- Preserved existing settings and profiles with atomic saves, validation, and recovery copies. Added diagnostics, hardware-free tests, and a repeatable Windows build.

## 0.0.2 · 2026-06-10

- Added independent horizontal and vertical sensitivity and automatic adjustment for wide displays.
- Reworked the settings into scrollable tabs with inline explanations.
- Added pinch smoothing, thumb-to-middle-finger right-click detection, and depth-based wall clicks with hysteresis.
- Updated project attribution to Vhaloo.

## 0.0.1 · 2026-06-10

- Initial release with shared cursor sensitivity, pinch gestures, and the hand overlay.

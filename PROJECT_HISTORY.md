# Project History: LeapController

This document serves as the history and state log for **LeapController**, a gesture-based mouse utility for Ultraleap Leap Motion controllers.

---

## Current Status: Version 0.0.2

All features requested for release **0.0.2** have been successfully implemented, tested via the smoke test suite, and committed to git.

### Changes & New Features in v0.0.2

1. **Replaced "Crafts by Crow" with "Vhaloo"**
   - Cleaned all project references (configs, source code, metadata, README, LICENSE) to use `Vhaloo` as the developer name.
2. **Improved Settings GUI with Explanations**
   - Redesigned General, Cursor, Gestures, and Overlay settings tabs to feature scrollable containers.
   - Added helpful inline descriptions explaining the exact function of every toggle, slider, and dropdown setting.
   - The scrollable containers automatically handle mouse wheel scrolling and resize dynamically with the window.
3. **Sturdier Gesture Click & Right Click**
   - Implemented real pinch strength smoothing (`gestures.pinch_smoothing`) utilizing the existing config slider.
   - Added primary hand thumb/middle-finger pinch detection for right click. The distance between the thumb and middle finger tip is converted to a normalized strength, smoothed, and matched against activation/release thresholds with double-threshold hysteresis.
4. **Touchscreen Wall Click Mode**
   - Created a new "Wall" click mode under the gestures configuration.
   - Moving the hand forward in the Z-axis past a threshold Z depth (e.g. -30mm) simulates touching a physical screen (triggers `LEFT_DOWN` / Drag start). Pulling the hand back past the threshold plus release hysteresis (e.g. -15mm) releases the click.
5. **Split Sensitivity & Resolution Auto-Adjust**
   - Separated mouse sensitivity into Horizontal (X) and Vertical (Y) settings.
   - Added an **Auto-Adjust Sensitivity** button in the Cursor tab that combines all detected screens to compute the virtual display resolution, calculates optimal cursor sensitivities based on aspect ratio, updates GUI variables, and notifies the user.

---

## Version History

### [v0.0.2] — 2026-06-10 (Current)
- Feat: Split X/Y sensitivities.
- Feat: Auto-adjust sensitivity button using virtual screen bounds.
- Feat: Scrollable settings tabs with inline explanations.
- Feat: Hysteresis-based touchscreen "wall" click mode using Z-axis depth.
- Feat: Smoothed and sturdier right-click gesture (middle-finger pinch).
- Refactor: Replaced all occurrences of "Crafts by Crow" with "Vhaloo".

### [v0.0.1] — 2026-06-10 (Baseline)
- Initial working baseline version containing the original hand overlay, single-axis sensitivity, and pinch gestures.
- Cleaned of historical personal access tokens.
- Tagged `v0.0.1` and pushed to GitHub.

---

## Active Breakpoint (ADHD Accommodation)
- **Status:** v0.0.2 features fully coded and smoke-tested.
- **Git State:** v0.0.1 committed, tagged, and pushed. v0.0.2 changes are currently unstaged.
- **Next Steps:** Stage v0.0.2 changes, commit as `release: v0.0.2 new features`, tag `v0.0.2`, and push to GitHub.

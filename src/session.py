"""Monitor the LeapC connection and report actionable tracking states."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, replace
from pathlib import Path
from threading import Event as StopEvent
from typing import Callable

from .camera import CameraPreview, CaptureMatcher
from .tracking import BACKGROUND_FRAMES, Event, Hand, LeapConnection, LeapError
from .utils import find_leap_runtime

logger = logging.getLogger("LeapController.session")
STALE_AFTER = 0.3


@dataclass(frozen=True, slots=True)
class TrackingStatus:
    state: str = "starting"
    runtime: Path | None = None
    cameras: int = 0
    fps: float = 0
    detail: str = ""

    @property
    def label(self) -> str:
        return {
            "starting": "Connecting to Ultraleap",
            "missing_sdk": "LeapC runtime missing",
            "runtime_error": "Ultraleap connection error",
            "offline": "Tracking service unavailable",
            "no_camera": "Waiting for a camera",
            "waiting_frames": "Waiting for frames",
            "background_blocked": "Background tracking is off",
            "ready": "Camera ready",
            "preview": "Simulated camera",
        }[self.state]

    @property
    def hint(self) -> str:
        return self.detail or {
            "starting": "Looking for the Ultraleap Tracking Service.",
            "missing_sdk": "Install Ultraleap Tracking and select the SDK component.",
            "runtime_error": "Check the Tracking Service and SDK installation.",
            "offline": "Open the Ultraleap Control Panel and verify the Tracking Service is running.",
            "no_camera": "Connect the sensor and confirm it appears in the Ultraleap Control Panel.",
            "waiting_frames": "Check tracking in the Ultraleap Control Panel and try a direct USB port.",
            "background_blocked": "Enable Allow Background Apps in the Ultraleap Control Panel.",
            "ready": "Rest your wrist and hover one open hand above the camera.",
            "preview": "The pointer and gestures are simulated inside this window.",
        }[self.state]


def watch_tracking(
    stop: StopEvent,
    on_status: Callable[[TrackingStatus], None],
    on_frame: Callable[[tuple[Hand, ...]], None],
    on_loss: Callable[[], None],
    orientation: Callable[[], str] | None = None,
    *,
    read_hands: bool = True,
    wants_camera: Callable[[], bool] | None = None,
    on_camera: Callable[[CameraPreview | None], None] | None = None,
) -> None:
    previous = TrackingStatus()

    def report(status: TrackingStatus):
        nonlocal previous
        if status.state != previous.state or status.detail != previous.detail:
            logger.info("%s%s", status.label, f" ({status.detail})" if status.detail else "")
        if status != previous:
            previous = status
            on_status(status)

    while not stop.is_set():
        runtime = find_leap_runtime()
        if runtime is None:
            report(TrackingStatus("missing_sdk"))
            stop.wait(2)
            continue
        try:
            with LeapConnection(runtime) as connection:
                report(TrackingStatus("starting", runtime))
                _poll(connection, stop, report, on_frame, on_loss, orientation, read_hands, wants_camera, on_camera)
        except LeapError as exc:
            report(TrackingStatus("runtime_error", runtime, detail=str(exc)))
        finally:
            on_loss()
            if on_camera:
                on_camera(None)
        stop.wait(1)


def _poll(connection, stop, report, on_frame, on_loss, orientation, read_hands, wants_camera=None, on_camera=None):
    status = TrackingStatus("starting", connection.path)
    last_frame: float | None = None
    now = time.monotonic()
    deadline = now + 3
    next_update = 0.0
    connected = False
    requested_mode = ""
    background_allowed = None
    camera_requested = False
    next_image = 0.0
    frames = CaptureMatcher()

    def show_pair(pair):
        if pair and on_camera:
            on_camera(connection.compose(*pair))

    while not stop.is_set():
        event = connection.poll(read_hands=read_hands, read_image=camera_requested and now >= next_image)
        now = time.monotonic()
        if (event is not None and event.type == Event.CONNECTION_LOST) or (not connected and now >= deadline):
            report(replace(status, state="offline", cameras=0, fps=0))
            break

        if event is not None:
            if event.type == Event.CONNECTION:
                connected = True
                next_update = now + 0.5
                connection.request_background_frames()
                status = replace(status, state="no_camera", cameras=connection.device_count())
            elif event.type in (Event.DEVICE, Event.DEVICE_LOST, Event.DEVICE_FAILURE):
                status = replace(status, cameras=connection.device_count())
                if event.type != Event.DEVICE:
                    last_frame = None
                    on_loss()
                    frames.reset()
                    if on_camera:
                        on_camera(None)
            elif event.type == Event.TRACKING:
                if last_frame is not None and now - last_frame > STALE_AFTER:
                    on_loss()
                last_frame = now
                status = replace(status, cameras=max(1, status.cameras), fps=round(event.fps))
                on_frame(event.hands)
                if camera_requested and event.capture:
                    show_pair(frames.pose(event.capture, event.hands))
            elif event.image and camera_requested:
                show_pair(frames.image(event.image))
                next_image = now + (1 / 34)
            elif event.type == Event.POLICY and event.flags is not None:
                background_allowed = bool(event.flags & BACKGROUND_FRAMES)

        if not connected:
            continue

        if wants_camera and connection.camera_supported:
            desired = wants_camera()
            if desired != camera_requested:
                camera_requested = desired
                frames.reset()
                next_image = now
                try:
                    connection.set_image_policy(desired)
                except LeapError as exc:
                    logger.warning("Camera preview policy unavailable: %s", exc)
                if not desired and on_camera:
                    on_camera(None)
            elif desired:
                show_pair(frames.expired_image(now))

        if now >= next_update:
            next_update = now + 0.5
            if not last_frame:
                status = replace(status, cameras=connection.device_count())
            if orientation and status.cameras:
                mode = orientation()
                if requested_mode != mode:
                    on_loss()
                    connection.set_mode(mode)
                    requested_mode = mode

        if last_frame is not None and now - last_frame > STALE_AFTER:
            last_frame = None
            on_loss()

        if last_frame is not None:
            state = "ready"
        elif status.cameras:
            state = "background_blocked" if background_allowed is False else "waiting_frames"
        else:
            state = "no_camera"
        status = replace(status, state=state, fps=status.fps if last_frame is not None else 0)
        report(status)


def diagnose(seconds: float = 4) -> TrackingStatus:
    """Probe the camera through LeapC without creating an input controller."""
    stop = StopEvent()
    status = TrackingStatus()
    started = time.monotonic()

    def update(current: TrackingStatus):
        nonlocal status
        status = current
        if (current.state == "ready" and current.fps) or current.state in {"missing_sdk", "offline", "runtime_error"}:
            stop.set()

    from threading import Timer

    timer = Timer(seconds, stop.set)
    timer.daemon = True
    timer.start()
    try:
        watch_tracking(stop, update, lambda _: None, lambda: None, read_hands=False)
    finally:
        timer.cancel()
    if status.state == "starting" and time.monotonic() - started >= seconds:
        return replace(status, state="offline")
    return status

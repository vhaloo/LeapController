"""Read hand tracking from the installed Ultraleap LeapC runtime.

LeapC owns event buffers until the next poll. The tracking thread copies only
the hand and joint values the app uses before polling again.
"""

from __future__ import annotations

import ctypes as C
import logging
import math
import time
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path
from typing import NamedTuple

from .camera import CameraPreview, Capture, InfraredFrame, ProjectedHand, camera_ray
from .utils import find_leap_runtime

logger = logging.getLogger("LeapController.tracking")

_TIMEOUT = 0xE2010004
_NOT_CONNECTED = 0xE2010005
BACKGROUND_FRAMES = 1
IMAGE_POLICY = 2
_LEFT_CAMERA = 1
_IR_FORMAT = 0x317249
_TRACKING_MODES = {"desktop": 0, "hmd": 1, "screentop": 2}
_MODE_NAMES = {value: name for name, value in _TRACKING_MODES.items()}


class Event(IntEnum):
    CONNECTION = 1
    CONNECTION_LOST = 2
    DEVICE = 3
    DEVICE_FAILURE = 4
    POLICY = 5
    TRACKING = 0x100
    DEVICE_LOST = 0x104
    IMAGE = 0x109
    TRACKING_MODE = 0x10B


class Point(NamedTuple):
    x: float
    y: float
    z: float = 0.0


@dataclass(frozen=True, slots=True)
class Hand:
    id: int
    side: str
    palm: Point
    pinch: float = 0.0
    grab: float = 0.0
    fingers: tuple[tuple[Point, ...], ...] = ()
    confidence: float = 1.0


class LeapError(RuntimeError):
    """The tracking runtime failed to load or perform an operation."""


class _Packed(C.Structure):
    _pack_ = 1


class _Vector(_Packed):
    _fields_ = [("x", C.c_float), ("y", C.c_float), ("z", C.c_float)]

    def point(self) -> Point:
        return Point(self.x, self.y, self.z)


class _Bone(_Packed):
    _fields_ = [
        ("prev_joint", _Vector), ("next_joint", _Vector),
        ("width", C.c_float), ("rotation", C.c_float * 4),
    ]


class _Digit(_Packed):
    _fields_ = [
        ("finger_id", C.c_int32), ("bones", _Bone * 4), ("is_extended", C.c_uint32),
    ]


class _Palm(_Packed):
    _fields_ = [
        ("position", _Vector), ("stabilized_position", _Vector),
        ("velocity", _Vector), ("normal", _Vector), ("width", C.c_float),
        ("direction", _Vector), ("orientation", C.c_float * 4),
    ]


class _Hand(_Packed):
    _fields_ = [
        ("id", C.c_uint32), ("flags", C.c_uint32), ("type", C.c_int32),
        ("confidence", C.c_float), ("visible_time", C.c_uint64),
        ("pinch_distance", C.c_float), ("grab_angle", C.c_float),
        ("pinch_strength", C.c_float), ("grab_strength", C.c_float),
        ("palm", _Palm), ("digits", _Digit * 5), ("arm", _Bone),
    ]


class _FrameHeader(_Packed):
    _fields_ = [("reserved", C.c_void_p), ("frame_id", C.c_int64), ("timestamp", C.c_int64)]


class _TrackingFrame(_Packed):
    _fields_ = [
        ("info", _FrameHeader), ("tracking_frame_id", C.c_int64),
        ("n_hands", C.c_uint32), ("hands", C.POINTER(_Hand)), ("framerate", C.c_float),
    ]


class _ImageProperties(_Packed):
    _fields_ = [
        ("type", C.c_int32), ("format", C.c_int32), ("bpp", C.c_uint32),
        ("width", C.c_uint32), ("height", C.c_uint32), ("reserved", C.c_float * 4),
    ]


class _Image(_Packed):
    _fields_ = [
        ("properties", _ImageProperties), ("matrix_version", C.c_uint64),
        ("distortion", C.c_void_p), ("data", C.c_void_p), ("offset", C.c_uint32),
    ]


class _ImagePair(_Packed):
    _fields_ = [("info", _FrameHeader), ("eyes", _Image * 2)]


class _Message(_Packed):
    _fields_ = [
        ("size", C.c_uint32), ("type", C.c_int32),
        ("pointer", C.c_void_p), ("device_id", C.c_uint32),
    ]


@dataclass(frozen=True, slots=True)
class TrackingEvent:
    type: int
    hands: tuple[Hand, ...] = ()
    fps: float = 0.0
    flags: int | None = None
    mode: str | None = None
    capture: Capture | None = None
    image: InfraredFrame | None = None


class LeapConnection:
    """A single-thread-owned connection to Gemini/Hyperion LeapC."""

    def __init__(self, dll: Path | None = None):
        dll = dll if dll is not None else find_leap_runtime()
        if dll is None:
            raise LeapError("LeapC.dll is missing. Install Ultraleap Tracking with its SDK option.")
        if C.sizeof(C.c_void_p) != 8 or not hasattr(C, "WinDLL"):
            raise LeapError("LeapController requires 64-bit Windows and 64-bit Python.")
        self.path = dll
        try:
            self._dll = C.WinDLL(str(dll))
            self._bind("LeapCreateConnection", (C.c_void_p, C.POINTER(C.c_void_p)))
            self._bind("LeapOpenConnection", (C.c_void_p,))
            self._bind("LeapPollConnection", (C.c_void_p, C.c_uint32, C.POINTER(_Message)))
            self._bind("LeapGetDeviceList", (C.c_void_p, C.c_void_p, C.POINTER(C.c_uint32)))
            self._bind("LeapSetPolicyFlags", (C.c_void_p, C.c_uint64, C.c_uint64))
            self._bind("LeapSetTrackingMode", (C.c_void_p, C.c_int32))
            self._bind("LeapDestroyConnection", (C.c_void_p,), None)
        except (OSError, AttributeError) as exc:
            raise LeapError(f"Cannot load the Ultraleap runtime at {dll}. Install Gemini or Hyperion with its SDK option.") from exc
        self._handle = C.c_void_p()
        self._extrinsics: dict[int, tuple[float, ...]] = {}
        self._camera_matrix_version = 0
        self.camera_supported = hasattr(self._dll, "LeapExtrinsicCameraMatrix") and hasattr(self._dll, "LeapRectilinearToPixel")
        if self.camera_supported:
            self._bind("LeapExtrinsicCameraMatrix", (C.c_void_p, C.c_int32, C.POINTER(C.c_float)), None)
            self._bind("LeapRectilinearToPixel", (C.c_void_p, C.c_int32, _Vector), _Vector)

    def _bind(self, name, args, result=C.c_uint32):
        function = getattr(self._dll, name)
        function.argtypes = args
        function.restype = result

    @staticmethod
    def _check(code: int, operation: str):
        if code:
            raise LeapError(f"{operation} failed (LeapC 0x{code:08X}).")

    def __enter__(self):
        self._check(self._dll.LeapCreateConnection(None, C.byref(self._handle)), "Create connection")
        try:
            self._check(self._dll.LeapOpenConnection(self._handle), "Open connection")
        except LeapError:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_exc):
        self._dll.LeapDestroyConnection(self._handle)
        self._handle = C.c_void_p()

    def request_background_frames(self) -> None:
        self._check(self._dll.LeapSetPolicyFlags(self._handle, BACKGROUND_FRAMES, 0), "Request background tracking")

    def set_image_policy(self, enabled: bool) -> None:
        flags = (IMAGE_POLICY, 0) if enabled else (0, IMAGE_POLICY)
        self._check(self._dll.LeapSetPolicyFlags(self._handle, *flags), "Set camera preview policy")

    def compose(self, image: InfraredFrame, hands: tuple[Hand, ...]) -> CameraPreview:
        calibration = image.calibration
        if calibration != self._camera_matrix_version:
            return CameraPreview(image, (), time.monotonic())
        matrix = self._extrinsics.get(calibration)
        if matrix is None and hands:
            native = (C.c_float * 16)()
            self._dll.LeapExtrinsicCameraMatrix(self._handle, _LEFT_CAMERA, native)
            matrix = tuple(native)
            if abs(matrix[15] - 1.0) < 0.01 and all(map(math.isfinite, matrix)):
                self._extrinsics = {calibration: matrix}
            else:
                matrix = None

        def project(point: Point) -> tuple[float, float] | None:
            ray = camera_ray(point, matrix) if matrix else None
            if ray is None:
                return None
            pixel = self._dll.LeapRectilinearToPixel(self._handle, _LEFT_CAMERA, _Vector(*ray, 1.0))
            if all(map(math.isfinite, (pixel.x, pixel.y))) and 0 <= pixel.x < image.width and 0 <= pixel.y < image.height:
                return pixel.x, pixel.y
            return None

        projected = tuple(
            ProjectedHand(hand.side, project(hand.palm),
                          tuple(tuple(project(p) for p in finger) for finger in hand.fingers))
            for hand in hands
        ) if matrix else ()
        return CameraPreview(image, projected, time.monotonic())

    def set_mode(self, mode: str) -> None:
        self._check(self._dll.LeapSetTrackingMode(self._handle, _TRACKING_MODES[mode]), "Set tracking orientation")

    def device_count(self) -> int:
        count = C.c_uint32()
        self._check(self._dll.LeapGetDeviceList(self._handle, None, C.byref(count)), "List cameras")
        return count.value

    def poll(self, timeout_ms: int = 50, *, read_hands: bool = True, read_image: bool = False) -> TrackingEvent | None:
        message = _Message(size=C.sizeof(_Message))
        result = self._dll.LeapPollConnection(self._handle, timeout_ms, C.byref(message))
        if result == _TIMEOUT:
            return None
        if result == _NOT_CONNECTED:
            return TrackingEvent(Event.CONNECTION_LOST)
        self._check(result, "Read tracking events")

        if message.type == Event.POLICY and message.pointer:
            return TrackingEvent(message.type, flags=C.cast(message.pointer, C.POINTER(C.c_uint32))[1])
        if message.type == Event.TRACKING_MODE and message.pointer:
            # LEAP_TRACKING_MODE_EVENT starts with a reserved word.
            mode = C.cast(message.pointer, C.POINTER(C.c_uint32))[1]
            return TrackingEvent(message.type, mode=_MODE_NAMES.get(mode))
        if message.type == Event.IMAGE and message.pointer:
            pair = C.cast(message.pointer, C.POINTER(_ImagePair)).contents
            eye = pair.eyes[0]
            info = eye.properties
            self._camera_matrix_version = eye.matrix_version
            if (read_image and eye.data and info.format == _IR_FORMAT and info.bpp == 1
                    and 0 < info.width <= 4096 and 0 < info.height <= 4096):
                capture = Capture(message.device_id, pair.info.frame_id, pair.info.timestamp)
                pixels = C.string_at(eye.data + eye.offset, info.width * info.height)
                return TrackingEvent(message.type, image=InfraredFrame(
                    capture, info.width, info.height, pixels, eye.matrix_version,
                ))
        if message.type != Event.TRACKING or not message.pointer:
            return TrackingEvent(message.type)

        frame = C.cast(message.pointer, C.POINTER(_TrackingFrame)).contents
        hands = ()
        if read_hands and frame.hands and frame.n_hands <= 16:
            hands = tuple(
                hand for raw in frame.hands[:frame.n_hands]
                if (hand := _copy_hand(raw)) is not None
            )
        fps = frame.framerate if math.isfinite(frame.framerate) else 0.0
        capture = Capture(message.device_id, frame.info.frame_id, frame.info.timestamp)
        return TrackingEvent(Event.TRACKING, hands, fps, capture=capture)


def _copy_hand(raw: _Hand) -> Hand | None:
    palm = raw.palm.position.point()
    if raw.type not in (0, 1) or not all(math.isfinite(v) for v in (*palm, raw.pinch_strength, raw.grab_strength)):
        return None
    fingers = tuple(
        tuple(bone.prev_joint.point() for bone in digit.bones) + (digit.bones[3].next_joint.point(),)
        for digit in raw.digits
    )
    return Hand(raw.id, "right" if raw.type else "left", palm, raw.pinch_strength,
                raw.grab_strength, fingers, raw.confidence)

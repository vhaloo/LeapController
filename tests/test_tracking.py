"""Verify the LeapC layouts and camera state transitions without hardware."""

import ctypes as C
from pathlib import Path
from threading import Event
from unittest import TestCase
from unittest.mock import patch

from src.session import _poll
from src.tracking import Event as LeapEvent
from src.tracking import TrackingEvent, _Hand, _Message, _TrackingFrame, _copy_hand


class RuntimeTests(TestCase):
    def test_x64_gemini_abi_and_value_copy(self):
        if C.sizeof(C.c_void_p) != 8:
            self.skipTest("LeapController targets x64")
        self.assertEqual(C.sizeof(_Message), 20)
        self.assertEqual(C.sizeof(_TrackingFrame), 48)
        self.assertEqual(_TrackingFrame.hands.offset, 36)
        self.assertEqual(C.sizeof(_Hand), 1084)
        self.assertEqual(_Hand.digits.offset, 120)
        native = _Hand(id=41, type=1, confidence=1)
        native.palm.position.y = 221
        native.digits[1].bones[3].next_joint.x = 13
        data = _copy_hand(native)
        native.palm.position.y = 0
        self.assertEqual((data.id, data.side, data.palm.y), (41, "right", 221))
        self.assertEqual(data.fingers[1][-1].x, 13)

    def test_stream_stall_releases_before_resumed_frames(self):
        stop = Event()
        states = []
        actions = []

        class FakeConnection:
            path = Path("LeapC.dll")
            samples = iter((
                TrackingEvent(LeapEvent.CONNECTION),
                TrackingEvent(LeapEvent.DEVICE),
                TrackingEvent(LeapEvent.TRACKING, fps=115),
                None,
                TrackingEvent(LeapEvent.TRACKING, fps=115),
                TrackingEvent(LeapEvent.DEVICE_LOST),
                TrackingEvent(LeapEvent.CONNECTION_LOST),
            ))

            def poll(self, **kwargs):
                return next(self.samples)

            def device_count(self):
                return 1

            def request_background_frames(self):
                pass

        with patch("src.session.time.monotonic", side_effect=(0, 0, 0.05, 0.10, 0.45, 0.5, 0.6, 0.65)):
            _poll(
                FakeConnection(), stop, lambda status: states.append(status.state),
                lambda hands: actions.append("frame"), lambda: actions.append("release"),
                None, True,
            )
        self.assertEqual(actions, ["frame", "release", "frame", "release"])
        self.assertIn("ready", states)
        self.assertIn("waiting_frames", states)
        self.assertEqual(states[-1], "offline")

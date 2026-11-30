"""Exercise gesture output, timing, rearming, and display boundaries."""

from __future__ import annotations

import tempfile
from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

from src.config_manager import ConfigManager
from src.controller import CursorMapper, LeapMouseController
from src.gestures import GestureEngine
from src.tracking import Hand, Point
from src.utils import Rect


class Mouse:
    def __init__(self):
        self.events = []

    def move_to(self, point):
        self.events.append(("position", *point))

    def move(self, dx, dy):
        self.events.append(("move", dx, dy))

    def press(self, button):
        self.events.append(("press", button))

    def release(self, button):
        self.events.append(("release", button))

    def click(self, button):
        self.events.append(("click", button))

    def wheel(self, steps, zoom):
        self.events.append(("zoom" if zoom else "wheel", steps))


class InputTests(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cfg = ConfigManager(temp.name)
        self.cfg.update({
            "general.enabled": True, "cursor.smoothing": 0, "cursor.dead_zone": 0,
            "gestures.pinch_smoothing": 0,
        })
        self.mouse = Mouse()
        self.status = []
        self.controller = LeapMouseController(
            self.cfg, GestureEngine(self.cfg), self.status.append,
            mouse=self.mouse, displays=[Rect(0, 0, 1200, 900)],
        )
        self.open = Hand(1, "right", Point(0, 225))
        self.pinch = replace(self.open, pinch=1.0)
        self.left = Hand(2, "left", Point(-75, 225))

    def frame(self, at, *hands):
        self.controller.process_frame(hands, at)

    def actions(self, kind):
        return [event for event in self.mouse.events if event[0] == kind]

    def test_quick_pinch_clicks_immediately_and_anchors_aim(self):
        self.frame(1, self.open)
        self.frame(1.02, replace(self.pinch, palm=Point(20, 228)))
        self.frame(1.10, replace(self.open, palm=Point(50, 220)))
        self.assertEqual(self.mouse.events, [("position", 600, 450), ("click", "left")])
        self.frame(1.14, self.open)
        self.frame(1.17, self.pinch)
        self.frame(1.25, self.open)
        self.assertEqual(self.actions("click"), [("click", "left")] * 2)

    def test_drag_releases_on_loss_and_reacquisition_requires_open_pose(self):
        self.frame(1, self.open)
        self.frame(1.01, self.pinch)
        self.frame(1.25, self.pinch)
        self.assertEqual(self.actions("press"), [("press", "left")])
        self.frame(1.3)
        self.frame(1.31, self.pinch)
        self.frame(1.6, self.pinch)
        self.frame(1.7, self.open)
        self.assertEqual(self.actions("release"), [("release", "left")])
        self.assertEqual(self.actions("press"), [("press", "left")])
        self.assertEqual(self.actions("click"), [])

    def test_pause_and_lost_foreground_release_the_mouse(self):
        self.controller.target_window = "example"
        with patch("src.controller.foreground_title", side_effect=["Example editor"] * 3 + ["Other"]):
            self.frame(1, self.open)
            self.frame(1.01, self.pinch)
            self.frame(1.25, self.pinch)
            self.frame(1.30, self.pinch)
        self.assertEqual(self.actions("release"), [("release", "left")])
        self.assertTrue(self.controller.get_status()["waiting_for_window"])
        self.controller.set_enabled(False)
        self.assertFalse(self.controller.get_status()["enabled"])

    def test_middle_finger_pinch_ignores_the_general_pinch_strength(self):
        fingers = ((Point(0, 0),), (Point(45, 0),), (Point(16, 0),))
        self.frame(1, self.open)
        self.frame(1.02, replace(self.pinch, fingers=fingers))
        self.frame(1.11, self.open)
        self.assertEqual(self.actions("click"), [("click", "right")])

    def test_secondary_pinch_from_two_open_hands(self):
        self.cfg.set("gestures.right_click_finger", "left_hand")
        self.frame(1, self.open, self.left)
        self.frame(1.02, self.open, replace(self.left, pinch=1))
        self.frame(1.11, self.open, self.left)
        self.assertEqual(self.actions("click"), [("click", "right")])

    def test_wall_click_arms_from_open_depth_and_has_hysteresis(self):
        self.cfg.set("gestures.click_mode", "wall")
        pushed = replace(self.open, palm=Point(0, 225, -40))
        self.frame(1, self.open)
        self.frame(1.02, pushed)
        self.frame(1.03, replace(self.open, palm=Point(0, 225, -22)))
        self.assertEqual(self.actions("release"), [])
        self.frame(1.04, self.open)
        self.assertEqual(self.actions("press"), [("press", "left")])
        self.assertEqual(self.actions("release"), [("release", "left")])

    def test_slow_scroll_and_zoom_accumulate_fractional_steps(self):
        fist = replace(self.left, grab=1)
        for index in range(24):
            self.frame(1 + index / 90, replace(self.open, palm=Point(0, 225 + index)), fist)
        self.assertEqual(self.actions("wheel"), [("wheel", 1)])
        for index in range(36):
            hand = replace(self.open, grab=1, palm=Point(index, 225))
            self.frame(2 + index / 90, hand, fist)
        self.assertEqual(self.actions("zoom"), [("zoom", 1)])

    def test_pan_moves_and_releases_before_cursor_resumes(self):
        self.frame(1, self.open, self.left)
        self.frame(1.03, replace(self.open, palm=Point(5, 230)), replace(self.left, palm=Point(-70, 230)))
        self.frame(1.05, self.open)
        self.assertEqual(self.mouse.events, [
            ("press", "middle"), ("move", 15, -15), ("release", "middle"), ("position", 600, 450),
        ])

    def test_still_fists_quit_and_slow_motion_resets_the_timer(self):
        left = replace(self.left, grab=1)
        for index in range(24):
            self.frame(1 + index / 10, replace(self.open, grab=1, palm=Point(2 * index, 225)), left)
        self.assertFalse(any(item.get("exit_requested") for item in self.status))
        still = replace(self.open, grab=1, palm=Point(46, 225))
        self.frame(3.5, still, left)
        self.frame(5.5, still, left)
        self.assertTrue(any(item.get("exit_requested") for item in self.status))

    def test_left_preferred_mirrors_the_scroll_modifier(self):
        self.cfg.set("cursor.preferred_hand", "left")
        self.frame(1, self.left, replace(self.open, grab=1))
        self.frame(1.04, replace(self.left, palm=Point(-75, 250)), replace(self.open, grab=1))
        self.assertEqual(self.actions("wheel"), [("wheel", 1)])


class MappingTests(TestCase):
    def test_negative_origin_and_non_rectangular_monitor_layout(self):
        with tempfile.TemporaryDirectory() as temp:
            cfg = ConfigManager(temp)
            cfg.update({"cursor.display": "all", "cursor.smoothing": 0, "cursor.dead_zone": 0})
            mapper = CursorMapper(cfg, [Rect(0, 0, 1920, 1080), Rect(-1280, 160, 1280, 720)])
            self.assertEqual(mapper.map(Point(-500, -50), 0), (-1280, 879))
            self.assertEqual(mapper.map(Point(500, 550), 0.1), (1919, 0))

    def test_adaptive_filter_follows_broad_motion_and_reduces_small_jitter(self):
        with tempfile.TemporaryDirectory() as temp:
            cfg = ConfigManager(temp)
            cfg.update({"cursor.smoothing": 0.9, "cursor.dead_zone": 0})
            mapper = CursorMapper(cfg, [Rect(0, 0, 1920, 1080)])
            center = mapper.map(Point(0, 225), 1)[0]
            small = mapper.map(Point(1, 225), 1.01)[0]
            fast = mapper.map(Point(80, 225), 1.02)[0]
            self.assertLess(small - center, 4)
            self.assertGreater(fast - center, 400)

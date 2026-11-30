"""Retain existing settings and profiles across edits and partial writes."""

import json
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from src.config_manager import ConfigManager, read_json
from src.gui.calibration import reach_from_points
from src.profiles import ProfileManager
from src.tracking import Point


class SettingsTests(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.cfg = ConfigManager(self.directory)

    def test_legacy_aliases_and_unknown_values_survive(self):
        old = {
            "general": {"show_overlay": False, "enabled": True},
            "gestures": {"pinch_activate": 0.78, "exit_hold_seconds": 3},
            "cursor": {"sensitivity": 2},
            "future": {"keep": "yes"},
        }
        self.cfg.user_path.write_text(json.dumps(old), encoding="utf-8-sig")
        self.cfg.load()
        self.assertEqual(self.cfg.get("gestures.pinch_engage"), 0.78)
        self.assertEqual(self.cfg.get("gestures.exit_hold_time"), 3)
        self.assertEqual(self.cfg.get("cursor.sensitivity_x"), 2)
        self.assertEqual(self.cfg.get("cursor.sensitivity_y"), 2)
        self.assertTrue(self.cfg.get("general.enabled"))
        self.assertFalse(self.cfg.get("overlay.enabled"))
        self.cfg.update({"cursor.smoothing": 0.77}, persist=True)
        self.assertEqual(read_json(self.cfg.user_path)["future"], {"keep": "yes"})

    def test_invalid_file_preserved_until_explicit_save(self):
        self.cfg.user_path.write_text("[3]", encoding="utf-8")
        self.cfg.load()
        self.assertIn("Could not read", self.cfg.warning)
        self.assertEqual(self.cfg.user_path.read_text(), "[3]")
        self.cfg.update({"overlay.enabled": False}, persist=True)
        self.assertEqual(len(list(self.directory.glob("user-recovered-*.json.bak"))), 1)
        self.assertFalse(read_json(self.cfg.user_path)["overlay"]["enabled"])

    def test_invalid_batch_or_failed_replace_does_not_change_active_config(self):
        self.cfg.save()
        before = self.cfg.user_path.read_bytes()
        with self.assertRaises(ValueError):
            self.cfg.update({"gestures.pinch_engage": 0.25, "cursor.dead_zone": 10}, persist=True)
        with patch("src.config_manager.os.replace", side_effect=PermissionError("file in use")):
            with self.assertRaises(PermissionError):
                self.cfg.update({"cursor.dead_zone": 10}, persist=True)
        self.assertEqual(self.cfg.user_path.read_bytes(), before)
        self.assertEqual(self.cfg.get("cursor.dead_zone"), 2)
        self.assertFalse(list(self.directory.glob("*.tmp")))

    def test_profiles_preserve_case_collisions_and_require_json_objects(self):
        profiles = ProfileManager(self.directory)
        source = self.directory / "DESK.json"
        source.write_text("{}", encoding="utf-8")
        profiles.save_profile("Desk", {"cursor": {"smooth": 0.6}})
        self.assertEqual(profiles.import_profile(str(source)), "DESK_2")
        self.assertEqual(profiles.list_profiles(), ["Desk", "DESK_2"])
        source.write_text("[]", encoding="utf-8")
        with self.assertRaises(ValueError):
            profiles.import_profile(str(source))
        with self.assertRaises(ValueError):
            profiles.save_profile("LPT1.bad", {})

    def test_calibration_requires_usable_range_and_sets_gains(self):
        with self.assertRaises(ValueError):
            reach_from_points(Point(-20, 100), Point(10, 122))
        expected = reach_from_points(Point(-90, 110), Point(90, 260))
        self.cfg.update(expected, persist=True)
        self.assertEqual(self.cfg.get("interaction_box.y_max"), 260)
        self.assertEqual(self.cfg.get("cursor.sensitivity_y"), 1)

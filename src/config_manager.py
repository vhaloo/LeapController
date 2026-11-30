"""Version-compatible settings with validated, atomic writes."""

from __future__ import annotations

import copy
import json
import logging
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger("LeapController.config")

_CHOICES = {
    "general.tracking_mode": ("desktop", "hmd", "screentop"),
    "cursor.display": ("primary", "all"),
    "cursor.preferred_hand": ("right", "left"),
    "gestures.click_mode": ("pinch", "wall"),
    "gestures.right_click_finger": ("middle", "left_hand", "off"),
    "overlay.position": ("top_left", "top_right", "bottom_left", "bottom_right"),
}
_RANGES = {
    "cursor.sensitivity_x": (0.25, 5), "cursor.sensitivity_y": (0.25, 5),
    "cursor.smoothing": (0, 0.98), "cursor.dead_zone": (0, 60), "cursor.acceleration": (0.1, 4),
    "gestures.pinch_engage": (0.05, 1), "gestures.pinch_release": (0, 0.95),
    "gestures.pinch_smoothing": (0, 0.95), "gestures.grab_threshold": (0.05, 1),
    "gestures.open_threshold": (0, 0.95), "gestures.drag_delay": (0.05, 2),
    "gestures.double_click_window": (0, 2), "gestures.scroll_sensitivity": (0.005, 3),
    "gestures.pan_sensitivity": (0.05, 50), "gestures.zoom_sensitivity": (0.005, 3),
    "gestures.exit_hold_time": (0.75, 30), "gestures.exit_stillness_threshold": (2, 60),
    "gestures.wall_z_threshold": (-500, 500), "gestures.wall_z_hysteresis": (1, 150),
    "overlay.opacity": (0.1, 1), "overlay.size": (100, 480),
}


def read_json(path: Path) -> dict:
    def invalid_number(token: str):
        raise ValueError(f"{token} is not a valid JSON number")

    with path.open(encoding="utf-8-sig") as stream:
        data = json.load(stream, parse_constant=invalid_number)
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    return data


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, suffix=".tmp", delete=False,
    ) as stream:
        temp_path = Path(stream.name)
        try:
            stream.write(payload)
            stream.close()
            os.replace(temp_path, path)
        finally:
            stream.close()
            temp_path.unlink(missing_ok=True)


def _merge(base: dict, updates: dict) -> dict:
    merged = copy.deepcopy(base)
    for key, value in updates.items():
        if isinstance(merged.get(key), dict) and isinstance(value, dict):
            merged[key] = _merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def _migrate(data: dict) -> dict:
    data = copy.deepcopy(data)
    for section, aliases in {
        "gestures": {"pinch_activate": "pinch_engage", "exit_hold_seconds": "exit_hold_time"},
        "overlay": {"color": "hand_color"},
        "general": {"auto_start": "start_with_windows"},
        "cursor": {"sensitivity": ("sensitivity_x", "sensitivity_y")},
    }.items():
        values = data.get(section)
        if isinstance(values, dict):
            for old, new in aliases.items():
                if old in values:
                    for key in (new,) if isinstance(new, str) else new:
                        values.setdefault(key, values[old])
    general, overlay = data.get("general"), data.get("overlay", {})
    if isinstance(general, dict) and isinstance(overlay, dict) and "show_overlay" in general:
        overlay.setdefault("enabled", general["show_overlay"])
        data["overlay"] = overlay
    return data


def _validate(defaults: dict, data: dict, issues: list[str], prefix: str = "") -> dict:
    result = copy.deepcopy(data)
    for key, default in defaults.items():
        path = f"{prefix}{key}"
        if key not in result:
            result[key] = default
            continue
        value = result[key]
        if isinstance(default, dict):
            if isinstance(value, dict):
                result[key] = _validate(default, value, issues, f"{path}.")
                continue
            valid = False
        elif type(default) is bool:
            valid = type(value) is bool
        elif isinstance(default, (int, float)):
            limits = _RANGES.get(path, (-2000, 2000))
            valid = type(value) in (int, float) and limits[0] <= value <= limits[1]
        else:
            valid = isinstance(value, str)
            if valid and path in _CHOICES:
                valid = value in _CHOICES[path]
            elif valid and path.startswith("overlay.") and path.endswith("_color"):
                valid = re.fullmatch(r"#[0-9a-fA-F]{6}", value) is not None
        if not valid:
            issues.append(path)
            result[key] = default
    return result


class ConfigManager:
    """Read settings snapshots and commit a complete valid update at once."""

    def __init__(self, config_dir: str | Path):
        self.config_dir = Path(config_dir).resolve()
        self.user_path = self.config_dir / "user.json"
        self._defaults = read_json(Path(__file__).with_name("default.json"))
        self._config = copy.deepcopy(self._defaults)
        self._listeners: list[Callable[[], None]] = []
        self.warning = ""
        self._backup_before_save = False

    def normalise(self, data: dict) -> tuple[dict, list[str]]:
        issues: list[str] = []
        result = _validate(self._defaults, _migrate(data), issues)
        gestures = result["gestures"]
        for low, high in (("pinch_release", "pinch_engage"), ("open_threshold", "grab_threshold")):
            if gestures[low] >= gestures[high]:
                issues.append(f"gestures.{low} must be lower than {high}")
                for key in (low, high):
                    gestures[key] = self._defaults["gestures"][key]
        box = result["interaction_box"]
        for axis in ("x", "y", "z"):
            low, high = f"{axis}_min", f"{axis}_max"
            if box[high] - box[low] < 20:
                issues.append(f"interaction_box requires at least 20 mm on the {axis.upper()} axis")
                box[low], box[high] = self._defaults["interaction_box"][low], self._defaults["interaction_box"][high]
        return result, issues

    def load(self) -> dict:
        if self.user_path.exists():
            try:
                self._config, issues = self.normalise(read_json(self.user_path))
                if issues:
                    self.warning = f"Used defaults for invalid settings ({', '.join(issues)})."
                    self._backup_before_save = True
            except (OSError, ValueError) as exc:
                self.warning = f"Could not read user.json. Using defaults. {exc}"
                self._backup_before_save = True
        if self.warning:
            logger.warning("%s", self.warning)
        return self.config

    def get(self, key_path: str, default: Any = None) -> Any:
        node: Any = self._config
        for key in key_path.split("."):
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return copy.deepcopy(node) if isinstance(node, (dict, list)) else node

    @property
    def config(self) -> dict:
        return copy.deepcopy(self._config)

    def update(self, values: dict[str, Any], *, persist: bool = False) -> None:
        changes: dict = {}
        for path, value in values.items():
            *parents, key = path.split(".")
            node = changes
            for parent in parents:
                node = node.setdefault(parent, {})
            node[key] = value
        self.replace(_merge(self._config, changes), persist=persist)

    def set(self, path: str, value: Any) -> None:
        self.update({path: value})

    def replace(self, data: dict, *, persist: bool = True) -> None:
        settings, issues = self.normalise(data)
        if issues:
            raise ValueError("Check " + "; ".join(issues))
        if persist:
            self._persist(settings)
        self._config = settings
        self.notify_change()

    def reset_to_defaults(self) -> None:
        self.replace(self._defaults)

    def _persist(self, settings: dict) -> None:
        if self._backup_before_save and self.user_path.is_file():
            # Leave the original bytes available even if the JSON cannot be parsed.
            from shutil import copyfile

            with tempfile.NamedTemporaryFile(
                dir=self.config_dir, prefix="user-recovered-", suffix=".json.bak", delete=False,
            ) as backup:
                backup_path = Path(backup.name)
            copyfile(self.user_path, backup_path)
            self._backup_before_save = False
        write_json(self.user_path, settings)
        self.warning = ""

    def save(self) -> None:
        self._persist(self._config)

    def on_change(self, callback: Callable[[], None]) -> None:
        if callback not in self._listeners:
            self._listeners.append(callback)

    def notify_change(self) -> None:
        for callback in self._listeners:
            try:
                callback()
            except Exception:
                logger.exception("Settings change listener failed")

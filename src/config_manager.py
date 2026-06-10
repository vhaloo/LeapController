"""
Configuration management for LeapController.

Handles loading, saving, and accessing configuration values with JSON persistence.
Supports dot-notation key paths, change listeners, and layered defaults.

The config system works in two layers:
  1. config/default.json — ships with the app, never modified at runtime
  2. config/user.json   — user overrides, created on first save

On load(), default.json is read first, then user.json is deep-merged on top.
"""

import copy
import json
import logging
import os
from typing import Any, Callable

logger = logging.getLogger(__name__)


def _deep_merge(base: dict, overlay: dict) -> dict:
    """Recursively merge *overlay* into a copy of *base*.

    For every key in *overlay*:
      - If both values are dicts, recurse.
      - Otherwise the overlay value wins.

    Returns a new dict; neither input is mutated.
    """
    merged = copy.deepcopy(base)
    for key, value in overlay.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


class ConfigManager:
    """Manages application configuration with JSON file persistence.

    Parameters
    ----------
    config_dir : str
        Absolute path to the ``config/`` directory that contains
        ``default.json`` and (optionally) ``user.json``.
    """

    DEFAULT_FILENAME = "default.json"
    USER_FILENAME = "user.json"

    def __init__(self, config_dir: str) -> None:
        self._config_dir = os.path.abspath(config_dir)
        self._default_path = os.path.join(self._config_dir, self.DEFAULT_FILENAME)
        self._user_path = os.path.join(self._config_dir, self.USER_FILENAME)
        self._config: dict = {}
        self._defaults: dict = {}
        self._change_listeners: list[Callable] = []

        logger.debug("ConfigManager initialised — config dir: %s", self._config_dir)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def load(self) -> dict:
        """Load configuration from disk.

        Reads ``default.json`` first, then deep-merges ``user.json`` on top
        (if it exists).  The merged result is stored internally and returned.

        Returns
        -------
        dict
            The fully-merged configuration dictionary.

        Raises
        ------
        FileNotFoundError
            If ``default.json`` does not exist.
        json.JSONDecodeError
            If either JSON file is malformed.
        """
        # --- defaults (required) ---
        if not os.path.isfile(self._default_path):
            raise FileNotFoundError(
                f"Default config not found: {self._default_path}"
            )

        self._defaults = self._read_json(self._default_path)
        logger.info("Loaded default config from %s", self._default_path)

        # --- user overrides (optional) ---
        user_overrides: dict = {}
        if os.path.isfile(self._user_path):
            try:
                user_overrides = self._read_json(self._user_path)
                logger.info("Loaded user config from %s", self._user_path)
            except (json.JSONDecodeError, OSError) as exc:
                logger.warning(
                    "Failed to load user config (%s); using defaults only. Error: %s",
                    self._user_path,
                    exc,
                )

        self._config = _deep_merge(self._defaults, user_overrides)
        return copy.deepcopy(self._config)

    def save(self) -> None:
        """Persist the current configuration to ``user.json``.

        Creates the config directory if it doesn't exist.
        """
        os.makedirs(self._config_dir, exist_ok=True)
        self._write_json(self._user_path, self._config)
        logger.info("Saved user config to %s", self._user_path)

    def get(self, key_path: str, default: Any = None) -> Any:
        """Retrieve a value using dot-notation.

        Parameters
        ----------
        key_path : str
            Dot-separated path, e.g. ``"cursor.sensitivity"`` resolves to
            ``config["cursor"]["sensitivity"]``.
        default : Any
            Fallback value if the key path doesn't resolve.

        Returns
        -------
        Any
            The resolved value, or *default* if not found.
        """
        keys = key_path.split(".")
        node: Any = self._config
        for key in keys:
            if isinstance(node, dict) and key in node:
                node = node[key]
            else:
                return default
        return node

    def set(self, key_path: str, value: Any) -> None:
        """Set a value using dot-notation, creating intermediate dicts as needed.

        Parameters
        ----------
        key_path : str
            Dot-separated path, e.g. ``"cursor.sensitivity"``.
        value : Any
            The value to store.
        """
        keys = key_path.split(".")
        node = self._config
        for key in keys[:-1]:
            if key not in node or not isinstance(node[key], dict):
                node[key] = {}
            node = node[key]
        old_value = node.get(keys[-1])
        node[keys[-1]] = value

        if old_value != value:
            logger.debug("Config changed: %s = %r (was %r)", key_path, value, old_value)
            self.notify_change()

    def reset_to_defaults(self) -> None:
        """Replace the current config with a fresh copy of the defaults.

        Also removes ``user.json`` from disk if it exists, and fires change
        listeners.
        """
        self._config = copy.deepcopy(self._defaults)
        if os.path.isfile(self._user_path):
            try:
                os.remove(self._user_path)
                logger.info("Removed user config file: %s", self._user_path)
            except OSError as exc:
                logger.warning("Could not remove user config: %s", exc)
        self.notify_change()
        logger.info("Configuration reset to defaults")

    def on_change(self, callback: Callable) -> None:
        """Register a callable to be invoked whenever configuration changes.

        Parameters
        ----------
        callback : Callable
            A no-argument callable.  Exceptions raised inside the callback
            are logged but do not propagate.
        """
        if callback not in self._change_listeners:
            self._change_listeners.append(callback)
            logger.debug("Registered config change listener: %r", callback)

    def notify_change(self) -> None:
        """Fire all registered change listeners."""
        for cb in self._change_listeners:
            try:
                cb()
            except Exception:
                logger.exception("Error in config change listener %r", cb)

    @property
    def config(self) -> dict:
        """Return a deep copy of the full configuration dictionary."""
        return copy.deepcopy(self._config)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _read_json(path: str) -> dict:
        """Read and parse a JSON file, returning a dict."""
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            raise ValueError(f"Expected a JSON object in {path}, got {type(data).__name__}")
        return data

    @staticmethod
    def _write_json(path: str, data: dict) -> None:
        """Write *data* as pretty-printed JSON to *path*."""
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=4, sort_keys=False, ensure_ascii=False)

    def __repr__(self) -> str:
        return f"<ConfigManager config_dir={self._config_dir!r} keys={len(self._config)}>"

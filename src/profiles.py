"""
Profile management for LeapController.

Handles saving, loading, deleting, importing, and exporting named
configuration profiles as JSON files under ``config/profiles/``.
"""

from __future__ import annotations

import copy
import json
import logging
import os
import shutil
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class ProfileManager:
    """Manages named configuration profiles stored as JSON files.

    Parameters
    ----------
    config_dir : str
        Path to the ``config/`` directory.  Profiles are stored in a
        ``profiles/`` subdirectory created automatically.
    """

    PROFILES_SUBDIR = "profiles"

    def __init__(self, config_dir: str) -> None:
        self._config_dir = Path(config_dir)
        self._profiles_dir = self._config_dir / self.PROFILES_SUBDIR
        self._profiles_dir.mkdir(parents=True, exist_ok=True)
        logger.debug("ProfileManager initialised -- %s", self._profiles_dir)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def list_profiles(self) -> list[str]:
        """Return a sorted list of available profile names."""
        profiles: list[str] = []
        try:
            for f in self._profiles_dir.iterdir():
                if f.suffix == ".json" and f.is_file():
                    profiles.append(f.stem)
        except OSError as exc:
            logger.error("Could not list profiles: %s", exc)
        return sorted(profiles)

    def load_profile(self, name: str) -> dict:
        """Load a profile by name and return its config dict.

        Raises
        ------
        FileNotFoundError
            If the profile does not exist.
        ValueError
            If the JSON is invalid.
        """
        path = self._profile_path(name)
        if not path.exists():
            raise FileNotFoundError(f"Profile not found: {name}")

        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            logger.info("Loaded profile '%s'", name)
            return data
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in profile '{name}': {exc}") from exc

    def save_profile(self, name: str, config: dict) -> None:
        """Save a configuration dict as a named profile.

        Overwrites any existing profile with the same name.
        """
        name = self._sanitise_name(name)
        path = self._profile_path(name)
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(config, fh, indent=2, ensure_ascii=False)
            logger.info("Saved profile '%s'", name)
        except OSError as exc:
            logger.error("Could not save profile '%s': %s", name, exc)
            raise

    def delete_profile(self, name: str) -> None:
        """Delete a named profile.

        Raises
        ------
        FileNotFoundError
            If the profile does not exist.
        """
        path = self._profile_path(name)
        if not path.exists():
            raise FileNotFoundError(f"Profile not found: {name}")
        try:
            path.unlink()
            logger.info("Deleted profile '%s'", name)
        except OSError as exc:
            logger.error("Could not delete profile '%s': %s", name, exc)
            raise

    def export_profile(self, name: str, filepath: str) -> None:
        """Export a profile to an external file path.

        Parameters
        ----------
        name : str
            Profile name to export.
        filepath : str
            Destination file path (should end in ``.json``).
        """
        src = self._profile_path(name)
        if not src.exists():
            raise FileNotFoundError(f"Profile not found: {name}")
        try:
            shutil.copy2(src, filepath)
            logger.info("Exported profile '%s' -> %s", name, filepath)
        except OSError as exc:
            logger.error("Export failed: %s", exc)
            raise

    def import_profile(self, filepath: str) -> str:
        """Import a profile from an external JSON file.

        The profile name is derived from the filename.  If a profile
        with the same name already exists, a numeric suffix is appended.

        Parameters
        ----------
        filepath : str
            Path to the JSON file to import.

        Returns
        -------
        str
            The name under which the profile was saved.
        """
        src = Path(filepath)
        if not src.exists():
            raise FileNotFoundError(f"File not found: {filepath}")

        # Validate JSON
        try:
            with open(src, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON: {exc}") from exc

        # Derive a name
        base_name = self._sanitise_name(src.stem)
        name = base_name
        counter = 1
        while self._profile_path(name).exists():
            name = f"{base_name}_{counter}"
            counter += 1

        self.save_profile(name, data)
        logger.info("Imported profile as '%s' from %s", name, filepath)
        return name

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _profile_path(self, name: str) -> Path:
        """Return the filesystem path for a named profile."""
        return self._profiles_dir / f"{self._sanitise_name(name)}.json"

    @staticmethod
    def _sanitise_name(name: str) -> str:
        """Sanitise a profile name for use as a filename."""
        # Replace unsafe characters
        safe = "".join(c if (c.isalnum() or c in "._- ") else "_" for c in name)
        return safe.strip().strip(".")[:100] or "untitled"

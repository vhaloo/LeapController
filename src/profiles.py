"""Named settings snapshots, stored as ordinary JSON files."""

from __future__ import annotations

from pathlib import Path

from .config_manager import read_json, write_json

_RESERVED = {"CON", "PRN", "AUX", "NUL",
             *(f"{prefix}{number}" for prefix in ("COM", "LPT") for number in "123456789¹²³")}


class ProfileManager:
    def __init__(self, config_dir: str | Path):
        self.directory = Path(config_dir) / "profiles"

    def list_profiles(self) -> list[str]:
        return sorted((p.stem for p in self.directory.glob("*.json") if p.is_file()), key=str.casefold)

    @staticmethod
    def name_for(name: str) -> str:
        name = "".join(c if c.isalnum() or c in "._- " else "_" for c in name)
        name = name.strip(" .")[:90].rstrip(" .")
        if not name:
            raise ValueError("Enter a profile name.")
        if name.split(".", 1)[0].rstrip().upper() in _RESERVED:
            raise ValueError("Choose a different profile name. Windows reserves this name.")
        return name

    def _path(self, name: str) -> Path:
        path = self.directory / f"{self.name_for(name)}.json"
        if path.is_symlink():
            raise ValueError("Profile files must be stored directly in the profiles folder.")
        return path

    def load_profile(self, name: str) -> dict:
        return read_json(self._path(name))

    def save_profile(self, name: str, config: dict) -> str:
        path = self._path(name)
        write_json(path, config)
        return path.stem

    def delete_profile(self, name: str) -> None:
        self._path(name).unlink()

    def export_profile(self, name: str, filepath: str) -> None:
        write_json(Path(filepath), self.load_profile(name))

    def import_profile(self, filepath: str, data: dict | None = None) -> str:
        source = Path(filepath)
        data = read_json(source) if data is None else data
        stem = self.name_for(source.stem)
        used = {name.casefold() for name in self.list_profiles()}
        name = stem
        index = 2
        while name.casefold() in used:
            suffix = f"_{index}"
            name = stem[:90 - len(suffix)] + suffix
            index += 1
        return self.save_profile(name, data)

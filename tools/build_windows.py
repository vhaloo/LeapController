"""Build the Windows x64 ZIP using the active Python environment."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from importlib import metadata
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import __version__
from src.tray import icon_image


def version_resource(path: Path) -> None:
    version = tuple(map(int, __version__.split("."))) + (0,)
    path.write_text(
        f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={version}, prodvers={version}, mask=0x3F,
                    flags=0, OS=0x40004, fileType=0x1, subtype=0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('CompanyName', 'Vhaloo'),
    StringStruct('FileDescription', 'LeapController'),
    StringStruct('FileVersion', '{__version__}'),
    StringStruct('OriginalFilename', 'LeapController.exe'),
    StringStruct('ProductName', 'LeapController'),
    StringStruct('ProductVersion', '{__version__}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])]
)
""",
        encoding="utf-8",
    )


def dependency_notices(bundle: Path) -> None:
    notices = bundle / "licenses"
    notices.mkdir()
    base = Path(sys.base_prefix)
    shutil.copyfile(base / "LICENSE.txt", notices / "Python.txt")
    for path in (base / "tcl").glob("*/license.terms"):
        shutil.copyfile(path, notices / f"{path.parent.name}.txt")
    projects = ("Pillow", "pystray", "pynput", "screeninfo", "six")
    versions = []
    for name in projects:
        dist = metadata.distribution(name)
        versions.append(f"{name} {dist.version}")
        for entry in dist.files or ():
            if entry.name.lower().startswith(("license", "copying", "notice")):
                shutil.copyfile(dist.locate_file(entry), notices / f"{name}-{entry.name}")
    sources = notices / "source"
    sources.mkdir()
    # Include the exact LGPL sources used by this bundle and keep modules replaceable.
    for project in ("pynput", "pystray"):
        version = metadata.version(project)
        release = f"https://pypi.org/pypi/{project}/{version}/json"
        with urlopen(release, timeout=20) as response:
            package = next((file for file in json.load(response)["urls"] if file["packagetype"] == "sdist"), None)
        if package:
            url = package["url"]
            if not url.startswith("https://files.pythonhosted.org/"):
                raise RuntimeError(f"Unexpected source host for {project}")
            filename = Path(package["filename"]).name
        else:
            # Some releases publish wheels to PyPI and source as a GitHub tag.
            url = f"https://codeload.github.com/moses-palmer/{project}/tar.gz/refs/tags/v{version}"
            filename = f"{project}-{version}-source.tar.gz"
        with urlopen(url, timeout=20) as response:
            source = response.read()
        if package and hashlib.sha256(source).hexdigest() != package["digests"]["sha256"]:
            raise RuntimeError(f"Invalid source archive checksum for {project}")
        (sources / filename).write_bytes(source)
    path = notices / "README.txt"
    path.write_text(
        "LeapController Windows bundle\n\n"
        + "\n".join(versions)
        + "\n\nPython and Tcl/Tk license notices are included in this directory.\n"
        + "pynput and pystray are distributed under the GNU LGPL v3.\n"
        + "Their corresponding sources are in licenses/source and their license texts are above that folder.\n"
        + "The replaceable Python modules are in _internal. The project source and build script are at\n"
        + "https://github.com/vhaloo/LeapController\n",
        encoding="utf-8",
    )


def main() -> None:
    if sys.platform != "win32" or struct.calcsize("P") != 8:
        raise SystemExit("Build with x64 Python on Windows.")
    artifacts = ROOT / "dist"
    artifacts.mkdir(exist_ok=True)
    filename = f"LeapController-{__version__}-windows-x64.zip"
    archive_path = artifacts / filename

    with tempfile.TemporaryDirectory(prefix="leapcontroller-build-") as directory:
        temp = Path(directory)
        icon = temp / "leapcontroller.ico"
        info = temp / "version.txt"
        icon_image(True, 256).save(icon, format="ICO")
        version_resource(info)
        subprocess.run([
            sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed",
            "--onedir", "--debug", "noarchive", "--name", "LeapController",
            "--icon", str(icon), "--version-file", str(info),
            "--distpath", str(temp / "app"), "--workpath", str(temp / "work"), "--specpath", str(temp),
            "--add-data", f"{ROOT / 'src/default.json'}:src",
            "--hidden-import", "pynput.keyboard._win32", "--hidden-import", "pynput.mouse._win32",
            str(ROOT / "run_silent.pyw"),
        ], check=True, cwd=ROOT, env={**os.environ, "PYINSTALLER_CONFIG_DIR": str(temp / "cache")})

        bundle = temp / "app" / "LeapController"
        for name in ("README.md", "PROJECT_HISTORY.md", "LICENSE"):
            shutil.copyfile(ROOT / name, bundle / name)
        if (ROOT / "docs" / "overview.png").is_file():
            (bundle / "docs").mkdir()
            shutil.copyfile(ROOT / "docs" / "overview.png", bundle / "docs" / "overview.png")
        dependency_notices(bundle)
        paths = sorted(path for path in bundle.rglob("*") if path.is_file())
        if any(path.name.casefold() == "leapc.dll" or path.name == "user.json" for path in paths):
            raise RuntimeError("The package must use the locally installed SDK and user settings.")
        with tempfile.NamedTemporaryFile(dir=artifacts, suffix=".zip.tmp", delete=False) as stream:
            pending = Path(stream.name)
        try:
            with ZipFile(pending, "w", ZIP_DEFLATED, compresslevel=7) as archive:
                for path in paths:
                    archive.write(path, path.relative_to(bundle.parent).as_posix())
            pending.replace(archive_path)
        finally:
            pending.unlink(missing_ok=True)

    checksum = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    checksum_path = artifacts / (filename + ".sha256")
    checksum_path.write_text(f"{checksum}  {filename}\n", encoding="ascii")
    print(f"{archive_path}\n{checksum_path}")


if __name__ == "__main__":
    main()

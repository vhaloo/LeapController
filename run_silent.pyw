"""Launch from the local virtual environment when started from Explorer."""

import subprocess
import sys
from pathlib import Path


def launch() -> int:
    if sys.platform == "win32" and not getattr(sys, "frozen", False):
        script = Path(__file__).resolve()
        environment = script.parent / ".venv"
        pythonw = environment / "Scripts" / "pythonw.exe"
        if pythonw.is_file() and Path(sys.prefix).resolve() != environment.resolve():
            subprocess.Popen([str(pythonw), str(script), *sys.argv[1:]], creationflags=subprocess.CREATE_NO_WINDOW)
            return 0

    from src.main import main

    return main()


if __name__ == "__main__":
    raise SystemExit(launch())

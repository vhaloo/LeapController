"""Silent launcher for LeapController (no console window)."""
import os
import sys

os.environ.setdefault(
    "LEAPSDK_INSTALL_LOCATION",
    r"C:\Program Files (x86)\Steam\steamapps\common\Ultraleap Gemini\LeapSDK",
)

# Ensure the project root is on the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.main import main

if __name__ == "__main__":
    main()

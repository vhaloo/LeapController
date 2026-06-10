"""Quick smoke test for LeapController imports."""
import sys
import os

os.environ.setdefault(
    "LEAPSDK_INSTALL_LOCATION",
    r"C:\Program Files (x86)\Steam\steamapps\common\Ultraleap Gemini\LeapSDK",
)
sys.path.insert(0, r"C:\Users\Vhaloo\Documents\LeapController")

print("Testing imports...")

from src.config_manager import ConfigManager
print("  [OK] config_manager")

from src.gestures import GestureEngine, GestureType, GestureEvent
print("  [OK] gestures")

from src.profiles import ProfileManager
print("  [OK] profiles")

from src.audio import AudioFeedback
print("  [OK] audio")

from src.utils import find_leap_sdk, get_screen_dimensions, get_app_version
print("  [OK] utils")

from src.controller import LeapMouseController
print("  [OK] controller")

# Quick functional test
sdk = find_leap_sdk()
print(f"\n  SDK path: {sdk}")
print(f"  Screen:   {get_screen_dimensions()}")
print(f"  Version:  {get_app_version()}")

# Test config
cfg = ConfigManager(r"C:\Users\Vhaloo\Documents\LeapController\config")
cfg.load()
print(f"  Sensitivity X: {cfg.get('cursor.sensitivity_x')}")
print(f"  Sensitivity Y: {cfg.get('cursor.sensitivity_y')}")
print(f"  Smoothing:   {cfg.get('cursor.smoothing')}")

# Test gesture engine
ge = GestureEngine(cfg)
print(f"  Mode: {ge.get_current_mode()}")

# Test profiles
pm = ProfileManager(r"C:\Users\Vhaloo\Documents\LeapController\config")
print(f"  Profiles: {pm.list_profiles()}")

# Test audio
af = AudioFeedback(enabled=False)
print(f"  Audio: enabled={af.is_enabled()}")

print("\nAll imports and basic tests passed!")

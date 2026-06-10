"""
LeapController Entry Point
===========================

This is the main entry point for the LeapController application.
Run with: python -m src.main

Command-line arguments:
    --minimized       Start minimized to system tray
    --no-tray         Run without system tray (console only)
    --no-overlay      Start with overlay disabled
    --no-sound        Disable audio feedback
    --config DIR      Custom config directory path
    --verbose         Enable verbose/debug logging
    --all-windows     Track in all windows (no window filter)
    --window NAME     Only track when specified window is focused
"""

import argparse
import logging
import os
import sys
from pathlib import Path


def get_project_root() -> Path:
    """Determine the project root directory."""
    # If running as python -m src.main, the CWD should be the project root
    # Otherwise, try to find it relative to this file
    this_file = Path(__file__).resolve()
    src_dir = this_file.parent
    project_root = src_dir.parent
    return project_root


def ensure_sdk_env():
    """Ensure LEAPSDK_INSTALL_LOCATION is set."""
    if "LEAPSDK_INSTALL_LOCATION" not in os.environ:
        # Try common locations
        from .utils import find_leap_sdk

        sdk_path = find_leap_sdk()
        if sdk_path:
            os.environ["LEAPSDK_INSTALL_LOCATION"] = sdk_path
            print(f"  SDK found: {sdk_path}")
        else:
            print(
                "  [WARNING] LEAPSDK_INSTALL_LOCATION not set and SDK not found."
            )
            print(
                "  Set it manually or install Ultraleap Gemini via Steam."
            )


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="LeapController",
        description="Gesture-based mouse controller for Ultraleap Leap Motion",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m src.main                    # Normal startup
  python -m src.main --minimized        # Start in system tray
  python -m src.main --no-overlay       # No hand visualization
  python -m src.main --verbose          # Debug logging
  python -m src.main --window "MeshLab" # Only active in MeshLab
        """,
    )

    parser.add_argument(
        "--minimized",
        action="store_true",
        help="Start minimized to system tray",
    )
    parser.add_argument(
        "--no-tray",
        action="store_true",
        help="Run without system tray (console mode)",
    )
    parser.add_argument(
        "--no-overlay",
        action="store_true",
        help="Start with overlay disabled",
    )
    parser.add_argument(
        "--no-sound",
        action="store_true",
        help="Disable audio feedback",
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Custom config directory path",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose/debug logging",
    )
    parser.add_argument(
        "--all-windows", "-a",
        action="store_true",
        help="Track in all windows (skip window filter)",
    )
    parser.add_argument(
        "--window", "-w",
        type=str,
        default=None,
        help="Only track when this window is focused",
    )

    return parser.parse_args()


def main():
    """Application entry point."""
    args = parse_args()

    # Determine project root
    project_root = get_project_root()

    # Set up basic console logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    logger = logging.getLogger("LeapController")
    logger.info("Starting LeapController from %s", project_root)

    # Ensure SDK is available
    ensure_sdk_env()

    # Apply CLI overrides before creating app
    from .app import LeapControllerApp

    app = LeapControllerApp(
        project_root=str(project_root),
        start_minimized=args.minimized,
    )

    # Initialize components
    try:
        app.setup()
    except Exception as e:
        logger.error("Failed to initialize: %s", e, exc_info=True)
        print(f"\n[FATAL] Could not initialize LeapController: {e}")
        sys.exit(1)

    # Apply CLI overrides
    if args.no_sound and app.audio:
        app.audio.set_enabled(False)

    if args.no_overlay and app.config_manager:
        app.config_manager.set("overlay.enabled", False)

    if args.window and app.controller:
        app.controller.set_target_window(args.window)

    # Run the application (blocks until exit)
    app.run()


if __name__ == "__main__":
    main()

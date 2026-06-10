"""
LeapController About dialog.

A lightweight, themed modal dialog displaying application metadata,
credits, and links.
"""

import tkinter as tk
from tkinter import ttk
import platform
import sys
import logging
import webbrowser
from typing import Optional

from src.gui.styles import COLORS, FONTS, apply_dark_theme

logger = logging.getLogger(__name__)

APP_NAME = "LeapController"
APP_VERSION = "0.0.1"
APP_DESCRIPTION = (
    "Hands-free mouse & gesture control powered by Leap Motion.\n"
    "Navigate your desktop with natural hand movements —\n"
    "no mouse required."
)
APP_AUTHOR = "Vhaloo"
APP_LICENSE = "MIT License"
APP_URL = "https://github.com/vhaloo/LeapController"


class AboutDialog:
    """Modal *About* dialog for the LeapController application.

    Shows app identity, version, credits, license, a GitHub link,
    and basic system information.
    """

    def __init__(self, parent: Optional[tk.Tk | tk.Toplevel] = None) -> None:
        """Initialise the dialog (does **not** display it).

        Args:
            parent: The parent window.  If *None* a hidden root is used.
        """
        self._parent = parent
        self._window: Optional[tk.Toplevel] = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def show(self) -> None:
        """Display the About dialog.  Re-focuses if already visible."""
        if self._window is not None and self._window.winfo_exists():
            self._window.lift()
            self._window.focus_force()
            return

        self._window = tk.Toplevel(self._parent)
        win = self._window
        win.title(f"About {APP_NAME}")
        win.configure(bg=COLORS["bg_dark"])
        win.resizable(False, False)

        apply_dark_theme(win)

        # --- sizing & centering ----------------------------------------
        width, height = 460, 520
        win.geometry(f"{width}x{height}")
        win.minsize(width, height)

        if self._parent:
            px = self._parent.winfo_rootx() + (self._parent.winfo_width() - width) // 2
            py = self._parent.winfo_rooty() + (self._parent.winfo_height() - height) // 2
            win.geometry(f"+{max(px, 0)}+{max(py, 0)}")

        # Make it modal
        win.transient(self._parent)
        win.grab_set()

        # --- content ---------------------------------------------------
        outer = ttk.Frame(win, style="Dark.TFrame", padding=30)
        outer.pack(fill=tk.BOTH, expand=True)

        # App icon placeholder — neon circle with initials
        icon_canvas = tk.Canvas(
            outer,
            width=72,
            height=72,
            bg=COLORS["bg_dark"],
            highlightthickness=0,
        )
        icon_canvas.pack(pady=(0, 12))
        icon_canvas.create_oval(4, 4, 68, 68, outline=COLORS["accent"], width=2)
        icon_canvas.create_text(
            36,
            36,
            text="LC",
            fill=COLORS["accent"],
            font=("Segoe UI", 22, "bold"),
        )

        # App name
        ttk.Label(
            outer,
            text=APP_NAME,
            style="Heading.TLabel",
        ).pack()

        # Version badge
        ver_frame = ttk.Frame(outer, style="Dark.TFrame")
        ver_frame.pack(pady=(4, 12))
        ver_lbl = tk.Label(
            ver_frame,
            text=f"  v{APP_VERSION}  ",
            bg=COLORS["accent_dim"],
            fg=COLORS["accent"],
            font=FONTS["small"],
            padx=8,
            pady=2,
        )
        ver_lbl.pack()

        # Description
        ttk.Label(
            outer,
            text=APP_DESCRIPTION,
            style="Secondary.TLabel",
            justify=tk.CENTER,
            wraplength=380,
        ).pack(pady=(0, 16))

        # Separator
        sep = ttk.Separator(outer, orient=tk.HORIZONTAL)
        sep.pack(fill=tk.X, pady=8)

        # Info rows
        info_frame = ttk.Frame(outer, style="Dark.TFrame")
        info_frame.pack(fill=tk.X, pady=(4, 4))

        self._info_row(info_frame, "Author", APP_AUTHOR)
        self._info_row(info_frame, "License", APP_LICENSE)
        self._info_row(info_frame, "Python", f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")
        self._info_row(info_frame, "Platform", platform.platform(terse=True))
        self._info_row(info_frame, "Architecture", platform.machine())

        # Separator
        sep2 = ttk.Separator(outer, orient=tk.HORIZONTAL)
        sep2.pack(fill=tk.X, pady=8)

        # GitHub link
        link = tk.Label(
            outer,
            text=APP_URL,
            fg=COLORS["info"],
            bg=COLORS["bg_dark"],
            font=(*FONTS["small"][:2], "underline"),
            cursor="hand2",
        )
        link.pack(pady=(4, 16))
        link.bind("<Button-1>", lambda _e: self._open_url(APP_URL))
        link.bind("<Enter>", lambda _e: link.configure(fg=COLORS["accent"]))
        link.bind("<Leave>", lambda _e: link.configure(fg=COLORS["info"]))

        # Close button
        close_btn = ttk.Button(
            outer,
            text="Close",
            command=self._close,
            style="TButton",
        )
        close_btn.pack(pady=(0, 4))

        win.protocol("WM_DELETE_WINDOW", self._close)
        win.bind("<Escape>", lambda _e: self._close())

        logger.debug("About dialog opened.")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _info_row(self, parent: ttk.Frame, label: str, value: str) -> None:
        """Add a single ``Label: Value`` row."""
        row = ttk.Frame(parent, style="Dark.TFrame")
        row.pack(fill=tk.X, pady=2)
        ttk.Label(row, text=label, style="Muted.TLabel", width=14, anchor=tk.E).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Label(row, text=value, style="TLabel").pack(side=tk.LEFT)

    @staticmethod
    def _open_url(url: str) -> None:
        """Open *url* in the system default browser."""
        try:
            webbrowser.open_new_tab(url)
        except Exception:
            logger.warning("Failed to open URL: %s", url, exc_info=True)

    def _close(self) -> None:
        """Destroy the dialog."""
        if self._window is not None and self._window.winfo_exists():
            self._window.grab_release()
            self._window.destroy()
            self._window = None
            logger.debug("About dialog closed.")

"""
LeapController dark-mode theme system for tkinter/ttk.

Provides a comprehensive dark theme with neon accents, styled widget
factory functions, and consistent visual language across the application.
"""

import tkinter as tk
from tkinter import ttk
from typing import Optional, Callable
import logging

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Color palette – dark mode with neon accents
# ---------------------------------------------------------------------------
COLORS = {
    "bg_dark": "#0d1117",
    "bg_medium": "#161b22",
    "bg_light": "#21262d",
    "bg_input": "#0d1117",
    "border": "#30363d",
    "border_focus": "#58a6ff",
    "text_primary": "#f0f6fc",
    "text_secondary": "#8b949e",
    "text_muted": "#484f58",
    "accent": "#00ff88",
    "accent_hover": "#00cc6a",
    "accent_dim": "#0d4f2f",
    "warning": "#f0883e",
    "error": "#f85149",
    "success": "#3fb950",
    "info": "#58a6ff",
}

# ---------------------------------------------------------------------------
# Font definitions
# ---------------------------------------------------------------------------
FONTS = {
    "heading": ("Segoe UI", 16, "bold"),
    "subheading": ("Segoe UI", 12, "bold"),
    "body": ("Segoe UI", 10),
    "small": ("Segoe UI", 9),
    "mono": ("Cascadia Code", 10),
}


def apply_dark_theme(root: tk.Tk | tk.Toplevel) -> ttk.Style:
    """Configure ttk styles for the entire application with a dark theme.

    Args:
        root: The root or toplevel window to theme.

    Returns:
        The configured ``ttk.Style`` instance.
    """
    style = ttk.Style(root)

    # Use 'clam' as base – it exposes the most styling hooks
    style.theme_use("clam")

    # ------------------------------------------------------------------
    # Global defaults
    # ------------------------------------------------------------------
    style.configure(
        ".",
        background=COLORS["bg_medium"],
        foreground=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        darkcolor=COLORS["bg_dark"],
        lightcolor=COLORS["bg_light"],
        troughcolor=COLORS["bg_dark"],
        focuscolor=COLORS["accent"],
        selectbackground=COLORS["accent_dim"],
        selectforeground=COLORS["text_primary"],
        font=FONTS["body"],
        borderwidth=0,
    )

    # ------------------------------------------------------------------
    # Frame / LabelFrame
    # ------------------------------------------------------------------
    style.configure(
        "TFrame",
        background=COLORS["bg_medium"],
    )
    style.configure(
        "Dark.TFrame",
        background=COLORS["bg_dark"],
    )
    style.configure(
        "Card.TFrame",
        background=COLORS["bg_light"],
        relief="flat",
    )
    style.configure(
        "TLabelframe",
        background=COLORS["bg_medium"],
        foreground=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        borderwidth=1,
        relief="groove",
    )
    style.configure(
        "TLabelframe.Label",
        background=COLORS["bg_medium"],
        foreground=COLORS["accent"],
        font=FONTS["subheading"],
    )

    # ------------------------------------------------------------------
    # Label
    # ------------------------------------------------------------------
    style.configure(
        "TLabel",
        background=COLORS["bg_medium"],
        foreground=COLORS["text_primary"],
        font=FONTS["body"],
    )
    style.configure(
        "Heading.TLabel",
        font=FONTS["heading"],
        foreground=COLORS["text_primary"],
    )
    style.configure(
        "Subheading.TLabel",
        font=FONTS["subheading"],
        foreground=COLORS["text_primary"],
    )
    style.configure(
        "Secondary.TLabel",
        foreground=COLORS["text_secondary"],
        font=FONTS["small"],
    )
    style.configure(
        "Muted.TLabel",
        foreground=COLORS["text_muted"],
        font=FONTS["small"],
    )
    style.configure(
        "Accent.TLabel",
        foreground=COLORS["accent"],
    )
    style.configure(
        "Value.TLabel",
        foreground=COLORS["accent"],
        font=FONTS["mono"],
        background=COLORS["bg_medium"],
    )
    style.configure(
        "Error.TLabel",
        foreground=COLORS["error"],
    )
    style.configure(
        "Warning.TLabel",
        foreground=COLORS["warning"],
    )
    style.configure(
        "CardLabel.TLabel",
        background=COLORS["bg_light"],
        foreground=COLORS["text_primary"],
    )
    style.configure(
        "CardSecondary.TLabel",
        background=COLORS["bg_light"],
        foreground=COLORS["text_secondary"],
        font=FONTS["small"],
    )

    # ------------------------------------------------------------------
    # Button
    # ------------------------------------------------------------------
    style.configure(
        "TButton",
        background=COLORS["bg_light"],
        foreground=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        borderwidth=1,
        padding=(16, 8),
        font=FONTS["body"],
        relief="flat",
    )
    style.map(
        "TButton",
        background=[
            ("active", COLORS["border"]),
            ("pressed", COLORS["bg_dark"]),
            ("disabled", COLORS["bg_dark"]),
        ],
        foreground=[("disabled", COLORS["text_muted"])],
    )

    # Accent (green) button
    style.configure(
        "Accent.TButton",
        background=COLORS["accent_dim"],
        foreground=COLORS["accent"],
        bordercolor=COLORS["accent"],
        borderwidth=1,
        padding=(16, 8),
        font=("Segoe UI", 10, "bold"),
    )
    style.map(
        "Accent.TButton",
        background=[
            ("active", COLORS["accent_dim"]),
            ("pressed", COLORS["bg_dark"]),
            ("disabled", COLORS["bg_dark"]),
        ],
        foreground=[
            ("active", COLORS["accent"]),
            ("disabled", COLORS["text_muted"]),
        ],
        bordercolor=[("disabled", COLORS["border"])],
    )

    # Danger (red) button
    style.configure(
        "Danger.TButton",
        background=COLORS["bg_light"],
        foreground=COLORS["error"],
        bordercolor=COLORS["error"],
        borderwidth=1,
        padding=(16, 8),
    )
    style.map(
        "Danger.TButton",
        background=[("active", "#2d1214"), ("pressed", COLORS["bg_dark"])],
        foreground=[("active", COLORS["error"])],
    )

    # Small button variant
    style.configure(
        "Small.TButton",
        padding=(10, 4),
        font=FONTS["small"],
    )

    # ------------------------------------------------------------------
    # Checkbutton
    # ------------------------------------------------------------------
    style.configure(
        "TCheckbutton",
        background=COLORS["bg_medium"],
        foreground=COLORS["text_primary"],
        indicatorcolor=COLORS["bg_dark"],
        indicatorbackground=COLORS["bg_dark"],
        indicatormargin=6,
        font=FONTS["body"],
    )
    style.map(
        "TCheckbutton",
        background=[("active", COLORS["bg_medium"])],
        indicatorcolor=[("selected", COLORS["accent"])],
    )
    style.configure(
        "Card.TCheckbutton",
        background=COLORS["bg_light"],
    )
    style.map(
        "Card.TCheckbutton",
        background=[("active", COLORS["bg_light"])],
    )

    # ------------------------------------------------------------------
    # Radiobutton
    # ------------------------------------------------------------------
    style.configure(
        "TRadiobutton",
        background=COLORS["bg_medium"],
        foreground=COLORS["text_primary"],
        indicatorcolor=COLORS["bg_dark"],
        font=FONTS["body"],
    )
    style.map(
        "TRadiobutton",
        background=[("active", COLORS["bg_medium"])],
        indicatorcolor=[("selected", COLORS["accent"])],
    )

    # ------------------------------------------------------------------
    # Scale (slider)
    # ------------------------------------------------------------------
    style.configure(
        "TScale",
        background=COLORS["bg_medium"],
        troughcolor=COLORS["bg_dark"],
        bordercolor=COLORS["border"],
        lightcolor=COLORS["accent"],
        darkcolor=COLORS["accent"],
        sliderlength=20,
        sliderthickness=20,
    )
    style.configure(
        "Horizontal.TScale",
        background=COLORS["accent"],
    )
    style.map(
        "Horizontal.TScale",
        background=[("active", COLORS["accent_hover"])],
    )

    # ------------------------------------------------------------------
    # Entry
    # ------------------------------------------------------------------
    style.configure(
        "TEntry",
        fieldbackground=COLORS["bg_input"],
        foreground=COLORS["text_primary"],
        insertcolor=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        borderwidth=1,
        padding=(8, 6),
        font=FONTS["body"],
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", COLORS["border_focus"])],
        fieldbackground=[("disabled", COLORS["bg_dark"])],
    )

    # ------------------------------------------------------------------
    # Combobox
    # ------------------------------------------------------------------
    style.configure(
        "TCombobox",
        fieldbackground=COLORS["bg_input"],
        foreground=COLORS["text_primary"],
        background=COLORS["bg_light"],
        bordercolor=COLORS["border"],
        arrowcolor=COLORS["text_secondary"],
        padding=(8, 6),
        font=FONTS["body"],
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", COLORS["bg_input"])],
        foreground=[("readonly", COLORS["text_primary"])],
        bordercolor=[("focus", COLORS["border_focus"])],
        arrowcolor=[("active", COLORS["accent"])],
    )
    # Combobox dropdown — requires root option database
    try:
        root.option_add("*TCombobox*Listbox.background", COLORS["bg_dark"])
        root.option_add("*TCombobox*Listbox.foreground", COLORS["text_primary"])
        root.option_add("*TCombobox*Listbox.selectBackground", COLORS["accent_dim"])
        root.option_add("*TCombobox*Listbox.selectForeground", COLORS["accent"])
        root.option_add("*TCombobox*Listbox.font", FONTS["body"])
    except Exception:
        pass  # Non-critical

    # ------------------------------------------------------------------
    # Notebook (tabs)
    # ------------------------------------------------------------------
    style.configure(
        "TNotebook",
        background=COLORS["bg_dark"],
        bordercolor=COLORS["border"],
        borderwidth=0,
        tabmargins=(4, 4, 4, 0),
    )
    style.configure(
        "TNotebook.Tab",
        background=COLORS["bg_dark"],
        foreground=COLORS["text_secondary"],
        padding=(16, 8),
        font=FONTS["body"],
        borderwidth=0,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", COLORS["bg_medium"]), ("active", COLORS["bg_light"])],
        foreground=[("selected", COLORS["accent"]), ("active", COLORS["text_primary"])],
    )

    # ------------------------------------------------------------------
    # Treeview (profile list, etc.)
    # ------------------------------------------------------------------
    style.configure(
        "Treeview",
        background=COLORS["bg_dark"],
        foreground=COLORS["text_primary"],
        fieldbackground=COLORS["bg_dark"],
        bordercolor=COLORS["border"],
        borderwidth=1,
        rowheight=30,
        font=FONTS["body"],
    )
    style.configure(
        "Treeview.Heading",
        background=COLORS["bg_light"],
        foreground=COLORS["text_secondary"],
        bordercolor=COLORS["border"],
        font=("Segoe UI", 10, "bold"),
    )
    style.map(
        "Treeview",
        background=[("selected", COLORS["accent_dim"])],
        foreground=[("selected", COLORS["accent"])],
    )
    style.map(
        "Treeview.Heading",
        background=[("active", COLORS["bg_light"])],
    )

    # ------------------------------------------------------------------
    # Scrollbar
    # ------------------------------------------------------------------
    style.configure(
        "TScrollbar",
        background=COLORS["bg_light"],
        troughcolor=COLORS["bg_dark"],
        bordercolor=COLORS["bg_dark"],
        arrowcolor=COLORS["text_muted"],
        borderwidth=0,
    )
    style.map(
        "TScrollbar",
        background=[("active", COLORS["border"]), ("pressed", COLORS["text_muted"])],
    )

    # ------------------------------------------------------------------
    # Progressbar
    # ------------------------------------------------------------------
    style.configure(
        "TProgressbar",
        troughcolor=COLORS["bg_dark"],
        background=COLORS["accent"],
        bordercolor=COLORS["border"],
        borderwidth=0,
        thickness=6,
    )

    # ------------------------------------------------------------------
    # Separator
    # ------------------------------------------------------------------
    style.configure(
        "TSeparator",
        background=COLORS["border"],
    )

    # ------------------------------------------------------------------
    # Panedwindow
    # ------------------------------------------------------------------
    style.configure(
        "TPanedwindow",
        background=COLORS["bg_medium"],
    )

    logger.debug("Dark theme applied successfully.")
    return style


# ---------------------------------------------------------------------------
# Widget factory helpers
# ---------------------------------------------------------------------------


def create_styled_button(
    parent: tk.Widget,
    text: str,
    command: Optional[Callable] = None,
    style: str = "accent",
    **kwargs,
) -> ttk.Button:
    """Create a themed button.

    Args:
        parent: Parent widget.
        text: Button label text.
        command: Click callback.
        style: One of ``"accent"``, ``"danger"``, ``"default"``, ``"small"``.

    Returns:
        The constructed ``ttk.Button``.
    """
    style_map = {
        "accent": "Accent.TButton",
        "danger": "Danger.TButton",
        "default": "TButton",
        "small": "Small.TButton",
    }
    btn = ttk.Button(
        parent,
        text=text,
        command=command,
        style=style_map.get(style, "TButton"),
        **kwargs,
    )
    return btn


def create_styled_slider(
    parent: tk.Widget,
    from_: float,
    to: float,
    variable: tk.Variable,
    orient: str = tk.HORIZONTAL,
    length: int = 280,
    **kwargs,
) -> ttk.Scale:
    """Create a themed horizontal or vertical slider.

    Args:
        parent: Parent widget.
        from_: Minimum value.
        to: Maximum value.
        variable: A ``tk.DoubleVar`` or ``tk.IntVar`` to bind.
        orient: ``tk.HORIZONTAL`` or ``tk.VERTICAL``.
        length: Pixel length of the slider trough.

    Returns:
        The constructed ``ttk.Scale``.
    """
    slider = ttk.Scale(
        parent,
        from_=from_,
        to=to,
        variable=variable,
        orient=orient,
        length=length,
        **kwargs,
    )
    return slider


def create_section_frame(
    parent: tk.Widget,
    title: str,
    padding: tuple[int, ...] = (12, 8),
) -> ttk.LabelFrame:
    """Create a themed section frame with a neon-accent title.

    Args:
        parent: Parent widget.
        title: Section heading.
        padding: Internal padding ``(padx, pady)`` or ``(left, top, right, bottom)``.

    Returns:
        The constructed ``ttk.LabelFrame``.
    """
    frame = ttk.LabelFrame(parent, text=f"  {title}  ", padding=padding)
    return frame


def create_slider_row(
    parent: tk.Widget,
    label: str,
    variable: tk.Variable,
    from_: float,
    to: float,
    resolution: float = 0.1,
    fmt: str = "{:.1f}",
    description: str = "",
    slider_length: int = 280,
) -> ttk.Frame:
    """Build a complete slider row: label, slider, live value display.

    This is the main reusable building block for the settings sliders.

    Args:
        parent: Parent widget.
        label: Setting name.
        variable: Bound ``tk.DoubleVar`` / ``tk.IntVar``.
        from_: Minimum.
        to: Maximum.
        resolution: Step precision (used for display rounding only — ttk Scale
            doesn't natively support resolution, so we snap via trace).
        fmt: Format string for the value label.
        description: Optional helper text shown below.
        slider_length: Pixel length of the slider.

    Returns:
        The outer ``ttk.Frame`` containing the whole row.
    """
    row = ttk.Frame(parent)

    # --- Top line: label + value ----------------------------------------
    top = ttk.Frame(row)
    top.pack(fill=tk.X)

    ttk.Label(top, text=label, style="TLabel").pack(side=tk.LEFT)

    value_label = ttk.Label(top, text=fmt.format(variable.get()), style="Value.TLabel")
    value_label.pack(side=tk.RIGHT)

    # --- Slider ---------------------------------------------------------
    slider = create_styled_slider(
        row, from_=from_, to=to, variable=variable, length=slider_length
    )
    slider.pack(fill=tk.X, pady=(4, 0))

    # --- Description (optional) -----------------------------------------
    if description:
        ttk.Label(row, text=description, style="Secondary.TLabel").pack(
            anchor=tk.W, pady=(2, 0)
        )

    # --- Live value update ----------------------------------------------
    def _on_change(*_args):
        try:
            raw = variable.get()
            # Snap to resolution
            if resolution and resolution > 0:
                snapped = round(raw / resolution) * resolution
                if abs(snapped - raw) > 1e-9:
                    variable.set(snapped)
                    return  # The set will re-trigger the trace
                value_label.configure(text=fmt.format(snapped))
            else:
                value_label.configure(text=fmt.format(raw))
        except (tk.TclError, ValueError):
            pass

    variable.trace_add("write", _on_change)

    return row

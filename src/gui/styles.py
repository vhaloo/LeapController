"""Visual styles shared by the settings and calibration windows."""

import tkinter as tk
from tkinter import ttk

COLORS = {
    "bg": "#10191f",
    "surface": "#18262e",
    "raised": "#21343d",
    "border": "#34505b",
    "text": "#eaf5f4",
    "muted": "#a8bdc4",
    "accent": "#6ee8ce",
    "active": "#225047",
    "warning": "#ffd193",
}
FONTS = {
    "title": ("Segoe UI", 23, "bold"),
    "heading": ("Segoe UI", 14, "bold"),
    "body": ("Segoe UI", 10),
    "small": ("Segoe UI", 9),
    "mono": ("Consolas", 10),
}


def apply_theme(root: tk.Tk) -> None:
    s = ttk.Style(root)
    s.theme_use("clam")
    c = COLORS
    root.configure(background=c["bg"])
    s.configure(".", font=FONTS["body"], background=c["bg"], foreground=c["text"],
                bordercolor=c["border"], darkcolor=c["border"], lightcolor=c["border"],
                focuscolor=c["accent"], troughcolor=c["surface"])
    s.configure("TLabel", background=c["bg"])
    s.configure("Title.TLabel", font=FONTS["title"])
    s.configure("Heading.TLabel", font=FONTS["heading"])
    s.configure("Secondary.TLabel", foreground=c["muted"])
    s.configure("Small.TLabel", foreground=c["muted"], font=FONTS["small"])
    s.configure("Panel.TFrame", background=c["surface"])
    s.configure("Panel.TLabel", background=c["surface"], foreground=c["text"])
    s.configure("PanelTitle.TLabel", background=c["surface"], font=FONTS["heading"])
    s.configure("PanelDetail.TLabel", background=c["surface"], foreground=c["muted"])
    s.configure("PanelAccent.TLabel", background=c["surface"], foreground=c["accent"], font=FONTS["small"])
    s.configure("PanelWarning.TLabel", background=c["surface"], foreground=c["warning"], font=FONTS["small"])
    s.configure("Warning.TLabel", foreground=c["warning"])
    s.configure("Value.TLabel", foreground=c["accent"], font=FONTS["mono"])
    s.configure("TButton", padding=(13, 8), background=c["raised"], relief="flat", borderwidth=1)
    s.map("TButton", background=[("active", c["border"]), ("disabled", c["surface"])],
          foreground=[("disabled", c["muted"])])
    s.configure("Accent.TButton", background=c["accent"], foreground=c["bg"], font=("Segoe UI", 10, "bold"))
    s.map("Accent.TButton", background=[("active", "#a1f4df"), ("disabled", c["raised"])],
          foreground=[("disabled", c["muted"])])
    s.configure("TCheckbutton", indicatorcolor=c["surface"], padding=(1, 4))
    s.map("TCheckbutton", background=[("active", c["bg"])],
          indicatorcolor=[("selected", c["accent"])])
    s.configure("TCombobox", background=c["raised"], fieldbackground=c["surface"], arrowcolor=c["text"], padding=5)
    s.map("TCombobox", fieldbackground=[("readonly", c["surface"])],
          foreground=[("readonly", c["text"])], selectbackground=[("readonly", c["surface"])],
          selectforeground=[("readonly", c["text"])])
    s.configure("TNotebook", borderwidth=0, background=c["bg"], tabmargins=0)
    s.configure("TNotebook.Tab", padding=(12, 9), background=c["bg"], foreground=c["muted"], borderwidth=1)
    s.map("TNotebook.Tab", background=[("selected", c["surface"]), ("active", c["raised"])],
          foreground=[("selected", c["accent"]), ("active", c["text"])])
    s.configure("Horizontal.TScale", background=c["accent"], sliderlength=18, sliderthickness=17)
    s.configure("Horizontal.TProgressbar", background=c["accent"], troughcolor=c["bg"], borderwidth=0)
    s.configure("Vertical.TScrollbar", background=c["raised"], arrowcolor=c["muted"])
    s.configure("TSeparator", background=c["border"])
    root.option_add("*TCombobox*Listbox.background", c["surface"])
    root.option_add("*TCombobox*Listbox.foreground", c["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", c["active"])
    root.option_add("*TCombobox*Listbox.selectForeground", c["text"])

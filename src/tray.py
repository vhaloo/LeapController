"""System tray controls. Tk actions are dispatched by the application."""

from __future__ import annotations

import pystray
from PIL import Image, ImageDraw


def icon_image(active: bool, size: int = 64) -> Image.Image:
    image = Image.new("RGBA", (64, 64))
    draw = ImageDraw.Draw(image)
    color = "#6ee8ce" if active else "#8ca2ac"
    draw.rounded_rectangle((2, 2, 61, 61), radius=14, fill="#162731", outline="#385760", width=2)
    draw.rounded_rectangle((22, 28, 41, 49), radius=7, fill=color)
    draw.line((25, 31, 25, 19), fill=color, width=4)
    draw.line((30, 30, 30, 14), fill=color, width=4)
    draw.line((35, 30, 35, 16), fill=color, width=4)
    draw.line((40, 32, 40, 22), fill=color, width=4)
    draw.line((24, 42, 17, 33), fill=color, width=5)
    return image.resize((size, size), Image.Resampling.LANCZOS)


class TrayManager:
    def __init__(self, dispatch):
        self.enabled = False
        self.overlay = True
        self.ready = False
        self.icon = pystray.Icon(
            "LeapController", icon_image(False), "LeapController",
            menu=pystray.Menu(
                pystray.MenuItem("Open LeapController", lambda *_: dispatch("open"), default=True),
                pystray.MenuItem(lambda _: "Pause tracking" if self.enabled else "Resume tracking",
                                 lambda *_: dispatch("tracking")),
                pystray.MenuItem("Hand overlay", lambda *_: dispatch("overlay"), checked=lambda _: self.overlay),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Quit", lambda *_: dispatch("quit")),
            ),
        )

    def run(self):
        def ready(icon):
            icon.visible = True
            self.ready = True

        self.icon.run(setup=ready)

    def update(self, enabled: bool, overlay: bool, label: str) -> None:
        if enabled != self.enabled:
            self.enabled = enabled
            self.icon.icon = icon_image(enabled)
        self.overlay = overlay
        self.icon.title = f"LeapController · {label}"[:120]
        self.icon.update_menu()

    def notify(self, text: str) -> None:
        if self.ready and self.icon.HAS_NOTIFICATION:
            self.icon.notify(text, "LeapController")

    def stop(self):
        self.icon.stop()

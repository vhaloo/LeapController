"""Composite the skeletal overlay in the camera's native pixel space."""

from __future__ import annotations

import tkinter as tk

from PIL import Image, ImageDraw, ImageTk

from ..camera import CameraPreview
from ..overlay import LEFT, MUTED

_GAMMA = [round(255 * (value / 255) ** 0.78) for value in range(256)]


def camera_bitmap(preview: CameraPreview, appearance: dict) -> Image.Image:
    frame = preview.image
    surface = Image.frombytes("L", (frame.width, frame.height), frame.pixels).point(_GAMMA).convert("RGB")
    draw = ImageDraw.Draw(surface)
    thickness = max(2, round(frame.width / 250))
    radius = max(2, round(frame.width / 320))
    for hand in preview.hands:
        tint = LEFT if hand.side == "left" else appearance["hand_color"]
        segments = []
        joints = []
        for finger in hand.fingers:
            if not finger:
                continue
            if hand.palm and finger[0]:
                segments.append((hand.palm, finger[0]))
            segments.extend((a, b) for a, b in zip(finger, finger[1:]) if a and b)
            joints.extend(point for point in finger if point)
        for start, end in segments:
            draw.line((start, end), fill="#102329", width=thickness + 2)
        for start, end in segments:
            draw.line((start, end), fill=tint, width=thickness)
        for x, y in joints:
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=appearance["joint_color"])
        if hand.palm:
            x, y = hand.palm
            size = radius * 2
            draw.ellipse((x - size, y - size, x + size, y + size), fill=tint, outline="#102329", width=1)
    return surface


def paint_camera(
    canvas: tk.Canvas, preview: CameraPreview, appearance: dict, action: str,
    pointer: tuple[float, float] | None = None,
) -> None:
    width, height = canvas.winfo_width(), canvas.winfo_height()
    canvas.delete("all")
    if width < 30 or height < 50:
        return
    bitmap = camera_bitmap(preview, appearance)
    scale = min((width - 16) / bitmap.width, (height - 40) / bitmap.height)
    size = (max(1, round(scale * bitmap.width)), max(1, round(scale * bitmap.height)))
    canvas.camera_photo = ImageTk.PhotoImage(bitmap.resize(size, Image.Resampling.BILINEAR), master=canvas)
    center_y = 30 + (height - 40) / 2
    canvas.create_image(width / 2, center_y, image=canvas.camera_photo)
    text = f"Live IR · Left camera   /   {action}"
    canvas.create_text(10, 15, text=text, fill=MUTED, anchor="w", font=("Segoe UI", 9, "bold"))
    if pointer:
        x = (width - size[0]) / 2 + pointer[0] * size[0]
        y = center_y - size[1] / 2 + pointer[1] * size[1]
        canvas.create_oval(x - 5, y - 5, x + 5, y + 5, outline="#10191f", width=4)
        canvas.create_oval(x - 5, y - 5, x + 5, y + 5, outline="#ffffff", width=2)

"""Play short gesture cues on a single, bounded audio worker."""

from __future__ import annotations

import logging
import queue
import threading

try:
    import winsound
except ImportError:
    winsound = None

logger = logging.getLogger("LeapController.audio")


class AudioFeedback:
    def __init__(self, enabled: bool = True):
        self._enabled = enabled and winsound is not None
        self._notes: queue.Queue = queue.Queue(maxsize=2)
        self._stop = threading.Event()
        self._worker = None

    def is_enabled(self) -> bool:
        return self._enabled

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled and winsound is not None

    def play_click(self) -> None:
        self._play((1200, 35))

    def play_drag_start(self) -> None:
        self._play((600, 40), (900, 45))

    def play_drag_end(self) -> None:
        self._play((900, 40), (600, 45))

    def play_mode_change(self) -> None:
        self._play((800, 35), (1050, 40))

    def play_enable(self) -> None:
        self._play((500, 45), (800, 65))

    def play_disable(self) -> None:
        self._play((800, 45), (500, 65))

    def _play(self, *notes: tuple[int, int]) -> None:
        if not self._enabled or self._stop.is_set():
            return
        if self._worker is None:
            self._worker = threading.Thread(target=self._run, name="Gesture audio", daemon=True)
            self._worker.start()
        try:
            self._notes.put_nowait(notes)
        except queue.Full:
            pass

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                notes = self._notes.get(timeout=0.2)
            except queue.Empty:
                continue
            for frequency, duration in notes:
                if not self._enabled or self._stop.is_set():
                    break
                try:
                    winsound.Beep(frequency, duration)
                except RuntimeError:
                    logger.debug("Windows audio output unavailable", exc_info=True)
                    break

    def close(self) -> None:
        self._stop.set()

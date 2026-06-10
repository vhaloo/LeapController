"""
Audio feedback for LeapController.

Provides non-blocking audible cues for gesture events using
``winsound.Beep()`` on background threads (Windows only).
"""

from __future__ import annotations

import logging
import threading
from typing import Optional

try:
    import winsound

    _HAS_WINSOUND = True
except ImportError:
    _HAS_WINSOUND = False

logger = logging.getLogger(__name__)


class AudioFeedback:
    """Plays short beep tones as audio cues for gestures.

    All sounds are played asynchronously in daemon threads so they
    never block the tracking loop.

    Parameters
    ----------
    enabled : bool
        Whether audio feedback is active.  Can be toggled at runtime
        via :meth:`set_enabled`.
    """

    def __init__(self, enabled: bool = True) -> None:
        self._enabled = enabled
        if not _HAS_WINSOUND:
            logger.warning("winsound not available -- audio feedback disabled")
            self._enabled = False

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_enabled(self, enabled: bool) -> None:
        """Enable or disable audio feedback."""
        self._enabled = enabled and _HAS_WINSOUND

    def is_enabled(self) -> bool:
        """Return whether audio is currently enabled."""
        return self._enabled

    # -- Individual sounds -----------------------------------------------

    def play_click(self) -> None:
        """Short high-pitched click tone."""
        self._beep_async(1200, 40)

    def play_drag_start(self) -> None:
        """Rising two-note tone indicating drag started."""
        self._sequence_async([(600, 50), (900, 50)])

    def play_drag_end(self) -> None:
        """Falling two-note tone indicating drag ended."""
        self._sequence_async([(900, 50), (600, 50)])

    def play_mode_change(self) -> None:
        """Two quick beeps for mode transitions."""
        self._sequence_async([(800, 60), (1000, 60)])

    def play_enable(self) -> None:
        """Ascending three-note chime for tracking enabled."""
        self._sequence_async([(500, 60), (700, 60), (900, 80)])

    def play_disable(self) -> None:
        """Descending three-note chime for tracking disabled."""
        self._sequence_async([(900, 60), (700, 60), (500, 80)])

    def play_error(self) -> None:
        """Low buzz for error conditions."""
        self._beep_async(300, 200)

    def play_scroll(self) -> None:
        """Very soft tick for scroll events."""
        self._beep_async(1400, 20)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _beep_async(self, frequency: int, duration_ms: int) -> None:
        """Play a single beep on a background thread."""
        if not self._enabled:
            return
        t = threading.Thread(
            target=self._safe_beep,
            args=(frequency, duration_ms),
            daemon=True,
        )
        t.start()

    def _sequence_async(self, notes: list[tuple[int, int]]) -> None:
        """Play a sequence of (frequency, duration_ms) notes on a background thread."""
        if not self._enabled:
            return
        t = threading.Thread(
            target=self._safe_sequence,
            args=(notes,),
            daemon=True,
        )
        t.start()

    @staticmethod
    def _safe_beep(frequency: int, duration_ms: int) -> None:
        """Play a beep, silently catching any errors."""
        try:
            winsound.Beep(frequency, duration_ms)
        except Exception:
            pass

    @staticmethod
    def _safe_sequence(notes: list[tuple[int, int]]) -> None:
        """Play a sequence of beeps, silently catching any errors."""
        try:
            for freq, dur in notes:
                winsound.Beep(freq, dur)
        except Exception:
            pass

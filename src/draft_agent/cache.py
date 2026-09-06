import threading
import time
from collections.abc import Callable, Iterable

from .models import Player


class PlayerCache:
    """Thread-safe in-memory player snapshot refreshed outside the pick decision."""
    def __init__(self, loader: Callable[[], Iterable[Player]], refresh_seconds: int = 300):
        self._loader = loader
        self._refresh_seconds = refresh_seconds
        self._players: tuple[Player, ...] = ()
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._worker: threading.Thread | None = None

    def start(self) -> None:
        self.refresh()
        self._worker = threading.Thread(target=self._run, name="player-cache-refresh", daemon=True)
        self._worker.start()

    def stop(self) -> None:
        self._stop.set()
        if self._worker:
            self._worker.join(timeout=1)

    def refresh(self) -> None:
        players = tuple(self._loader())
        with self._lock:
            self._players = players

    def snapshot(self) -> tuple[Player, ...]:
        with self._lock:
            return self._players

    def _run(self) -> None:
        while not self._stop.wait(self._refresh_seconds):
            try:
                self.refresh()
            except Exception:
                # Keep the last known-good snapshot during a transient feed failure.
                continue

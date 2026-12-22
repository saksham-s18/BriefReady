"""Process-local, temporary session storage.

An id is an unguessable handle, not proof of who is calling. Sessions disappear on restart
and are not shared between workers, so run a single worker (see docs/SECURITY.md).
"""

import secrets
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field


class SessionNotFound(Exception):
    """Unknown, expired and evicted ids are deliberately indistinguishable."""


@dataclass
class Session[T]:
    id: str
    value: T
    expires_at: float
    lock: threading.Lock = field(default_factory=threading.Lock)


class SessionStore[T]:
    def __init__(
        self, ttl_seconds: float, max_sessions: int, clock: Callable[[], float] = time.time
    ) -> None:
        self._ttl, self._max, self._clock = ttl_seconds, max_sessions, clock
        self._sessions: OrderedDict[str, Session[T]] = OrderedDict()  # oldest first
        self._lock = threading.Lock()

    def add(self, value: T) -> str:
        session_id = secrets.token_urlsafe(32)
        with self._lock:
            self._purge()
            while len(self._sessions) >= self._max:
                self._sessions.popitem(last=False)
            self._sessions[session_id] = Session(session_id, value, self._clock() + self._ttl)
        return session_id

    def get(self, session_id: str) -> Session[T]:
        with self._lock:
            self._purge()
            try:
                return self._sessions[session_id]
            except KeyError:
                raise SessionNotFound from None

    def delete(self, session_id: str) -> None:
        with self._lock:
            self._purge()
            if self._sessions.pop(session_id, None) is None:
                raise SessionNotFound

    def _purge(self) -> None:
        """The lifetime is fixed, so the oldest session always expires first."""
        now = self._clock()
        while self._sessions and next(iter(self._sessions.values())).expires_at <= now:
            self._sessions.popitem(last=False)

    def __len__(self) -> int:
        return len(self._sessions)

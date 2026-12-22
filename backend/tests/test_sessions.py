import threading

import pytest

from app.services.sessions import SessionNotFound, SessionStore


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_sessions_expire_and_are_cleaned_up() -> None:
    clock = Clock()
    store = SessionStore(ttl_seconds=60, max_sessions=10, clock=clock)
    session_id = store.add("payload")
    clock.now += 59
    assert store.get(session_id).value == "payload"
    clock.now += 2
    with pytest.raises(SessionNotFound):
        store.get(session_id)
    assert len(store) == 0


def test_creating_a_session_purges_expired_ones() -> None:
    clock = Clock()
    store = SessionStore(ttl_seconds=60, max_sessions=10, clock=clock)
    store.add("old")
    clock.now += 61
    store.add("new")
    assert len(store) == 1


def test_the_oldest_session_makes_room_when_full() -> None:
    clock = Clock()
    store = SessionStore(ttl_seconds=60, max_sessions=2, clock=clock)
    ids = []
    for value in "abc":
        ids.append(store.add(value))
        clock.now += 1
    assert len(store) == 2
    with pytest.raises(SessionNotFound):
        store.get(ids[0])


def test_concurrent_creation_yields_distinct_sessions() -> None:
    store = SessionStore(ttl_seconds=60, max_sessions=1000)
    ids: list[str] = []
    threads = [
        threading.Thread(target=lambda: ids.extend(store.add(n) for n in range(25)))
        for _ in range(8)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(set(ids)) == 200 == len(store)

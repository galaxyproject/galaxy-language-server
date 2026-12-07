"""Runs slow work, like validating a document, without blocking the language server's event loop."""

import asyncio
import queue
import threading
from collections.abc import Callable
from typing import Any, TypeVar

T = TypeVar("T")

_STALE = object()


class LatestOnlyWorker:
    """Runs jobs one at a time on a background thread, keeping only the newest job for each key.

    Starting a job for a key supersedes any earlier job for the same key: an earlier job
    that has not started yet is skipped, and the result of one that is already running
    is discarded. A whole document validation can take seconds (Galaxy's linter), so
    running it here keeps other requests, like hover or completion, responsive meanwhile.

    The thread is a daemon so a running job doesn't keep the server alive after exit.
    """

    def __init__(self, name: str) -> None:
        self._name = name
        self._jobs: queue.SimpleQueue[tuple[str, int, Callable[[], Any], asyncio.AbstractEventLoop, asyncio.Future[Any]]] = (
            queue.SimpleQueue()
        )
        self._generations: dict[str, int] = {}
        self._thread: threading.Thread | None = None

    async def run(self, key: str, job: Callable[[], T]) -> T | None:
        """Runs the job in the background and returns its result.

        Returns None if a newer job for the same key was started, or the key was cancelled,
        before this one finished.
        """
        generation = self._supersede(key)
        loop = asyncio.get_running_loop()
        future: asyncio.Future[Any] = loop.create_future()
        self._ensure_started()
        self._jobs.put((key, generation, job, loop, future))
        result = await future
        if result is _STALE or not self._is_current(key, generation):
            return None
        return result

    def cancel(self, key: str) -> None:
        """Discards any pending or running job for the key."""
        self._supersede(key)

    def _supersede(self, key: str) -> int:
        generation = self._generations.get(key, 0) + 1
        self._generations[key] = generation
        return generation

    def _is_current(self, key: str, generation: int) -> bool:
        return self._generations.get(key) == generation

    def _ensure_started(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._work, name=self._name, daemon=True)
            self._thread.start()

    def _work(self) -> None:
        while True:
            key, generation, job, loop, future = self._jobs.get()
            if not self._is_current(key, generation):
                _call_soon(loop, _set_result, future, _STALE)
                continue
            try:
                result = job()
            except Exception as e:
                _call_soon(loop, _set_exception, future, e)
            else:
                _call_soon(loop, _set_result, future, result)


def _call_soon(loop: asyncio.AbstractEventLoop, callback: Callable[..., None], *args: Any) -> None:
    try:
        loop.call_soon_threadsafe(callback, *args)
    except RuntimeError:
        pass  # The event loop is closed: the server is shutting down.


def _set_result(future: asyncio.Future[Any], result: Any) -> None:
    if not future.done():
        future.set_result(result)


def _set_exception(future: asyncio.Future[Any], exception: BaseException) -> None:
    if not future.done():
        future.set_exception(exception)

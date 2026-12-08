import asyncio
import threading

import pytest

from galaxyls.services.background import LatestOnlyWorker


def blocking_job(release: threading.Event, result: str, calls: list[str]):
    def job() -> str:
        calls.append(result)
        release.wait(timeout=5)
        return result

    return job


def recording_job(result: str, calls: list[str]):
    def job() -> str:
        calls.append(result)
        return result

    return job


async def wait_until(condition) -> None:
    for _ in range(500):
        if condition():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("condition not met")


class TestLatestOnlyWorker:
    def test_returns_job_result(self) -> None:
        worker = LatestOnlyWorker("test")

        result = asyncio.run(worker.run("doc", lambda: 42))

        assert result == 42

    def test_newer_job_discards_result_of_running_one(self) -> None:
        async def scenario():
            worker = LatestOnlyWorker("test")
            release = threading.Event()
            calls: list[str] = []
            first = asyncio.ensure_future(worker.run("doc", blocking_job(release, "first", calls)))
            await wait_until(lambda: calls == ["first"])
            second = asyncio.ensure_future(worker.run("doc", recording_job("second", calls)))
            release.set()
            return await first, await second, calls

        first, second, calls = asyncio.run(scenario())

        assert first is None
        assert second == "second"
        assert calls == ["first", "second"]

    def test_superseded_job_that_has_not_started_is_skipped(self) -> None:
        async def scenario():
            worker = LatestOnlyWorker("test")
            release = threading.Event()
            calls: list[str] = []
            busy = asyncio.ensure_future(worker.run("other", blocking_job(release, "busy", calls)))
            await wait_until(lambda: calls == ["busy"])
            old = asyncio.ensure_future(worker.run("doc", recording_job("old", calls)))
            new = asyncio.ensure_future(worker.run("doc", recording_job("new", calls)))
            release.set()
            return await busy, await old, await new, calls

        busy, old, new, calls = asyncio.run(scenario())

        assert busy == "busy"
        assert old is None
        assert new == "new"
        assert calls == ["busy", "new"]

    def test_cancel_discards_result_of_running_job(self) -> None:
        async def scenario():
            worker = LatestOnlyWorker("test")
            release = threading.Event()
            calls: list[str] = []
            running = asyncio.ensure_future(worker.run("doc", blocking_job(release, "running", calls)))
            await wait_until(lambda: calls == ["running"])
            worker.cancel("doc")
            release.set()
            return await running

        assert asyncio.run(scenario()) is None

    def test_job_exception_is_raised_to_the_caller(self) -> None:
        def failing_job() -> None:
            raise ValueError("boom")

        worker = LatestOnlyWorker("test")

        with pytest.raises(ValueError, match="boom"):
            asyncio.run(worker.run("doc", failing_job))

    def test_job_runs_off_the_event_loop_thread(self) -> None:
        worker = LatestOnlyWorker("test")

        job_thread = asyncio.run(worker.run("doc", threading.current_thread))

        assert job_thread is not threading.current_thread()

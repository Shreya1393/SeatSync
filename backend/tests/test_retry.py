import pytest

from app.core.retry import retry_async


class Boom(Exception):
    pass


def _flaky(n_failures):
    calls = {"n": 0}

    async def fn():
        calls["n"] += 1
        if calls["n"] <= n_failures:
            raise Boom()
        return "ok"

    return fn, calls


async def test_succeeds_after_failures_with_exponential_delays():
    fn, calls = _flaky(2)
    sleeps = []

    async def fake_sleep(d):
        sleeps.append(d)

    assert await retry_async(fn, attempts=3, base_delay=0.1, jitter=0, retry_on=(Boom,), sleep=fake_sleep) == "ok"
    assert calls["n"] == 3 and sleeps == pytest.approx([0.1, 0.2])


async def test_raises_last_error_when_attempts_exhausted():
    fn, calls = _flaky(10)

    async def no_sleep(_):
        pass

    with pytest.raises(Boom):
        await retry_async(fn, attempts=3, jitter=0, retry_on=(Boom,), sleep=no_sleep)
    assert calls["n"] == 3


async def test_non_retryable_errors_are_not_retried():
    calls = {"n": 0}

    async def fn():
        calls["n"] += 1
        raise ValueError("bad input")

    with pytest.raises(ValueError):
        await retry_async(fn, attempts=5, retry_on=(Boom,))
    assert calls["n"] == 1


async def test_delay_is_capped_and_jitter_stays_in_bounds():
    fn, _ = _flaky(5)
    sleeps = []

    async def fake_sleep(d):
        sleeps.append(d)

    await retry_async(fn, attempts=6, base_delay=1, max_delay=2, jitter=0.2,
                      retry_on=(Boom,), sleep=fake_sleep, rng=lambda: 1.0)
    assert max(sleeps) <= 2 * 1.2 + 1e-9 and sleeps[0] == pytest.approx(1.2)
    assert all(s >= 0 for s in sleeps)

"""Memory / resource leak tests (run with `pytest -m leak`).

The exporter is a forever loop, so anything retained per poll - status
objects, exception tracebacks, log records, metric children - grows
without bound. Each test runs thousands of polls and checks the traced
Python heap and thread count stay flat.
"""
import gc
import io
import logging
import sys
import threading
import tracemalloc

import pytest

import run_server
from conftest import FakeDevice, FakeStatus

pytestmark = pytest.mark.leak


def heap_growth(fn, warmup=200, cycles=10_000):
    for _ in range(warmup):
        fn()
    gc.collect()
    tracemalloc.start()
    try:
        before = tracemalloc.get_traced_memory()[0]
        for _ in range(cycles):
            fn()
        gc.collect()
        after = tracemalloc.get_traced_memory()[0]
    finally:
        tracemalloc.stop()
    return after - before


@pytest.fixture(autouse=True)
def quiet_logs():
    logging.disable(logging.CRITICAL)  # error path logs on every failed poll
    yield
    logging.disable(logging.NOTSET)


def test_successful_polls_do_not_grow_heap(metrics):
    device = FakeDevice(FakeStatus())
    growth = heap_growth(lambda: run_server.poll_once(device, metrics))
    assert growth < 64 * 1024, f"heap grew {growth} bytes over 10k successful polls"


def test_failing_device_does_not_retain_errors(metrics):
    # Exceptions hold their traceback and frames; keeping a reference to the
    # last error anywhere would pin every frame of every failed poll.
    device = FakeDevice(error=OSError("No response from the device"))
    growth = heap_growth(lambda: run_server.poll_once(device, metrics))
    assert growth < 64 * 1024, f"heap grew {growth} bytes over 10k failed polls"


def test_metric_series_stay_fixed(registry, metrics):
    device = FakeDevice()
    for i in range(5_000):
        device.status_value = FakeStatus(temperature=i % 40, volume=i % 100)
        run_server.poll_once(device, metrics)
    samples = [s for m in registry.collect() for s in m.samples]
    # 6 gauges, one sample each - values change, the series set never grows
    assert len(samples) == 6


def test_run_loop_starts_no_threads(metrics):
    before = threading.active_count()
    n = 0

    def stop():
        nonlocal n
        n += 1
        return n > 2_000

    run_server.run_forever(FakeDevice(), metrics, sleep=lambda s: None, should_stop=stop)
    assert threading.active_count() == before


def test_logging_every_read_does_not_grow_heap(metrics, formatted_logs):
    # Worst case for the log path: a summary and a DEBUG line on every read,
    # each one formatted. Records must not be retained anywhere.
    state = run_server.PollState(heartbeat=0)
    device = FakeDevice(FakeStatus())
    growth = heap_growth(lambda: run_server.poll_once(device, metrics, state))
    assert growth < 64 * 1024, f"heap grew {growth} bytes over 10k logged polls"
    # the test would pass trivially if nothing was actually logged
    assert formatted_logs.records >= state.polls > 10_000


def test_logging_every_failure_does_not_retain_tracebacks(metrics, formatted_logs):
    # error_repeat=0 logs an ERROR for every failed read. The exception is
    # turned into a bounded string first, so no traceback reaches a record.
    state = run_server.PollState(error_repeat=0)
    device = FakeDevice(error=OSError('Unable to discover the device 192.168.1.30'))
    growth = heap_growth(lambda: run_server.poll_once(device, metrics, state))
    assert growth < 64 * 1024, f"heap grew {growth} bytes over 10k logged failures"
    assert formatted_logs.records == state.errors == state.polls > 10_000


def test_poll_state_stays_the_same_size(metrics, formatted_logs):
    # Nothing per-poll may be stashed on the state: no readings, no errors.
    state = run_server.PollState(heartbeat=0)
    device = FakeDevice(FakeStatus())
    run_server.poll_once(device, metrics, state)
    before = sys.getsizeof(state.__dict__)
    for i in range(2_000):
        device.status_value = FakeStatus(temperature=i % 40)
        run_server.poll_once(device, metrics, state)
    assert sys.getsizeof(state.__dict__) == before
    assert all(isinstance(v, (int, float)) for v in vars(state).values())


def test_configure_logging_does_not_stack_handlers(restore_logging):
    root = logging.getLogger()
    before = len(root.handlers)
    for _ in range(500):
        run_server.configure_logging('INFO', stream=io.StringIO())
    assert len(root.handlers) == before + 1

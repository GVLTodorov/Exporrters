import logging
from dataclasses import dataclass

import pytest
from prometheus_client import CollectorRegistry

import run_server


@dataclass
class FakeStatus:
    temperature: float = 22.5
    humidity: int = 45
    aqi: int = 12
    average_aqi: int = 10
    volume: int = 50
    filter_hours_used: int = 1234


class FakeDevice:
    """Stands in for miio.AirPurifier: returns `status` or raises `error`."""

    def __init__(self, status=None, error=None):
        self.status_value = status or FakeStatus()
        self.error = error
        self.calls = 0

    def status(self):
        self.calls += 1
        if self.error is not None:
            # A fresh exception per call, like a real network error. Re-raising
            # one shared instance would keep extending its __traceback__ and
            # make the *test* leak.
            raise type(self.error)(*self.error.args)
        return self.status_value


@pytest.fixture
def registry():
    return CollectorRegistry()


@pytest.fixture
def metrics(registry):
    return run_server.create_metrics(registry)


@pytest.fixture
def restore_logging():
    """Puts the root logger and the exporter's logger back as they were, so a
    test can call configure_logging() without breaking pytest's capturing."""
    root = logging.getLogger()
    handlers, root_level = root.handlers[:], root.level
    our_level = run_server.log.level
    yield
    for handler in root.handlers[:]:
        if handler not in handlers:
            root.removeHandler(handler)
    for handler in handlers:
        if handler not in root.handlers:
            root.addHandler(handler)
    root.setLevel(root_level)
    run_server.log.setLevel(our_level)


class FormatAndDrop(logging.Filter):
    """Formats every record the way the exporter's handler would, then drops
    it before any handler sees it.

    A logger-level filter, not a handler, on purpose: pytest's own capture
    handler keeps every record in a list, and that growth would be blamed on
    the exporter. Returning False stops the record there, so the leak test
    still exercises building and formatting a record on every poll without
    anything retaining one."""

    def __init__(self):
        super().__init__()
        self.formatter = logging.Formatter(run_server.LOG_FORMAT, datefmt=run_server.LOG_DATE_FORMAT)
        self.records = 0

    def filter(self, record):
        self.formatter.format(record)
        self.records += 1
        return False


@pytest.fixture
def formatted_logs():
    """Exporter logs at DEBUG, formatted and thrown away."""
    log = run_server.log
    sink = FormatAndDrop()
    level = log.level
    disabled = logging.root.manager.disable
    logging.disable(logging.NOTSET)  # test_leaks turns logging off wholesale
    log.addFilter(sink)
    log.setLevel(logging.DEBUG)
    yield sink
    log.removeFilter(sink)
    log.setLevel(level)
    logging.disable(disabled)


@pytest.fixture
def clock():
    """A monotonic clock the test moves by hand."""

    class Clock:
        now = 1_000.0

        def __call__(self):
            return self.now

        def advance(self, seconds):
            self.now += seconds
            return self.now

    return Clock()

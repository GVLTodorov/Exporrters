"""What ends up in the container log.

A healthy exporter used to log one line at startup and nothing ever again,
so `docker logs` was empty and there was no way to tell a working exporter
from a stuck one. These tests pin down what it says now, and that it never
says the device token.
"""
import io
import logging
import signal
import threading

import pytest

import run_server
from conftest import FakeDevice, FakeStatus

TOKEN = 'edf9194c2407a2def1bcd6151082799c'


@pytest.fixture
def state():
    return run_server.PollState(heartbeat=300, error_repeat=60)


def args_for(token=TOKEN):
    return run_server.build_parser().parse_args(
        ['--ip', '192.168.1.30', '--token', token, '--port', '8000']
    )


# --- startup line ---------------------------------------------------------

def test_startup_line_describes_the_config():
    line = run_server.describe_config(args_for(), 'INFO', heartbeat=300)
    assert 'device=192.168.1.30' in line
    assert 'port=8000' in line
    assert 'poll=15s retry=5s heartbeat=300s' in line
    assert 'log_level=INFO' in line


def test_startup_line_never_contains_the_token():
    line = run_server.describe_config(args_for(), 'INFO')
    assert TOKEN not in line
    for chunk in (TOKEN[:8], TOKEN[8:16], TOKEN[-8:]):
        assert chunk not in line
    # enough to see that the token changed, or that it is the wrong length
    assert 'sha256:' in line
    assert '(32 chars)' in line


def test_token_fingerprint_changes_with_the_token():
    assert run_server.token_fingerprint(TOKEN) != run_server.token_fingerprint(TOKEN.replace('e', 'f', 1))
    assert run_server.token_fingerprint('') == 'unset'
    assert run_server.token_fingerprint(None) == 'unset'


# --- successful reads ----------------------------------------------------

def test_first_read_logs_a_summary(metrics, state, clock, caplog):
    with caplog.at_level(logging.INFO, logger='xiaomi'):
        assert run_server.poll_once(FakeDevice(), metrics, state, now=clock) is True
    assert 'Device ok' in caplog.text
    assert 'temp=22.5C humidity=45% aqi=12 avg_aqi=10 volume=50 filter_h=1234' in caplog.text
    assert 'reads=1, failed=0' in caplog.text


def test_summaries_are_rate_limited_to_the_heartbeat(metrics, state, clock, caplog):
    device = FakeDevice()
    with caplog.at_level(logging.INFO, logger='xiaomi'):
        run_server.poll_once(device, metrics, state, now=clock)  # first summary
        caplog.clear()
        for _ in range(19):  # 19 x 15s = 285s, still inside the window
            clock.advance(15)
            run_server.poll_once(device, metrics, state, now=clock)
        assert caplog.text == ''

        clock.advance(15)  # 300s since the last summary
        run_server.poll_once(device, metrics, state, now=clock)
    assert caplog.text.count('Device ok') == 1
    assert 'reads=21, failed=0' in caplog.text


def test_negative_heartbeat_turns_summaries_off(metrics, clock, caplog):
    state = run_server.PollState(heartbeat=-1)
    with caplog.at_level(logging.INFO, logger='xiaomi'):
        for _ in range(5):
            clock.advance(15)
            run_server.poll_once(FakeDevice(), metrics, state, now=clock)
    assert caplog.text == ''


def test_debug_logs_every_read(metrics, state, clock, caplog):
    with caplog.at_level(logging.DEBUG, logger='xiaomi'):
        for _ in range(3):
            clock.advance(15)
            run_server.poll_once(FakeDevice(), metrics, state, now=clock)
    assert caplog.text.count('Read ok') == 3


# --- failures ------------------------------------------------------------

def test_first_failure_logs_an_error_then_repeats_are_rate_limited(metrics, state, clock, caplog):
    device = FakeDevice(error=OSError('Unable to discover the device 192.168.1.30'))
    with caplog.at_level(logging.DEBUG, logger='xiaomi'):
        run_server.poll_once(device, metrics, state, now=clock)
        for _ in range(11):  # 11 x 5s = 55s, inside the repeat window
            clock.advance(5)
            run_server.poll_once(device, metrics, state, now=clock)
        clock.advance(5)  # 60s after the first error
        run_server.poll_once(device, metrics, state, now=clock)

    errors = [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR]
    assert len(errors) == 2, errors
    assert "check token or network" in errors[0]
    assert 'Unable to discover the device' in errors[0]
    assert 'Still failing after 13 reads over 1m00s' in errors[1]
    # the reads in between are not silent, just quieter
    assert len([r for r in caplog.records if r.levelno == logging.DEBUG]) == 11


def test_a_long_error_message_is_truncated(metrics, state, clock, caplog):
    device = FakeDevice(error=OSError('x' * 5_000))
    with caplog.at_level(logging.ERROR, logger='xiaomi'):
        run_server.poll_once(device, metrics, state, now=clock)
    assert len(caplog.records[0].getMessage()) < run_server.MAX_ERROR_CHARS + 200


def test_recovery_is_logged_with_the_outage_length(metrics, state, clock, caplog):
    failing = FakeDevice(error=OSError('No response from the device'))
    for _ in range(4):
        run_server.poll_once(failing, metrics, state, now=clock)
        clock.advance(5)

    with caplog.at_level(logging.INFO, logger='xiaomi'):
        assert run_server.poll_once(FakeDevice(), metrics, state, now=clock) is True
    assert 'Device readable again after 4 failed read(s) over 20s' in caplog.text
    assert 'Device ok' in caplog.text  # the fresh readings, without waiting 5 minutes
    assert 'failed=4' in caplog.text


def test_a_second_outage_logs_again(metrics, state, clock, caplog):
    device = FakeDevice(error=OSError('down'))
    run_server.poll_once(device, metrics, state, now=clock)
    clock.advance(5)
    run_server.poll_once(FakeDevice(), metrics, state, now=clock)
    clock.advance(15)
    caplog.clear()
    with caplog.at_level(logging.ERROR, logger='xiaomi'):
        run_server.poll_once(device, metrics, state, now=clock)
    assert caplog.text.count('check token or network') == 1


def test_an_unusable_reading_is_logged_not_raised(metrics, state, clock, caplog):
    # python-miio returns None for a sensor the device does not report.
    device = FakeDevice(FakeStatus(temperature=None))
    with caplog.at_level(logging.ERROR, logger='xiaomi'):
        assert run_server.poll_once(device, metrics, state, now=clock) is False
    assert 'cannot be exported' in caplog.text
    assert state.errors == 1


# --- handler setup -------------------------------------------------------

def test_configure_logging_writes_the_exporters_lines(restore_logging):
    out = io.StringIO()
    assert run_server.configure_logging('INFO', stream=out) == 'INFO'
    run_server.log.info('hello')
    assert 'INFO' in out.getvalue()
    assert 'xiaomi: hello' in out.getvalue()


def test_configure_logging_replaces_its_own_handler(restore_logging):
    root = logging.getLogger()
    before = len(root.handlers)
    for _ in range(3):
        run_server.configure_logging('DEBUG', stream=io.StringIO())
    ours = [h for h in root.handlers if getattr(h, run_server._OUR_HANDLER, False)]
    assert len(ours) == 1
    assert len(root.handlers) == before + 1
    assert run_server.log.level == logging.DEBUG


def test_unknown_level_falls_back_to_info(restore_logging):
    out = io.StringIO()
    assert run_server.configure_logging('verbose', stream=out) == 'INFO'
    assert 'Unknown log level' in out.getvalue()
    assert run_server.log.level == logging.INFO


def test_libraries_stay_quieter_than_the_exporter(restore_logging):
    # LOG_LEVEL=DEBUG is for reading this exporter, not python-miio's packets.
    out = io.StringIO()
    run_server.configure_logging('DEBUG', stream=out)
    logging.getLogger('miio.protocol').debug('packet dump')
    run_server.log.debug('read ok')
    assert 'packet dump' not in out.getvalue()
    assert 'read ok' in out.getvalue()


def test_library_level_can_be_opened_up(restore_logging):
    out = io.StringIO()
    run_server.configure_logging('INFO', library_level='DEBUG', stream=out)
    logging.getLogger('miio.protocol').debug('packet dump')
    assert 'packet dump' in out.getvalue()


def test_level_from_env(monkeypatch, restore_logging):
    monkeypatch.setenv('LOG_LEVEL', 'warning')
    assert run_server.configure_logging(stream=io.StringIO()) == 'WARNING'


def test_log_level_flag(monkeypatch):
    monkeypatch.setenv('LOG_LEVEL', 'WARNING')
    assert args_for().log_level == 'WARNING'
    assert run_server.build_parser().parse_args(
        ['--ip', '1.2.3.4', '--token', 'ab', '--port', '1', '--log-level', 'DEBUG']
    ).log_level == 'DEBUG'


def test_heartbeat_seconds_from_env():
    assert run_server.heartbeat_seconds({'HEARTBEAT_SECONDS': '30'}) == 30
    assert run_server.heartbeat_seconds({'HEARTBEAT_SECONDS': '-1'}) == -1
    assert run_server.heartbeat_seconds({}) == run_server.HEARTBEAT_INTERVAL
    assert run_server.heartbeat_seconds({'HEARTBEAT_SECONDS': ''}) == run_server.HEARTBEAT_INTERVAL
    assert run_server.heartbeat_seconds({'HEARTBEAT_SECONDS': 'soon'}) == run_server.HEARTBEAT_INTERVAL


@pytest.mark.parametrize('seconds, expected', [
    (0, '0s'), (20, '20s'), (60, '1m00s'), (95, '1m35s'), (3600, '1h00m'), (7_500, '2h05m'),
])
def test_duration_reads_as_time(seconds, expected):
    assert run_server._duration(seconds) == expected


def test_sigterm_asks_the_loop_to_stop(caplog):
    previous = {sig: signal.getsignal(sig) for sig in (signal.SIGTERM, signal.SIGINT)}
    stop = threading.Event()
    try:
        run_server._install_signal_handlers(stop)
        handler = signal.getsignal(signal.SIGTERM)
        assert callable(handler)
        with caplog.at_level(logging.INFO, logger='xiaomi'):
            handler(signal.SIGTERM, None)
    finally:
        for sig, old in previous.items():
            signal.signal(sig, old)
    assert stop.is_set()
    assert 'SIGTERM, shutting down' in caplog.text

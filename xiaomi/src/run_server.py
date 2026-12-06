import argparse
import hashlib
import logging
import os
import signal
import sys
import threading
import time
from dataclasses import dataclass
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from prometheus_client import REGISTRY, CollectorRegistry, Gauge, make_wsgi_app

log = logging.getLogger('xiaomi')

POLL_INTERVAL = 15  # seconds between successful reads
RETRY_INTERVAL = 5  # seconds to wait after a failed read
HEARTBEAT_INTERVAL = 300  # seconds between "device ok" summaries at INFO
ERROR_REPEAT_INTERVAL = 60  # seconds between repeats of an ongoing failure at ERROR
MAX_ERROR_CHARS = 300  # an upstream error message is logged truncated, never whole

LOG_FORMAT = '%(asctime)s %(levelname)-7s %(name)s: %(message)s'
LOG_DATE_FORMAT = '%Y-%m-%dT%H:%M:%S%z'
_OUR_HANDLER = '_xiaomi_exporter_handler'


def level_of(name, fallback=logging.INFO):
    """Log level from a name like 'debug'; `fallback` if it isn't one."""
    value = logging.getLevelName(str(name).strip().upper())
    return value if isinstance(value, int) else fallback


def configure_logging(level=None, library_level=None, stream=None):
    """Sends our log lines to stdout and returns the level name in force.

    Our own logger is set to `level` (env `LOG_LEVEL`, default INFO) while the
    root logger stays at `library_level` (env `LIB_LOG_LEVEL`, default
    WARNING), so `LOG_LEVEL=DEBUG` shows this exporter's reads without
    python-miio's packet-level chatter. Replaces the handler it installed
    before instead of stacking a second one, and leaves other handlers alone.
    """
    wanted = level or os.environ.get('LOG_LEVEL') or 'INFO'
    lib_wanted = library_level or os.environ.get('LIB_LOG_LEVEL') or 'WARNING'

    handler = logging.StreamHandler(stream if stream is not None else sys.stdout)
    handler.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=LOG_DATE_FORMAT))
    setattr(handler, _OUR_HANDLER, True)

    root = logging.getLogger()
    for existing in root.handlers[:]:
        if getattr(existing, _OUR_HANDLER, False):
            root.removeHandler(existing)
            existing.close()
    root.addHandler(handler)
    root.setLevel(level_of(lib_wanted, logging.WARNING))
    log.setLevel(level_of(wanted, logging.INFO))

    in_force = logging.getLevelName(log.level)
    if level_of(wanted, None) is None:
        log.warning('Unknown log level %r, using %s', wanted, in_force)
    return in_force


def token_fingerprint(token):
    """Names the token in a log line without disclosing any of it, so a
    rotated or truncated token is still obvious from the logs."""
    if not token:
        return 'unset'
    digest = hashlib.sha256(token.encode('utf-8', 'replace')).hexdigest()[:8]
    return f'sha256:{digest} ({len(token)} chars)'


def describe_config(args, log_level, heartbeat=HEARTBEAT_INTERVAL):
    """The one-line startup summary. Never includes the token itself."""
    return (
        f'device={args.ip} token={token_fingerprint(args.token)} port={args.port} '
        f'poll={POLL_INTERVAL}s retry={RETRY_INTERVAL}s heartbeat={int(heartbeat)}s '
        f'log_level={log_level}'
    )


def env_arg(parser, flag, env, help):
    """CLI flag that falls back to an environment variable."""
    default = os.environ.get(env)
    parser.add_argument(flag, help=f'{help} (env: {env})', default=default, required=default is None)


def build_parser():
    parser = argparse.ArgumentParser()
    env_arg(parser, '--ip', 'IP', 'IP')
    env_arg(parser, '--token', 'TOKEN', 'token')
    env_arg(parser, '--port', 'PORT', 'prometheus port')
    parser.add_argument(
        '--log-level',
        default=os.environ.get('LOG_LEVEL', 'INFO'),
        help='DEBUG, INFO, WARNING or ERROR (env: LOG_LEVEL)',
    )
    return parser


@dataclass
class Metrics:
    volume: Gauge
    temperature: Gauge
    humidity: Gauge
    aqi: Gauge
    avarageaqi: Gauge
    filter_hours_used: Gauge


def create_metrics(registry: CollectorRegistry = REGISTRY) -> Metrics:
    return Metrics(
        volume=Gauge('volume', 'Volume', registry=registry),
        temperature=Gauge('temperature_celsius', 'Celsius', registry=registry),
        humidity=Gauge('humidity_percent', 'Percent', registry=registry),
        aqi=Gauge('aqi_index', 'Index', registry=registry),
        avarageaqi=Gauge('avarage_aqi_index', 'Index', registry=registry),
        filter_hours_used=Gauge('filter_hours_used', 'filter_hours_used', registry=registry),
    )


def update_metrics(metrics: Metrics, status) -> None:
    metrics.temperature.set(status.temperature)
    metrics.humidity.set(status.humidity)
    metrics.aqi.set(status.aqi)
    metrics.avarageaqi.set(status.average_aqi)
    metrics.volume.set(status.volume)
    metrics.filter_hours_used.set(status.filter_hours_used)


def make_app(registry: CollectorRegistry = REGISTRY):
    """WSGI app: /metrics for Prometheus, / redirects there, anything else 404."""
    metrics_app = make_wsgi_app(registry)

    def app(environ, start_response):
        path = environ.get('PATH_INFO') or '/'
        if path == '/metrics':
            return metrics_app(environ, start_response)
        if path == '/':
            start_response('302 Found', [('Location', '/metrics'), ('Content-Length', '0')])
            return [b'']
        body = b'Not Found\n'
        start_response('404 Not Found', [('Content-Type', 'text/plain'), ('Content-Length', str(len(body)))])
        return [body]

    return app


class _ThreadingWSGIServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True  # request threads never keep the process alive


class _LoggingHandler(WSGIRequestHandler):
    """Access lines at DEBUG only: at INFO a scrape every 15 seconds would
    drown out everything else. Failed requests are logged at WARNING."""

    def log_message(self, format, *args):
        if log.isEnabledFor(logging.DEBUG):
            log.debug('%s %s', self.address_string(), format % args)

    def log_error(self, format, *args):
        log.warning('%s %s', self.address_string(), format % args)


def start_server(port: int, addr: str = '0.0.0.0', registry: CollectorRegistry = REGISTRY):
    """Starts the metrics HTTP server on a daemon thread; returns the server."""
    httpd = make_server(addr, port, make_app(registry), _ThreadingWSGIServer, handler_class=_LoggingHandler)
    threading.Thread(target=httpd.serve_forever, name='metrics-http', daemon=True).start()
    log.info('Serving metrics on http://%s:%d/metrics', addr, httpd.server_port)
    return httpd


@dataclass
class PollState:
    """What the log lines are built from.

    Fixed size on purpose: counters, monotonic timestamps and the two
    intervals. It never holds a status object, and never an exception - an
    exception carries its traceback, which would pin every frame of every
    failed poll for the life of the process."""

    heartbeat: float = HEARTBEAT_INTERVAL
    error_repeat: float = ERROR_REPEAT_INTERVAL
    polls: int = 0
    errors: int = 0
    consecutive_errors: int = 0
    failing_since: float = 0.0
    last_error_logged: float = 0.0
    last_heartbeat: float = 0.0
    last_ok: float = 0.0


def _error_text(err):
    """An exception as a bounded string. Keeps the exception object - and so
    its traceback - out of the log record's args."""
    text = f'{type(err).__name__}: {err}'
    return text if len(text) <= MAX_ERROR_CHARS else text[:MAX_ERROR_CHARS] + '...'


def _duration(seconds):
    seconds = int(seconds)
    if seconds < 60:
        return f'{seconds}s'
    if seconds < 3600:
        return f'{seconds // 60}m{seconds % 60:02d}s'
    return f'{seconds // 3600}h{seconds % 3600 // 60:02d}m'


def _readings(status):
    return (
        f'temp={status.temperature}C humidity={status.humidity}% aqi={status.aqi} '
        f'avg_aqi={status.average_aqi} volume={status.volume} '
        f'filter_h={status.filter_hours_used}'
    )


def _note_failure(state: PollState, when: float, what: str, text: str) -> None:
    """One ERROR when a run of failures starts, then one every
    `error_repeat` seconds for as long as it lasts; the reads in between go to
    DEBUG. Without this a dead device writes an ERROR every 5 seconds."""
    state.errors += 1
    state.consecutive_errors += 1
    if state.consecutive_errors == 1:
        state.failing_since = when
        state.last_error_logged = when
        log.error('%s: %s', what, text)
    elif when - state.last_error_logged >= state.error_repeat:
        state.last_error_logged = when
        log.error(
            'Still failing after %d reads over %s - %s: %s',
            state.consecutive_errors, _duration(when - state.failing_since), what, text,
        )
    else:
        log.debug('%s (%d in a row): %s', what, state.consecutive_errors, text)


def poll_once(device, metrics: Metrics, state: PollState = None, now=time.monotonic) -> bool:
    """Reads the device once and updates the gauges. Returns False (and
    leaves the previous values in place) when the device can't be read."""
    state = state if state is not None else PollState()
    when = now()
    state.polls += 1

    try:
        status = device.status()
    except Exception as err:
        _note_failure(state, when, "Can't get information from device, check token or network", _error_text(err))
        return False

    try:
        update_metrics(metrics, status)
    except Exception as err:
        # The device answered, but a sensor is missing or isn't a number.
        _note_failure(state, when, 'Device answered with a reading that cannot be exported', _error_text(err))
        return False

    if state.consecutive_errors:
        log.info(
            'Device readable again after %d failed read(s) over %s',
            state.consecutive_errors, _duration(when - state.failing_since),
        )
        state.consecutive_errors = 0
        state.failing_since = 0.0
        state.last_heartbeat = 0.0  # summarise the fresh readings right away

    if log.isEnabledFor(logging.DEBUG):
        log.debug('Read ok: %s', _readings(status))

    if state.heartbeat >= 0 and when - state.last_heartbeat >= state.heartbeat:
        state.last_heartbeat = when
        log.info('Device ok: %s (reads=%d, failed=%d)', _readings(status), state.polls, state.errors)

    state.last_ok = when
    return True


def run_forever(device, metrics: Metrics, sleep=time.sleep, should_stop=lambda: False,
                state: PollState = None) -> None:
    state = state if state is not None else PollState()
    while not should_stop():
        ok = poll_once(device, metrics, state)
        sleep(POLL_INTERVAL if ok else RETRY_INTERVAL)


def heartbeat_seconds(env=None):
    """`HEARTBEAT_SECONDS`: seconds between INFO summaries, 0 for one per
    read, negative to turn them off."""
    raw = (env if env is not None else os.environ).get('HEARTBEAT_SECONDS')
    if raw is None or raw == '':
        return float(HEARTBEAT_INTERVAL)
    try:
        return float(raw)
    except ValueError:
        log.warning('HEARTBEAT_SECONDS=%r is not a number, using %ss', raw, HEARTBEAT_INTERVAL)
        return float(HEARTBEAT_INTERVAL)


def _install_signal_handlers(stop: threading.Event) -> None:
    """SIGTERM/SIGINT set `stop`, so `docker stop` leaves a line in the log
    and the process exits at once instead of being killed 10 seconds later."""
    def handle(signum, _frame):
        log.info('Received %s, shutting down', signal.Signals(signum).name)
        stop.set()

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(sig, handle)
        except (ValueError, OSError):  # not the main thread, or no such signal
            log.debug('No handler installed for %s', sig)


def main(argv=None):
    args = build_parser().parse_args(argv)
    log_level = configure_logging(args.log_level)
    heartbeat = heartbeat_seconds()
    log.info('xiaomi exporter starting: %s', describe_config(args, log_level, heartbeat))

    from miio import AirPurifier  # imported here so tests don't need python-miio

    device = AirPurifier(ip=args.ip, token=args.token)
    metrics = create_metrics()
    httpd = start_server(int(args.port))

    stop = threading.Event()
    _install_signal_handlers(stop)
    state = PollState(heartbeat=heartbeat)

    run_forever(device, metrics, sleep=stop.wait, should_stop=stop.is_set, state=state)

    log.info('Stopped after %d read(s), %d failed', state.polls, state.errors)
    httpd.shutdown()


if __name__ == '__main__':
    main()

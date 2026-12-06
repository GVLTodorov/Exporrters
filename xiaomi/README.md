# <img src="icon.svg" width="32" height="32" align="center" alt=""> xiaomi exporter

Prometheus exporter for a Xiaomi air purifier or humidifier on the local network, read over the miio protocol.

**Image** `ghcr.io/gvltodorov/xiaomiexporrter:latest` · **Port** `8000` · [All exporters](../README.md)

## Run

```yaml
services:
  xiaomi-exporter:
    image: ghcr.io/gvltodorov/xiaomiexporrter:latest
    restart: unless-stopped
    ports:
      - 8086:8000
    environment:
      - IP=192.168.1.30
      - TOKEN=change-me
```

Get the device token with
[Xiaomi Cloud Tokens Extractor](https://github.com/PiotrMachowski/Xiaomi-cloud-tokens-extractor).

## Configuration

| Variable | Default | Description |
|---|---|---|
| `IP` | *(required)* | Device IP address |
| `TOKEN` | *(required)* | 32-character miio device token |
| `PORT` | *(required outside Docker)* | Port for `/metrics`. The image always listens on `8000` |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR`. Also `--log-level` |
| `LIB_LOG_LEVEL` | `WARNING` | Level for python-miio's own loggers, kept separate so `LOG_LEVEL=DEBUG` doesn't pull in packet dumps |
| `HEARTBEAT_SECONDS` | `300` | Seconds between `Device ok` summaries. `0` logs one per read, a negative value turns them off |

## Logs

Lines go to stdout, so `docker logs` and Dozzle show them. At the default
`INFO` level a healthy exporter looks like this:

```
2026-12-06T16:52:36+0200 INFO    xiaomi: xiaomi exporter starting: device=192.168.1.30 token=sha256:700def21 (32 chars) port=8000 poll=15s retry=5s heartbeat=300s log_level=INFO
2026-12-06T16:52:36+0200 INFO    xiaomi: Serving metrics on http://0.0.0.0:8000/metrics
2026-12-06T16:52:36+0200 INFO    xiaomi: Device ok: temp=21.6C humidity=44% aqi=7 avg_aqi=9 volume=50 filter_h=31136 (reads=1, failed=0)
2026-12-06T16:52:40+0200 ERROR   xiaomi: Can't get information from device, check token or network: OSError: Unable to discover the device 192.168.1.30
2026-12-06T16:53:40+0200 ERROR   xiaomi: Still failing after 13 reads over 1m00s - Can't get information from device, check token or network: OSError: Unable to discover the device 192.168.1.30
2026-12-06T16:54:10+0200 INFO    xiaomi: Device readable again after 19 failed read(s) over 1m30s
```

- The token is never logged, only a `sha256:` fingerprint of it and its
  length - enough to see that it was rotated or truncated.
- A failing device logs one `ERROR` when the run of failures starts and one
  a minute after that, not one every 5 seconds.
- `LOG_LEVEL=DEBUG` adds a line per read, a line per failed read, and an
  access line per Prometheus scrape.

## Metrics

| Metric | Description |
|---|---|
| `temperature_celsius` | Temperature |
| `humidity_percent` | Relative humidity |
| `aqi_index` | Current air quality index |
| `avarage_aqi_index` | Average air quality index |
| `volume` | Buzzer volume |
| `filter_hours_used` | Filter usage in hours |

## Notes

- The device is read every 15 seconds, or 5 seconds after a failed read.
  When a read fails, the last values stay in place.
- Uses python-miio 0.4.7 (`AirPurifier`) on Python 3.11.
- A device that answers but reports a sensor as `null` is logged and counted
  as a failed read; it no longer takes the poll loop down.
- `SIGTERM` is handled, so `docker stop` logs the shutdown and exits at once.

## Development

```bash
pip install '.[test]'
python -m pytest -m "not leak"  # unit tests
python -m pytest -m leak        # leak tests
```

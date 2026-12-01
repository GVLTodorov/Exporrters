# Exporrters

Prometheus exporters, one per folder. Each one is released as its own image.
**Pick an exporter below for its setup, configuration and metrics.**

| Exporter | What it exports | Image |
|---|---|---|
| [<img src="arr/icon.svg" width="20" height="20" align="center" alt=""> arr](arr/#readme) | Sonarr, Radarr, Prowlarr and Bazarr library, queue, health and indexer stats | `ghcr.io/gvltodorov/arrexporrter` |
| [<img src="binance/icon.svg" width="20" height="20" align="center" alt=""> binance](binance/#readme) | Crypto spot prices from the Binance API | `ghcr.io/gvltodorov/binanceexporrter` |
| [<img src="mikrotik/icon.svg" width="20" height="20" align="center" alt=""> mikrotik](mikrotik/#readme) | MikroTik RouterOS system, interface and connection stats | `ghcr.io/gvltodorov/mikrotikexporrter` |
| [<img src="ping/icon.svg" width="20" height="20" align="center" alt=""> ping](ping/#readme) | ICMP loss and latency (drop-in for `czerwonk/ping_exporter`) | `ghcr.io/gvltodorov/pingexporrter` |
| [<img src="stock/icon.svg" width="20" height="20" align="center" alt=""> stock](stock/#readme) | Stock prices from Polygon.io | `ghcr.io/gvltodorov/stockexporrter` |
| [<img src="weather/icon.svg" width="20" height="20" align="center" alt=""> weather](weather/#readme) | Open-Meteo weather, forecast and air quality | `ghcr.io/gvltodorov/weatherexporrter` |
| [<img src="xiaomi/icon.svg" width="20" height="20" align="center" alt=""> xiaomi](xiaomi/#readme) | Xiaomi air purifier / humidifier sensors | `ghcr.io/gvltodorov/xiaomiexporrter` |

Every exporter serves `/metrics`; opening `/` redirects there. Tags:
`latest`, `X.Y` and `X.Y.Z`.

Building, testing and releasing: [DEVELOPMENT.md](DEVELOPMENT.md).

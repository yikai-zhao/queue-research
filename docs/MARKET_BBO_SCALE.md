# Public historical quote replay, 2026-12-21
Eight consecutive UTC dates (2024-01-01 through 08), Binance USD-M BTCUSDT bookTicker. Official per-archive SHA-256 verified before decompression. [Daily reports and checksum sidecars](../evidence/market-bbo-20261221/) contain exact URLs and snapshot SHA-256. LOBSTER access returned HTTP 503; its full-depth validation remains open.
118,787,812 input quote rows; 118,787,806 unique valid in-day updates (six excluded). Actual exchange BBO, not full-depth market-by-order, fills, or queue position. The replay parses fixed-point fields, audits source ordering, sorts/deduplicates, and builds strictly prior-to-boundary 1-second snapshots. Later lower sequence values cannot overwrite newer quotes. Per-day native elapsed throughput 1.76–1.94M rows/sec; peak RSS up to ~883 MiB. No market order simulation. Archives can be redownloaded; raw vendor data is not redistributed.

Seven expanding, strictly chronological held-out dates, 78,569 nonoverlapping five-second directional midpoint marks. Fit thresholds only on prior dates; results are markouts, not PnL or independent observations. One instrument and eight consecutive dates do not establish robustness.
10,500 independent seeded synthetic null episodes (3,500 each iid, serial and heteroskedastic), plus 1,000 positive controls. Nominal 5% naive false-positive rates 5.09%, 30.94%, 30.77%; circular-shift rates 4.89%, 9.63%, 9.51%. Dependence still causes overrejection; do not claim calibrated significance. Positive detection 73.3% shift vs 94.7% naive.

## Reproduce (no paid infrastructure)
Python 3.11+, NumPy for the synthetic calibration, g++ and unzip for historical replay.
```sh
mkdir -p data replay
for d in 01 02 03 04 05 06 07 08; do
  f=BTCUSDT-bookTicker-2024-01-$d.zip
  u=https://data.binance.vision/data/futures/um/daily/bookTicker/BTCUSDT/$f
  curl -fL "$u" -o "data/$f"
  curl -fL "$u.CHECKSUM" -o "data/$f.CHECKSUM"
done
g++ -std=c++17 -O3 -Wall -Wextra -Wpedantic cpp/bbo_replay.cpp -o /tmp/bbo_replay
python scripts/replay_binance_bbo.py --binary /tmp/bbo_replay --out replay data/*.zip
python scripts/market_holdout.py replay/*.snapshots.csv --out replay/holdout.json
python scripts/calibrate_null_multiregime.py --out replay/null
python -m unittest discover -s tests -v
```

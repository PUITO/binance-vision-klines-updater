# Binance Vision Klines Daily Updater

Automated daily fetch of Binance spot klines (3m, 5m, 15m, 30m) from `https://data-api.binance.vision`.

## Dataset
Updates: https://huggingface.co/datasets/puito123/binance-klines-3m-5m-10m-30m

- Data stored by year: `{SYMBOL}/{INTERVAL}/{YEAR}.parquet`
- Compressed Parquet (zstd)
- Timestamps in microseconds
- Symbols: BTCUSDT, ETHUSDT (extensible)
- Note: Interval "10m" is invalid on Binance; dataset uses 15m.

## Setup
1. In this GitHub repo Settings > Secrets and variables > Actions, add secret:
   - `HF_TOKEN` = your Hugging Face access token (with write access)

2. The workflow runs daily at 01:00 UTC via cron, or manually via workflow_dispatch.

## Manual run
```bash
export HF_TOKEN=hf_your_token
python update_klines.py
```

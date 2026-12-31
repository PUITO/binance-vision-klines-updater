#!/usr/bin/env python3
"""
Daily updater for Binance klines (3m, 5m, 15m, 30m) datasets on Hugging Face.
Fetches from https://data-api.binance.vision/api/v3/klines
Stores yearly Parquet files: {symbol}/{interval}/{year}.parquet
Updates https://huggingface.co/datasets/puito123/binance-klines-3m-5m-10m-30m
Note: 10m is invalid interval; uses 15m as in existing dataset.
Timestamps converted to microseconds for consistency with existing data.
"""

import os
import time
from datetime import datetime, timezone
from typing import List, Optional

import pandas as pd
import requests
from huggingface_hub import HfApi, hf_hub_download

# Config
HF_TOKEN = os.getenv("HF_TOKEN")
if not HF_TOKEN:
    raise ValueError("HF_TOKEN environment variable is required")
REPO_ID = "puito123/binance-klines-3m-5m-10m-30m"
SYMBOLS = ["BTCUSDT", "ETHUSDT"]  # extend as needed
INTERVALS = ["3m", "5m", "15m", "30m"]
BASE_URL = "https://data-api.binance.vision/api/v3/klines"
LIMIT = 1000
COLUMNS = [
    "open_time", "open", "high", "low", "close", "volume",
    "close_time", "quote_volume", "count", "taker_buy_volume",
    "taker_buy_quote_volume", "ignore"
]
DTYPES = {
    "open_time": "int64",
    "open": "float64",
    "high": "float64",
    "low": "float64",
    "close": "float64",
    "volume": "float64",
    "close_time": "int64",
    "quote_volume": "float64",
    "count": "int64",
    "taker_buy_volume": "float64",
    "taker_buy_quote_volume": "float64",
    "ignore": "int64",
}

api = HfApi(token=HF_TOKEN)


def fetch_klines(symbol: str, interval: str, start_time_ms: Optional[int] = None) -> List[list]:
    """Fetch klines from data-api.binance.vision, paginated."""
    all_data = []
    params = {
        "symbol": symbol,
        "interval": interval,
        "limit": LIMIT,
    }
    if start_time_ms:
        params["startTime"] = start_time_ms

    while True:
        try:
            resp = requests.get(BASE_URL, params=params, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            if not data or not isinstance(data, list):
                break
            all_data.extend(data)
            if len(data) < LIMIT:
                break
            last_open = data[-1][0]
            params["startTime"] = last_open + 1
            time.sleep(0.2)
        except Exception as e:
            print(f"Fetch error for {symbol} {interval}: {e}")
            break
    return all_data


def load_existing_parquet(symbol: str, interval: str, year: int) -> Optional[pd.DataFrame]:
    path_in_repo = f"{symbol}/{interval}/{year}.parquet"
    try:
        local_path = hf_hub_download(
            repo_id=REPO_ID,
            filename=path_in_repo,
            repo_type="dataset",
            token=HF_TOKEN,
        )
        df = pd.read_parquet(local_path)
        print(f"Loaded existing {path_in_repo}: {len(df)} rows")
        return df
    except Exception as e:
        print(f"No existing file {path_in_repo} or error: {e}")
        return None


def process_and_update(symbol: str, interval: str):
    current_year = datetime.now(timezone.utc).year
    df_existing = load_existing_parquet(symbol, interval, current_year)

    start_time_ms = None
    if df_existing is not None and not df_existing.empty:
        last_us = int(df_existing["open_time"].max())
        start_time_ms = (last_us // 1000) + 1
        print(f"Updating {symbol} {interval} from {start_time_ms} ms")
    else:
        start_time_ms = int((datetime.now(timezone.utc).timestamp() - 30 * 86400) * 1000)
        print(f"No existing, fetching recent for {symbol} {interval}")

    raw = fetch_klines(symbol, interval, start_time_ms)
    if not raw:
        print(f"No new data for {symbol} {interval}")
        return

    df_new = pd.DataFrame(raw, columns=COLUMNS)
    df_new["open_time"] = df_new["open_time"].astype("int64") * 1000
    df_new["close_time"] = df_new["close_time"].astype("int64") * 1000
    for col in DTYPES:
        if col not in ["open_time", "close_time"]:
            df_new[col] = df_new[col].astype(DTYPES[col])
    df_new = df_new.drop(columns=["ignore"], errors="ignore")

    if df_existing is not None:
        df = pd.concat([df_existing, df_new], ignore_index=True)
    else:
        df = df_new

    df = df.drop_duplicates(subset=["open_time"]).sort_values("open_time").reset_index(drop=True)

    out_path = f"/tmp/{symbol}_{interval}_{current_year}.parquet"
    df.to_parquet(out_path, compression="zstd", index=False)
    print(f"Saved {len(df)} rows to {out_path}")

    path_in_repo = f"{symbol}/{interval}/{current_year}.parquet"
    api.upload_file(
        path_or_fileobj=out_path,
        path_in_repo=path_in_repo,
        repo_id=REPO_ID,
        repo_type="dataset",
        token=HF_TOKEN,
        commit_message=f"Update {symbol} {interval} {current_year} with latest data",
    )
    print(f"Uploaded {path_in_repo}")


def main():
    print(f"Starting update at {datetime.now(timezone.utc).isoformat()}")
    for symbol in SYMBOLS:
        for interval in INTERVALS:
            try:
                process_and_update(symbol, interval)
            except Exception as e:
                print(f"Error processing {symbol} {interval}: {e}")
    print("Update complete.")


if __name__ == "__main__":
    main()

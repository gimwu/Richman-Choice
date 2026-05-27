#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import random
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import akshare as ak
import baostock as bs
import psycopg

BAOSTOCK_DAILY_FIELDS = (
    "date,code,open,high,low,close,preclose,volume,amount,"
    "adjustflag,turn,tradestatus,pctChg,isST"
)


@dataclass(frozen=True)
class StockMeta:
    asset_id: str
    symbol: str
    name: str
    market: str


@dataclass(frozen=True)
class StockFetchResult:
    stock: StockMeta
    rows: list[tuple[Any, ...]]
    error: str | None = None


def load_env_file(env_path: Path) -> None:
    if not env_path.exists():
        raise FileNotFoundError(f"Env file not found: {env_path}")

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ[key.strip()] = value.strip()


def require_env(key: str) -> str:
    value = os.getenv(key)
    if not value:
        raise ValueError(f"Missing required env var: {key}")
    return value


def to_market(symbol: str) -> str:
    if symbol.startswith(("600", "601", "603", "605", "688", "689", "900")):
        return "SH"
    if symbol.startswith(("000", "001", "002", "003", "300", "301", "200")):
        return "SZ"
    if symbol.startswith(("430", "830", "831", "832", "833", "834", "835", "836", "837", "838", "839")):
        return "BJ"
    return "CN"


def to_baostock_code(symbol: str) -> str:
    market = to_market(symbol)
    if market == "SH":
        return f"sh.{symbol}"
    if market == "SZ":
        return f"sz.{symbol}"
    if market == "BJ":
        # BaoStock mostly covers SH/SZ. BJ may be unavailable in some cases.
        return f"bj.{symbol}"
    return symbol


def ensure_tables(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS assets (
                id TEXT PRIMARY KEY,
                symbol TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                asset_type TEXT NOT NULL DEFAULT 'equity',
                market TEXT NOT NULL DEFAULT 'CN',
                currency TEXT NOT NULL DEFAULT 'CNY',
                is_active BOOLEAN NOT NULL DEFAULT TRUE
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS asset_prices (
                asset_id TEXT NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
                ts DATE NOT NULL,
                open DOUBLE PRECISION,
                high DOUBLE PRECISION,
                low DOUBLE PRECISION,
                close DOUBLE PRECISION NOT NULL,
                volume DOUBLE PRECISION,
                source TEXT NOT NULL DEFAULT 'akshare',
                PRIMARY KEY (asset_id, ts)
            );
            """
        )
    conn.commit()


def fetch_stock_list_akshare(max_attempts: int = 6, base_sleep_seconds: float = 2.0) -> list[StockMeta]:
    last_error: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            spot_df = ak.stock_zh_a_spot_em()
            stocks: list[StockMeta] = []
            for _, row in spot_df.iterrows():
                symbol = str(row["代码"]).strip()
                name = str(row["名称"]).strip()
                if not symbol or not name:
                    continue
                stocks.append(
                    StockMeta(
                        asset_id=f"a_cn_{symbol}",
                        symbol=symbol,
                        name=name,
                        market=to_market(symbol),
                    )
                )
            if stocks:
                return stocks
            raise RuntimeError("Empty stock list returned from provider")
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            sleep_seconds = base_sleep_seconds * attempt
            print(
                f"[WARN] fetch_stock_list attempt {attempt}/{max_attempts} failed: {exc}. "
                f"Retrying in {sleep_seconds:.1f}s"
            )
            time.sleep(sleep_seconds)

    raise RuntimeError(f"Failed to fetch stock list after {max_attempts} attempts: {last_error}")


def fetch_stock_list_baostock(max_attempts: int = 6, base_sleep_seconds: float = 2.0) -> list[StockMeta]:
    last_error: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            rs = bs.query_stock_basic()
            if rs.error_code != "0":
                raise RuntimeError(f"query_stock_basic error: {rs.error_msg}")

            fields = rs.fields
            stocks: list[StockMeta] = []
            while rs.next():
                row = rs.get_row_data()
                row_map = {key: value for key, value in zip(fields, row, strict=False)}
                code = row_map.get("code", "")
                name = row_map.get("code_name", "")
                sec_type = row_map.get("type", "")
                status = row_map.get("status", "")

                # Keep only active A-share stocks.
                if sec_type != "1" or status != "1":
                    continue
                if not code or "." not in code:
                    continue
                market_prefix, symbol = code.split(".", 1)
                market = market_prefix.upper()
                if market not in {"SH", "SZ", "BJ"}:
                    continue
                if len(symbol) != 6 or not symbol.isdigit():
                    continue

                stocks.append(
                    StockMeta(
                        asset_id=f"a_cn_{symbol}",
                        symbol=symbol,
                        name=name or symbol,
                        market=market,
                    )
                )
            if stocks:
                return stocks
            raise RuntimeError("Empty stock list returned from BaoStock")
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            sleep_seconds = base_sleep_seconds * attempt
            print(
                f"[WARN] fetch_stock_list_baostock attempt {attempt}/{max_attempts} failed: {exc}. "
                f"Retrying in {sleep_seconds:.1f}s"
            )
            time.sleep(sleep_seconds)

    raise RuntimeError(f"Failed to fetch BaoStock list after {max_attempts} attempts: {last_error}")


def fetch_single_stock_history(
    stock: StockMeta,
    start_date: str,
    end_date: str,
    max_attempts: int,
    base_sleep_seconds: float,
    jitter_seconds: float,
) -> StockFetchResult:
    last_error: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            if jitter_seconds > 0:
                time.sleep(random.uniform(0, jitter_seconds))

            hist_df = ak.stock_zh_a_hist(
                symbol=stock.symbol,
                period="daily",
                start_date=start_date,
                end_date=end_date,
                adjust="",
            )

            rows: list[tuple[Any, ...]] = []
            if hist_df.empty:
                return StockFetchResult(stock=stock, rows=rows)

            for _, row in hist_df.iterrows():
                rows.append(
                    (
                        stock.asset_id,
                        row["日期"],
                        float(row["开盘"]),
                        float(row["最高"]),
                        float(row["最低"]),
                        float(row["收盘"]),
                        float(row["成交量"]) if row.get("成交量") is not None else None,
                        "akshare",
                    )
                )
            return StockFetchResult(stock=stock, rows=rows)
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt >= max_attempts:
                break
            sleep_seconds = base_sleep_seconds * attempt + random.uniform(0, jitter_seconds)
            time.sleep(sleep_seconds)

    return StockFetchResult(stock=stock, rows=[], error=str(last_error))


def fetch_single_stock_history_baostock(
    stock: StockMeta,
    start_date: str,
    end_date: str,
    max_attempts: int,
    base_sleep_seconds: float,
    jitter_seconds: float,
) -> StockFetchResult:
    last_error: Exception | None = None
    start = f"{start_date[:4]}-{start_date[4:6]}-{start_date[6:8]}"
    end = f"{end_date[:4]}-{end_date[4:6]}-{end_date[6:8]}"
    bs_code = to_baostock_code(stock.symbol)

    for attempt in range(1, max_attempts + 1):
        try:
            if jitter_seconds > 0:
                time.sleep(random.uniform(0, jitter_seconds))

            rs = bs.query_history_k_data_plus(
                bs_code,
                BAOSTOCK_DAILY_FIELDS,
                start_date=start,
                end_date=end,
                frequency="d",
                adjustflag="3",
            )
            if rs.error_code != "0":
                raise RuntimeError(f"query_history error: {rs.error_msg}")

            fields = rs.fields
            rows: list[tuple[Any, ...]] = []
            while rs.error_code == "0" and rs.next():
                row = rs.get_row_data()
                row_map = {key: value for key, value in zip(fields, row, strict=False)}
                trade_status = row_map.get("tradestatus", "1")
                # Skip paused/invalid trading days.
                if trade_status != "1":
                    continue

                close = row_map.get("close", "")
                if not close:
                    continue

                rows.append(
                    (
                        stock.asset_id,
                        row_map.get("date"),
                        float(row_map["open"]) if row_map.get("open") else None,
                        float(row_map["high"]) if row_map.get("high") else None,
                        float(row_map["low"]) if row_map.get("low") else None,
                        float(close),
                        float(row_map["volume"]) if row_map.get("volume") else None,
                        "baostock",
                    )
                )
            return StockFetchResult(stock=stock, rows=rows)
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt >= max_attempts:
                break
            sleep_seconds = base_sleep_seconds * attempt + random.uniform(0, jitter_seconds)
            time.sleep(sleep_seconds)

    return StockFetchResult(stock=stock, rows=[], error=str(last_error))


def insert_assets(conn: psycopg.Connection, stocks: list[StockMeta]) -> None:
    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO assets (id, symbol, name, asset_type, market, currency, is_active)
            VALUES (%s, %s, %s, 'equity', %s, 'CNY', TRUE)
            ON CONFLICT (id) DO UPDATE
            SET
                symbol = EXCLUDED.symbol,
                name = EXCLUDED.name,
                market = EXCLUDED.market,
                is_active = TRUE;
            """,
            [(s.asset_id, s.symbol, s.name, s.market) for s in stocks],
        )
    conn.commit()


def insert_prices(conn: psycopg.Connection, rows: list[tuple[Any, ...]]) -> None:
    if not rows:
        return
    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO asset_prices (asset_id, ts, open, high, low, close, volume, source)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (asset_id, ts) DO UPDATE
            SET
                open = EXCLUDED.open,
                high = EXCLUDED.high,
                low = EXCLUDED.low,
                close = EXCLUDED.close,
                volume = EXCLUDED.volume,
                source = EXCLUDED.source;
            """,
            rows,
        )


def flush_pending_rows(conn: psycopg.Connection, pending_rows: list[tuple[Any, ...]], batch_size: int) -> int:
    flushed = 0
    while len(pending_rows) >= batch_size:
        chunk = pending_rows[:batch_size]
        insert_prices(conn, chunk)
        conn.commit()
        del pending_rows[:batch_size]
        flushed += len(chunk)
    return flushed


def write_failed_symbols(file_path: Path, failed: list[StockFetchResult]) -> None:
    lines = [f"{item.stock.symbol},{item.stock.name},{item.error or ''}" for item in failed]
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text("\n".join(lines), encoding="utf-8")


def load_symbols_from_failed_file(file_path: Path) -> set[str]:
    if not file_path.exists():
        return set()
    symbols: set[str] = set()
    for raw in file_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        symbol = line.split(",", 1)[0].strip()
        if symbol:
            symbols.add(symbol)
    return symbols


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest A-share daily data to PostgreSQL")
    parser.add_argument("--env-file", default=".env.gcp-db")
    parser.add_argument(
        "--provider",
        choices=["baostock", "akshare"],
        default="baostock",
        help="Market data provider (default: baostock)",
    )
    parser.add_argument("--days", type=int, default=7, help="Number of recent days to fetch (default: 7)")
    parser.add_argument("--workers", type=int, default=3, help="Concurrent stock fetch workers (default: 3)")
    parser.add_argument("--limit-symbols", type=int, default=0, help="Only ingest first N symbols for debugging")
    parser.add_argument("--batch-size", type=int, default=200, help="DB insert batch size (default: 200)")
    parser.add_argument("--stock-retries", type=int, default=4, help="Per-stock fetch retries (default: 4)")
    parser.add_argument("--retry-base-sleep", type=float, default=1.5, help="Retry base sleep seconds (default: 1.5)")
    parser.add_argument("--jitter-seconds", type=float, default=0.8, help="Random jitter seconds (default: 0.8)")
    parser.add_argument(
        "--failed-symbols-file",
        default="scripts/failed_symbols_ashare.csv",
        help="Output file for failed symbols (default: scripts/failed_symbols_ashare.csv)",
    )
    parser.add_argument(
        "--only-failed",
        action="store_true",
        help="Only retry symbols listed in --failed-symbols-file",
    )
    args = parser.parse_args()

    load_env_file(Path(args.env_file).expanduser().resolve())
    host = require_env("DB_HOST")
    port = require_env("DB_PORT")
    db_name = require_env("DB_NAME")
    db_user = require_env("DB_USER")
    db_password = require_env("DB_PASSWORD")
    sslmode = os.getenv("DB_SSLMODE", "require")
    timeout = int(os.getenv("DB_CONNECT_TIMEOUT", "10"))

    conninfo = (
        f"host={host} port={port} dbname={db_name} user={db_user} "
        f"password={db_password} sslmode={sslmode} connect_timeout={timeout}"
    )

    end = date.today()
    start = end - timedelta(days=max(args.days - 1, 0))
    start_date = start.strftime("%Y%m%d")
    end_date = end.strftime("%Y%m%d")

    print(f"Fetching A-share daily data from {start_date} to {end_date} with provider={args.provider} ...")

    if args.provider == "baostock":
        login_result = bs.login()
        if login_result.error_code != "0":
            raise RuntimeError(f"BaoStock login failed: {login_result.error_msg}")
        stocks = fetch_stock_list_baostock()
    else:
        stocks = fetch_stock_list_akshare()

    failed_file_path = Path(args.failed_symbols_file).expanduser().resolve()
    if args.only_failed:
        failed_symbols = load_symbols_from_failed_file(failed_file_path)
        if not failed_symbols:
            print(f"No failed symbols found in {failed_file_path}, nothing to ingest.")
            return 0
        stocks = [stock for stock in stocks if stock.symbol in failed_symbols]

    if args.limit_symbols > 0:
        stocks = stocks[: args.limit_symbols]

    if args.provider == "baostock" and args.workers > 1:
        print("[INFO] BaoStock mode is more stable with single worker. Force workers=1.")
        args.workers = 1

    print(f"Total A-share symbols: {len(stocks)}")

    total_price_rows = 0
    success_symbols = 0
    failed_symbols = 0
    pending_rows: list[tuple[Any, ...]] = []
    failed_items: list[StockFetchResult] = []

    with psycopg.connect(conninfo) as conn:
        ensure_tables(conn)
        insert_assets(conn, stocks)

        start_ts = time.time()
        with ThreadPoolExecutor(max_workers=max(args.workers, 1)) as executor:
            futures = {
                executor.submit(
                    fetch_single_stock_history_baostock if args.provider == "baostock" else fetch_single_stock_history,
                    stock,
                    start_date,
                    end_date,
                    max(args.stock_retries, 1),
                    max(args.retry_base_sleep, 0.1),
                    max(args.jitter_seconds, 0),
                ): stock
                for stock in stocks
            }

            for idx, future in enumerate(as_completed(futures), start=1):
                result = future.result()
                if result.error:
                    failed_symbols += 1
                    failed_items.append(result)
                    print(f"[WARN] fetch failed for {result.stock.symbol} {result.stock.name}: {result.error}")
                else:
                    success_symbols += 1
                    pending_rows.extend(result.rows)
                    total_price_rows += len(result.rows)
                    flush_pending_rows(conn, pending_rows, max(args.batch_size, 1))

                if idx % 200 == 0:
                    elapsed = time.time() - start_ts
                    print(
                        f"Progress {idx}/{len(stocks)} | success={success_symbols} "
                        f"failed={failed_symbols} rows={total_price_rows} elapsed={elapsed:.1f}s"
                    )

        if pending_rows:
            insert_prices(conn, pending_rows)
            conn.commit()
            pending_rows.clear()

    print("Ingestion finished.")
    print(f"symbols_total={len(stocks)}")
    print(f"symbols_success={success_symbols}")
    print(f"symbols_failed={failed_symbols}")
    print(f"price_rows_upserted={total_price_rows}")
    write_failed_symbols(failed_file_path, failed_items)
    print(f"failed_symbols_file={failed_file_path}")

    if args.provider == "baostock":
        bs.logout()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import baostock as bs


def export_stock_list(output_path: Path, only_active: bool) -> tuple[int, int]:
    login_result = bs.login()
    if login_result.error_code != "0":
        raise RuntimeError(
            f"BaoStock login failed: error_code={login_result.error_code}, error_msg={login_result.error_msg}"
        )

    try:
        rs = bs.query_stock_basic()
        if rs.error_code != "0":
            raise RuntimeError(
                f"query_stock_basic failed: error_code={rs.error_code}, error_msg={rs.error_msg}"
            )

        fields = rs.fields
        rows: list[dict[str, str]] = []

        while rs.error_code == "0" and rs.next():
            row_data = rs.get_row_data()
            row_map = {key: value for key, value in zip(fields, row_data, strict=False)}
            code = row_map.get("code", "")
            if "." not in code:
                continue

            market_prefix, symbol = code.split(".", 1)
            market = market_prefix.upper()
            if market not in {"SH", "SZ", "BJ"}:
                continue

            # type=1 means stock in BaoStock stock_basic table.
            if row_map.get("type") != "1":
                continue

            if only_active and row_map.get("status") != "1":
                continue

            rows.append(
                {
                    "asset_id": f"a_cn_{symbol}",
                    "code": code,
                    "symbol": symbol,
                    "name": row_map.get("code_name", ""),
                    "market": market,
                    "ipo_date": row_map.get("ipoDate", ""),
                    "out_date": row_map.get("outDate", ""),
                    "type": row_map.get("type", ""),
                    "status": row_map.get("status", ""),
                }
            )

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "asset_id",
                    "code",
                    "symbol",
                    "name",
                    "market",
                    "ipo_date",
                    "out_date",
                    "type",
                    "status",
                ],
            )
            writer.writeheader()
            writer.writerows(rows)

        active_count = sum(1 for row in rows if row["status"] == "1")
        return len(rows), active_count
    finally:
        bs.logout()


def main() -> int:
    parser = argparse.ArgumentParser(description="Export A-share stock list to CSV using BaoStock")
    parser.add_argument(
        "--output",
        default="scripts/ashare_stock_list.csv",
        help="CSV output path (default: scripts/ashare_stock_list.csv)",
    )
    parser.add_argument(
        "--only-active",
        action="store_true",
        help="Only export active stocks (status=1)",
    )
    args = parser.parse_args()

    output_path = Path(args.output).expanduser().resolve()
    total_count, active_count = export_stock_list(output_path=output_path, only_active=args.only_active)

    print("Export completed.")
    print(f"csv_path={output_path}")
    print(f"stocks_total={total_count}")
    print(f"stocks_active={active_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

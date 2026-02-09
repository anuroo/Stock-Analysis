#!/usr/bin/env python3
"""Minimal local dashboard server.

Serves static UI and JSON APIs derived from local Excel/CSV/JSON files.
No external dependencies beyond pandas + stdlib.
"""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import pandas as pd

# Project root containing the data folders.
ROOT_DIR = Path(__file__).resolve().parents[1]
# Static UI assets.
PUBLIC_DIR = Path(__file__).resolve().parent / "public"

# Data folders (local, precomputed).
SECTORS_DIR = ROOT_DIR / "Sectors"
NIFTY500_DIR = ROOT_DIR / "Nifty 500"


def _lower(s: str) -> str:
    return s.strip().lower()


def _find_col(columns: Iterable[str], keyword_sets: List[List[str]]) -> Optional[str]:
    cols = list(columns)
    lower_cols = {c: _lower(c) for c in cols}

    # Exact or case-insensitive match first
    for keywords in keyword_sets:
        for c in cols:
            if _lower(c) == _lower(" ".join(keywords)):
                return c

    # Substring keyword match
    for keywords in keyword_sets:
        for c, lc in lower_cols.items():
            if all(k in lc for k in keywords):
                return c
    return None


def _read_table(path: Path) -> pd.DataFrame:
    # Support CSV / JSON / Excel data sources.
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    if path.suffix.lower() in {".json", ".jsn"}:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return pd.DataFrame(data)
    if path.suffix.lower() in {".xlsx", ".xls"}:
        xl = pd.ExcelFile(path)
        sheet = "All" if "All" in xl.sheet_names else xl.sheet_names[0]
        return xl.parse(sheet)
    raise ValueError(f"Unsupported file type: {path}")


def _coerce_number(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")

def _to_float(value: Any) -> Optional[float]:
    try:
        num = float(value)
        if pd.isna(num):
            return None
        return num
    except Exception:
        return None


def _pick_first_file(folder: Path, patterns: List[str]) -> Optional[Path]:
    # Pick the first matching file (sorted) for deterministic loading.
    files: List[Path] = []
    for pattern in patterns:
        files.extend(sorted(folder.glob(pattern)))
    return files[0] if files else None


def _sector_source_file() -> Optional[Path]:
    # The sector overview file lives under "Sectors/All Sectors".
    all_dir = SECTORS_DIR / "All Sectors"
    if not all_dir.exists():
        return None
    return _pick_first_file(all_dir, ["*.xlsx", "*.xls", "*.csv", "*.json"])


def _nifty500_source_file() -> Optional[Path]:
    # Prefer the NIFTY50 benchmark file when available.
    if not NIFTY500_DIR.exists():
        return None
    # Prefer NIFTY50 benchmark file when present
    preferred = sorted(NIFTY500_DIR.glob("*NIFTY50*.xlsx"))
    if preferred:
        return preferred[0]
    return _pick_first_file(NIFTY500_DIR, ["*.xlsx", "*.xls", "*.csv", "*.json"])


def _build_sector_map() -> Dict[str, str]:
    # Build a mapping of stock symbol/ticker -> sector name from sector folders.
    mapping: Dict[str, str] = {}
    if not SECTORS_DIR.exists():
        return mapping

    for sector_dir in SECTORS_DIR.iterdir():
        if not sector_dir.is_dir() or sector_dir.name == "All Sectors":
            continue
        files = list(sector_dir.glob("*Stocks*.*"))
        if not files:
            continue
        # Use the first data file per sector
        path = sorted(files)[0]
        try:
            df = _read_table(path)
        except Exception:
            continue

        symbol_col = _find_col(df.columns, [["symbol"], ["stock"], ["name"]])
        yahoo_col = _find_col(df.columns, [["yahoo"], ["ticker"]])

        for _, row in df.iterrows():
            symbol = str(row.get(symbol_col, "")).strip() if symbol_col else ""
            yahoo = str(row.get(yahoo_col, "")).strip() if yahoo_col else ""
            if symbol:
                mapping[symbol] = sector_dir.name
            if yahoo:
                mapping[yahoo] = sector_dir.name
    return mapping


def load_sectors() -> List[Dict[str, Any]]:
    # Load sector summary and compute outperforming status.
    path = _sector_source_file()
    if not path:
        return []

    df = _read_table(path)

    sector_col = _find_col(df.columns, [["sector"], ["sector name"], ["name"]])
    rel_col = _find_col(
        df.columns,
        [
            ["relchange", "6m"],
            ["excessreturn", "6m"],
            ["relative", "performance"],
        ],
    )
    sector_rsi_col = _find_col(df.columns, [["rsi14", "sector"], ["rsi", "sector"]])
    index_rsi_col = _find_col(
        df.columns, [["rsi14", "index"], ["rsi", "index"], ["rsi", "benchmark"]]
    )

    if not rel_col:
        sector_return = _find_col(df.columns, [["sectorreturn"], ["sector return"]])
        index_return = _find_col(df.columns, [["indexreturn"], ["index return"]])
        if sector_return and index_return:
            df["__relperf"] = _coerce_number(df[sector_return]) - _coerce_number(
                df[index_return]
            )
            rel_col = "__relperf"

    sectors: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        name = str(row.get(sector_col, "")).strip() if sector_col else ""
        rel = (
            _to_float(_coerce_number(pd.Series([row.get(rel_col)])).iloc[0])
            if rel_col
            else None
        )
        sector_rsi = (
            _to_float(_coerce_number(pd.Series([row.get(sector_rsi_col)])).iloc[0])
            if sector_rsi_col
            else None
        )
        index_rsi = (
            _to_float(_coerce_number(pd.Series([row.get(index_rsi_col)])).iloc[0])
            if index_rsi_col
            else None
        )

        outperforming = bool(
            (rel is not None and rel > 0)
            and (sector_rsi is not None and index_rsi is not None and sector_rsi > index_rsi)
        )

        if name:
            sectors.append(
                {
                    "sector": name,
                    "relative_performance": rel,
                    "sector_rsi": sector_rsi,
                    "nifty_rsi": index_rsi,
                    "outperforming": outperforming,
                }
            )
    return sectors


def load_stocks() -> List[Dict[str, Any]]:
    # Load Nifty 500 stock list and attach sector mapping.
    path = _nifty500_source_file()
    if not path:
        return []

    df = _read_table(path)
    sector_map = _build_sector_map()

    symbol_col = _find_col(df.columns, [["symbol"], ["stock"], ["name"]])
    yahoo_col = _find_col(df.columns, [["yahoo"], ["ticker"]])
    rel_col = _find_col(
        df.columns,
        [
            ["relchange", "6m"],
            ["excessreturn", "6m"],
            ["relative", "performance"],
        ],
    )
    stock_rsi_col = _find_col(df.columns, [["rsi14", "stock"], ["rsi", "stock"]])
    index_rsi_col = _find_col(
        df.columns, [["rsi14", "benchmark"], ["rsi", "benchmark"], ["rsi", "index"]]
    )

    if not rel_col:
        stock_return = _find_col(df.columns, [["stockreturn"], ["stock return"]])
        index_return = _find_col(df.columns, [["benchmarkreturn"], ["indexreturn"]])
        if stock_return and index_return:
            df["__relperf"] = _coerce_number(df[stock_return]) - _coerce_number(
                df[index_return]
            )
            rel_col = "__relperf"

    stocks: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        symbol = str(row.get(symbol_col, "")).strip() if symbol_col else ""
        yahoo = str(row.get(yahoo_col, "")).strip() if yahoo_col else ""
        rel = (
            _to_float(_coerce_number(pd.Series([row.get(rel_col)])).iloc[0])
            if rel_col
            else None
        )
        stock_rsi = (
            _to_float(_coerce_number(pd.Series([row.get(stock_rsi_col)])).iloc[0])
            if stock_rsi_col
            else None
        )
        index_rsi = (
            _to_float(_coerce_number(pd.Series([row.get(index_rsi_col)])).iloc[0])
            if index_rsi_col
            else None
        )

        sector = sector_map.get(yahoo) or sector_map.get(symbol) or "Unknown"
        outperforming = bool(
            (rel is not None and rel > 0)
            and (stock_rsi is not None and index_rsi is not None and stock_rsi > index_rsi)
        )

        if symbol or yahoo:
            stocks.append(
                {
                    "stock": symbol or yahoo,
                    "sector": sector,
                    "relative_performance": rel,
                    "stock_rsi": stock_rsi,
                    "nifty_rsi": index_rsi,
                    "outperforming": outperforming,
                }
            )
    return stocks


class DashboardHandler(BaseHTTPRequestHandler):
    def _send_json(self, data: Any, status: int = 200) -> None:
        # JSON response helper.
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path: Path) -> None:
        # Static file response helper.
        if not path.exists() or not path.is_file():
            self.send_error(404, "Not Found")
            return
        mime = "text/plain"
        if path.suffix == ".html":
            mime = "text/html; charset=utf-8"
        elif path.suffix == ".css":
            mime = "text/css; charset=utf-8"
        elif path.suffix == ".js":
            mime = "application/javascript; charset=utf-8"
        elif path.suffix == ".svg":
            mime = "image/svg+xml"

        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path.startswith("/api/sectors"):
            sectors = load_sectors()
            self._send_json({"sectors": sectors})
            return
        if self.path.startswith("/api/stocks"):
            stocks = load_stocks()
            self._send_json({"stocks": stocks})
            return
        if self.path.startswith("/api/summary"):
            sectors = load_sectors()
            stocks = load_stocks()
            summary = {
                "total_sectors": len(sectors),
                "outperforming_sectors": sum(1 for s in sectors if s["outperforming"]),
                "total_stocks": len(stocks),
                "outperforming_stocks": sum(1 for s in stocks if s["outperforming"]),
            }
            self._send_json(summary)
            return

        if self.path == "/" or self.path == "":
            self._send_file(PUBLIC_DIR / "index.html")
            return

        # Serve static assets
        rel = self.path.lstrip("/")
        self._send_file(PUBLIC_DIR / rel)


def run(host: str = "127.0.0.1", port: int = 8000) -> None:
    server = HTTPServer((host, port), DashboardHandler)
    print(f"Dashboard running at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    host = os.getenv("DASHBOARD_HOST", "127.0.0.1")
    port = int(os.getenv("DASHBOARD_PORT", "8000"))
    run(host=host, port=port)

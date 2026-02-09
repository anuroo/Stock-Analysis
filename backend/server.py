"""FastAPI app for auth + protected dashboard API + static frontend."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field
from starlette.requests import Request
from starlette.responses import Response

from .auth import create_access_token, get_current_user, hash_password, verify_password
from .models import (
    User,
    create_user,
    get_db,
    get_user_by_email,
    get_user_by_username,
    get_user_by_username_or_email,
    init_db,
    update_last_login,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT_DIR / "frontend"
METADATA_PATH = ROOT_DIR / "metadata.json"
SECTORS_DIR = ROOT_DIR / "Sectors"
NIFTY500_DIR = ROOT_DIR / "Nifty 500"
SECTOR_MAPPING_FILES = [
    ROOT_DIR / "sector_mapping.csv",
    ROOT_DIR / "sector_mapping.xlsx",
    ROOT_DIR / "sector_mapping.json",
]

app = FastAPI(title="Momentum Dashboard Auth API")

# CORS: allow your frontend origin(s) only. Update in production.
allowed_origins = os.getenv("CORS_ORIGINS", "http://localhost:8000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in allowed_origins if o.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def no_cache_headers(request: Request, call_next):
    response: Response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def _lower(text: str) -> str:
    return text.strip().lower()


def _find_col(columns: Iterable[str], keyword_sets: List[List[str]]) -> Optional[str]:
    cols = list(columns)
    lower_cols = {c: _lower(c) for c in cols}

    # Exact case-insensitive match first
    for keywords in keyword_sets:
        target = _lower(" ".join(keywords))
        for c in cols:
            if _lower(c) == target:
                return c

    # Substring keyword match
    for keywords in keyword_sets:
        for c, lc in lower_cols.items():
            if all(k in lc for k in keywords):
                return c
    return None


def _read_table(path: Path) -> pd.DataFrame:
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
    files: List[Path] = []
    for pattern in patterns:
        files.extend(sorted(folder.glob(pattern)))
    return files[0] if files else None


def _sector_source_file() -> Optional[Path]:
    all_dir = SECTORS_DIR / "All Sectors"
    if not all_dir.exists():
        return None
    return _pick_first_file(all_dir, ["*.xlsx", "*.xls", "*.csv", "*.json"])


def _nifty500_source_file() -> Optional[Path]:
    if not NIFTY500_DIR.exists():
        return None
    preferred = sorted(NIFTY500_DIR.glob("*NIFTY50*.xlsx"))
    if preferred:
        return preferred[0]
    return _pick_first_file(NIFTY500_DIR, ["*.xlsx", "*.xls", "*.csv", "*.json"])


def _build_sector_map() -> Dict[str, str]:
    mapping: Dict[str, str] = {}

    # Optional explicit mapping file (highest priority)
    mapping_file = next((p for p in SECTOR_MAPPING_FILES if p.exists()), None)
    if mapping_file:
        try:
            df = _read_table(mapping_file)
            symbol_col = _find_col(df.columns, [["symbol"], ["stock"], ["name"]])
            yahoo_col = _find_col(df.columns, [["yahoo"], ["ticker"]])
            sector_col = _find_col(df.columns, [["sector"]])
            if sector_col:
                for _, row in df.iterrows():
                    sector = str(row.get(sector_col, "")).strip()
                    if not sector:
                        continue
                    symbol = str(row.get(symbol_col, "")).strip() if symbol_col else ""
                    yahoo = str(row.get(yahoo_col, "")).strip() if yahoo_col else ""
                    if symbol:
                        mapping[symbol] = sector
                    if yahoo:
                        mapping[yahoo] = sector
        except Exception:
            pass

    if not SECTORS_DIR.exists():
        return mapping

    for sector_dir in SECTORS_DIR.iterdir():
        if not sector_dir.is_dir() or sector_dir.name == "All Sectors":
            continue
        files = list(sector_dir.glob("*Stocks*.*"))
        if not files:
            continue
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
            if symbol and symbol not in mapping:
                mapping[symbol] = sector_dir.name
            if yahoo and yahoo not in mapping:
                mapping[yahoo] = sector_dir.name
    return mapping


def load_sectors() -> List[Dict[str, Any]]:
    path = _sector_source_file()
    if not path:
        return []

    df = _read_table(path)
    sector_col = _find_col(df.columns, [["sector"], ["sector name"], ["name"]])
    rel_col = _find_col(
        df.columns,
        [["relchange", "6m"], ["excessreturn", "6m"], ["relative", "performance"]],
    )
    sector_rsi_col = _find_col(df.columns, [["rsi14", "sector"], ["rsi", "sector"]])
    index_rsi_col = _find_col(df.columns, [["rsi14", "index"], ["rsi", "index"], ["rsi", "benchmark"]])

    if not rel_col:
        sector_return = _find_col(df.columns, [["sectorreturn"], ["sector return"]])
        index_return = _find_col(df.columns, [["indexreturn"], ["index return"]])
        if sector_return and index_return:
            df["__relperf"] = _coerce_number(df[sector_return]) - _coerce_number(df[index_return])
            rel_col = "__relperf"

    sectors: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        name = str(row.get(sector_col, "")).strip() if sector_col else ""
        rel = _to_float(_coerce_number(pd.Series([row.get(rel_col)])).iloc[0]) if rel_col else None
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
    path = _nifty500_source_file()
    if not path:
        return []

    df = _read_table(path)
    sector_map = _build_sector_map()

    symbol_col = _find_col(df.columns, [["symbol"], ["stock"], ["name"]])
    yahoo_col = _find_col(df.columns, [["yahoo"], ["ticker"]])
    rel_col = _find_col(
        df.columns,
        [["relchange", "6m"], ["excessreturn", "6m"], ["relative", "performance"]],
    )
    stock_rsi_col = _find_col(df.columns, [["rsi14", "stock"], ["rsi", "stock"]])
    index_rsi_col = _find_col(
        df.columns, [["rsi14", "benchmark"], ["rsi", "benchmark"], ["rsi", "index"]]
    )

    if not rel_col:
        stock_return = _find_col(df.columns, [["stockreturn"], ["stock return"]])
        index_return = _find_col(df.columns, [["benchmarkreturn"], ["indexreturn"]])
        if stock_return and index_return:
            df["__relperf"] = _coerce_number(df[stock_return]) - _coerce_number(df[index_return])
            rel_col = "__relperf"

    stocks: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        symbol = str(row.get(symbol_col, "")).strip() if symbol_col else ""
        yahoo = str(row.get(yahoo_col, "")).strip() if yahoo_col else ""
        rel = _to_float(_coerce_number(pd.Series([row.get(rel_col)])).iloc[0]) if rel_col else None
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
        sector = sector_map.get(yahoo) or sector_map.get(symbol) or "Unmapped"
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


class SignupRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    identifier: str = Field(..., description="Username or email")
    password: str = Field(min_length=8, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int


@app.on_event("startup")
def on_startup() -> None:
    # Auto-init the SQLite database (simple migration substitute).
    init_db()


@app.post("/api/signup", status_code=201)
def signup(payload: SignupRequest, db=Depends(get_db)) -> Dict[str, Any]:
    if get_user_by_username(db, payload.username):
        raise HTTPException(status_code=400, detail="Username already exists")
    if get_user_by_email(db, payload.email):
        raise HTTPException(status_code=400, detail="Email already exists")

    password_hash = hash_password(payload.password)
    user = create_user(db, payload.username, payload.email, password_hash)
    return {"id": user.id, "username": user.username, "email": user.email}


@app.post("/api/login", response_model=TokenResponse)
def login(payload: LoginRequest, db=Depends(get_db)) -> TokenResponse:
    user = get_user_by_username_or_email(db, payload.identifier)
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    update_last_login(db, user)
    token = create_access_token({"sub": user.username})
    return TokenResponse(access_token=token, expires_in_minutes=int(os.getenv("JWT_EXPIRE_MINUTES", "60")))


@app.get("/api/dashboard")
def dashboard(current_user: User = Depends(get_current_user)) -> Dict[str, Any]:
    sectors = load_sectors()
    stocks = load_stocks()
    outperforming_sectors = sum(1 for s in sectors if s["outperforming"])
    outperforming_stocks = sum(1 for s in stocks if s["outperforming"])
    rsi_signal = "Strong" if outperforming_sectors > 0 else "Neutral"
    return {
        "message": f"Welcome {current_user.username}",
        "cards": [
            {"title": "Outperforming Sectors", "value": outperforming_sectors},
            {"title": "Outperforming Stocks", "value": outperforming_stocks},
            {"title": "RSI Signal", "value": rsi_signal},
        ],
        "totals": {
            "sectors": len(sectors),
            "stocks": len(stocks),
        },
    }


@app.get("/api/stocks")
def stocks(current_user: User = Depends(get_current_user)) -> Dict[str, Any]:
    return {"stocks": load_stocks()}


@app.get("/api/sectors")
def sectors(current_user: User = Depends(get_current_user)) -> Dict[str, Any]:
    return {"sectors": load_sectors()}


@app.get("/api/metadata")
def metadata() -> Dict[str, Any]:
    if METADATA_PATH.exists():
        try:
            data = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
            return data
        except Exception:
            pass
    return {"last_updated_utc": datetime.now(timezone.utc).isoformat()}


# Serve static frontend
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

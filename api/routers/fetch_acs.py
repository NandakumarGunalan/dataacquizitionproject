import os
import json
import time
import logging
import asyncio
import requests
import pandas as pd
from functools import reduce
from datetime import datetime, timezone
from typing import List, Dict, Tuple
from fastapi import APIRouter


router = APIRouter(prefix="/fetch_acs", tags=["fetch_acs"])


def get_ACS_year():
    return datetime.now().year - 2


ACS_YEAR = get_ACS_year()
BASE = f"https://api.census.gov/data/{ACS_YEAR}/acs/acs5/subject"
UA = "USF-MSDS692-DA/1.0 (student project)"
FILENAME = f"data_clean/acs_state_sdoH.csv"

# Create folders raw data
os.makedirs("data_raw/acs", exist_ok=True)

# Variables of interest
TABLES: Dict[str, Tuple[str, List[str]]] = {
    "%_65_plus": ("S0101", ["S0101_C02_001E"]),
    "median_income": ("S1901", ["S1901_C01_012E"]),
    "poverty_rate": ("S1701", ["S1701_C03_001E"]),
    "uninsured_rate": ("S2701", ["S2701_C05_001E"]),
    "%_hs_or_less": ("S1501", ["S1501_C02_015E"]),
}

# Mapping from variable IDs to readable names
VARNAME_MAP = {
    "S0101_C02_001E": "%_65_plus",
    "S1901_C01_012E": "median_income",
    "S1701_C03_001E": "poverty_rate",
    "S2701_C05_001E": "uninsured_rate",
    "S1501_C02_015E": "%_hs_or_less",
}


def _backoff(i):
    """Exponential backoff for retries"""
    time.sleep(min(2**i, 30))


def _get(params, attempts=6):
    """Make GET request with retries for transient errors"""
    hdr = {"User-Agent": UA}
    for i in range(attempts):
        try:
            r = requests.get(BASE, params=params, headers=hdr, timeout=30)
            if r.status_code in (429, 500, 502, 503, 504):
                _backoff(i)
                continue
            r.raise_for_status()
            return r
        except requests.RequestException:
            _backoff(i)

    r = requests.get(BASE, params=params, headers=hdr, timeout=45)
    r.raise_for_status()
    return r


async def fetch_table(code: str, vars_: List[str]) -> pd.DataFrame:
    """Fetch a single ACS table and return as DataFrame"""
    params = {"get": ",".join(["NAME"] + vars_), "for": "state:*"}
    r = _get(params)
    payload = r.json()
    header, *rows = payload
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    # Save raw JSON snapshot
    with open(f"data_raw/acs/{ACS_YEAR}_{code}_{ts}.json", "w") as f:
        json.dump(payload, f)
    # Convert to DataFrame
    df = pd.DataFrame(rows, columns=header)
    for v in vars_:
        df[v] = pd.to_numeric(df[v], errors="coerce")
    return df[["NAME", "state"] + vars_]


@router.put("/")
async def fetch_acs():
    # Collect frames for each table and merge
    task = [fetch_table(code, vars_) for _, (code, vars_) in TABLES.items()]
    frames = await asyncio.gather(*task)

    # Merge all frames on state
    merged = reduce(lambda a, b: pd.merge(a, b, on=["NAME", "state"]), frames)

    # Clean up column names and state codes
    merged = merged.rename(columns=VARNAME_MAP).rename(
        columns={"NAME": "state_name", "state": "state_fips"}
    )
    merged["state_fips"] = merged["state_fips"].astype(str).str.zfill(2)
    merged = merged.sort_values("state_name")

    # Save final clean CSV
    merged.to_csv(FILENAME, index=False)
    logging.info(
        "Wrote %s (%d rows, %d cols)",
        FILENAME,
        *merged.shape,
    )

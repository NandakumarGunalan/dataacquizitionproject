import re
import pandas as pd
import logging
from fastapi import APIRouter
from playwright.async_api import async_playwright

router = APIRouter(prefix="/fetch_cdc", tags=["fetch_cdc"])
FILE_PATH = "data_raw/cdc_healthy_aging.csv"


# ---- Helpers ----
def pick(cols_map, *names):
    for n in names:
        if n in cols_map:
            return cols_map[n]
    return None


def prefer_value_type(s: pd.Series) -> pd.Series:
    """
    Rank Data_Value_Type to prefer age-adjusted, then crude, then anything else.
    Returns a series of ranks (lower is better).
    """
    x = s.astype(str).str.lower()
    rank = pd.Series(3, index=s.index)  # default worst
    rank[x.str.contains("age", na=False)] = 1
    rank[x.str.contains("crude", na=False)] = 2
    return rank


def latest_per_state(df, stname_col, year_col, vtype_col):
    """
    From rows already filtered to a measure, keep the single best row per state:
    - latest year
    - if tie: best Data_Value_Type (age-adjusted > crude > other)
    """
    df = df.copy()
    if year_col in df.columns:
        df["_year"] = pd.to_numeric(df[year_col], errors="coerce")
    else:
        df["_year"] = pd.NA
    if vtype_col in df.columns:
        df["_vtype_rank"] = prefer_value_type(df[vtype_col])
    else:
        df["_vtype_rank"] = 3

    df = df.sort_values(
        [stname_col, "_year", "_vtype_rank"], ascending=[True, True, True]
    )
    # keep the last row per state (latest year; among ties, best vtype due to ordering)
    keep = (
        df.groupby(stname_col, as_index=False)
        .tail(1)
        .drop(columns=["_year", "_vtype_rank"])
    )
    return keep


@router.put("/fetch_data")
async def fetch_data():
    url = "https://data.cdc.gov/Healthy-Aging/Alzheimer-s-Disease-and-Healthy-Aging-Data/hfr9-rurv/"
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        context = await browser.new_context(accept_downloads=True)
        page = await context.new_page()
        await page.goto(url)
        await page.locator(".export-button").click()
        async with page.expect_download() as download_info:
            await page.get_by_test_id("export-download-button").click()
        download = await download_info.value
        await download.save_as(FILE_PATH)
        await context.close()
        await browser.close()


@router.put("/")
async def fetch_cdc():
    await fetch_data()
    df = pd.read_csv(FILE_PATH, low_memory=False)
    cols_map = {c.lower().strip(): c for c in df.columns}

    year_col = pick(
        cols_map, "year", "yearstart", "year_end", "yearend"
    )  # YearStart present
    stname_col = pick(
        cols_map, "state", "locationdesc", "location name", "locationname"
    )
    stabbr_col = pick(cols_map, "stateabbr", "locationabbr", "location abbr")
    ques_col = pick(
        cols_map, "indicator", "question", "short_question_text", "topic", "class"
    )
    topic_col = pick(cols_map, "topic")
    class_col = pick(cols_map, "class")
    vtype_col = pick(cols_map, "data_value_type", "data value type")
    val_col = pick(cols_map, "data_value", "datavalue", "data value")
    strat_col = pick(cols_map, "stratification1")
    stratcat = pick(cols_map, "stratificationcategory1")

    need = [year_col, stname_col, stabbr_col, ques_col, val_col]
    if any(x is None for x in need):
        return {"error": "missing required columns", "have_columns": list(df.columns)}

    # Keep states only (two-letter abbr)
    mask_state = (
        df[stabbr_col]
        .astype(str)
        .str.fullmatch(r"[A-Za-z]{2}", case=False)
        .fillna(False)
    )
    df = df.loc[mask_state].copy()

    # Prefer Overall if stratifications exist
    if strat_col in df.columns and stratcat in df.columns:
        m = df[strat_col].astype(str).str.lower().isin(["overall", "total", "all"])
        if m.any():
            df = df.loc[m].copy()

    # Question + Topic + Class
    text = df[ques_col].astype(str).str.lower()
    if topic_col:
        text = text + " | " + df[topic_col].astype(str).str.lower()
    if class_col:
        text = text + " | " + df[class_col].astype(str).str.lower()

    # Numeric conversions
    if year_col:
        df[year_col] = pd.to_numeric(df[year_col], errors="coerce")
    df[val_col] = pd.to_numeric(df[val_col], errors="coerce")

    # We search the combined text to catch phrasing variants.
    patterns = {
        # SCD prevalence among adults >= 45 (or similar)
        "scd_prevalence": r"(subjective\s+cognitive\s+decline|scd)|(memory\s+loss|confusion)\s+(more\s+often|in\s+the\s+past|worsen)",
        # SCD interferes with daily activities
        "scd_interfered": r"(scd|subjective\s+cognitive\s+decline).*(interfer|impact|limit|affect).*(daily|activities|function)",
        # Unpaid caregiving prevalence
        "caregiver_prevalence": r"\bcaregiv(er|ing)\b.*(past|last)?\s*\d{0,2}\s*(days|weeks|months|year)?|\bprovided\s+care\b|\bunpaid\s+care\b",
        # Caregiver hours (any measure referencing hours)
        "caregiver_hours": r"\bcaregiv(er|ing).*(hour|hrs)|\bhours\s+of\s+care\b",
        # Could not see a doctor because of cost
        "no_doctor_due_to_cost": r"(could\s*not|couldn[’']?t|unable\s+to)\s+see\s+a\s+doctor.*cost|cost.*(prevent|kept).*(doctor|visit)",
        # Has personal doctor or provider
        "has_personal_doctor": r"(has|have)\s+(a\s+)?(personal\s+doctor|health\s+care\s+provider)|one\s+person\s+they\s+think\s+of\s+as\s+their\s+personal\s+doctor",
    }

    # Extract latest value per state for each measure
    out_frames = []
    for col_name, rx in patterns.items():
        sel = text.str.contains(rx, na=False, flags=re.I)
        sub = df.loc[
            sel,
            (
                [stname_col, stabbr_col, year_col, val_col, vtype_col]
                if vtype_col
                else [stname_col, stabbr_col, year_col, val_col]
            ),
        ].copy()
        if sub.empty:
            # create empty frame with expected columns so merge doesn't fail
            cols = ["state_name", "state_abbr", "year", col_name]
            out_frames.append(pd.DataFrame(columns=cols))
            continue

        # Rename to standard
        rename_map = {
            stname_col: "state_name",
            stabbr_col: "state_abbr",
            year_col: "year",
            val_col: col_name,
        }
        if vtype_col:
            rename_map[vtype_col] = "data_value_type"
        sub = sub.rename(columns=rename_map)

        # Keep one per state: latest year; within year, prefer Age-adjusted > Crude > other
        sub = latest_per_state(
            sub,
            "state_name",
            "year",
            "data_value_type" if "data_value_type" in sub.columns else None,
        )
        out_frames.append(sub[["state_name", "state_abbr", "year", col_name]])

    from functools import reduce

    wide = reduce(
        lambda a, b: pd.merge(
            a, b, on=["state_name", "state_abbr", "year"], how="outer"
        ),
        out_frames,
    )

    # If any states have multiple rows with different years (across measures), keep the most recent per state
    if "year" in wide.columns:
        wide["_yn"] = pd.to_numeric(wide["year"], errors="coerce")
        wide = (
            wide.sort_values(["state_name", "_yn"])
            .groupby("state_name", as_index=False)
            .tail(1)
        )
        wide = wide.drop(columns=["_yn"])
    wide = wide.sort_values("state_name").reset_index(drop=True)
    wide.to_csv("data_clean/cdc_state_latest.csv", index=False)
    logging.info(
        f"Wrote ({len(wide)} rows, {len(wide.columns)} cols) to data_clean/cdc_state_latest.csv"
    )

from fastapi import APIRouter
import pandas as pd
import logging

CDC_PATH = "data_clean/cdc_state_latest.csv"
ACS_PATH = "data_clean/acs_state_sdoH.csv"
ALZ_PATH = "data_clean/alz_program_access.csv"
OUT_PATH = "data_clean/alz_state_master.csv"
COVERAGE = "data_clean/_column_coverage.csv"

router = APIRouter(prefix="/merge_dataset", tags=["merge_dataset"])


# Helper function to standardize state names
def norm_state(s: pd.Series) -> pd.Series:
    x = s.astype(str).str.strip()
    x = x.str.replace(r"\.", "", regex=True)
    x = x.str.replace(r"\s+", " ", regex=True)
    x = x.str.replace(
        r"\bD(istrict)?\s*of\s*C(olumbia)?\b",
        "District of Columbia",
        regex=True,
        case=False,
    )
    return x


@router.put("/")
async def write_merged():
    # Load datasets
    # predictors (income, poverty, etc.)
    acs = pd.read_csv(ACS_PATH)
    # Alzheimer’s program availability
    alz = pd.read_csv(ALZ_PATH)
    # health outcomes from CDC
    cdc = pd.read_csv(CDC_PATH)

    # Normalize state names so they line up across files
    acs["state_name"] = norm_state(acs["state_name"])
    alz["state_name"] = norm_state(alz["state_name"])
    if "state_name" in cdc.columns:
        cdc["state_name"] = norm_state(cdc["state_name"])
    elif "state" in cdc.columns:  # if CDC uses "state" instead of "state_name"
        cdc["state_name"] = norm_state(cdc["state"])
    else:
        return {"error": "CDC file missing state_name/state column."}

    # Build common join keys
    acs_keys = acs[["state_name", "state_fips"]].copy()

    # Join Alzheimer’s data (ALZ) to ACS states
    alz_merged = acs_keys.merge(alz, on="state_name", how="left", validate="one_to_one")

    # Drop duplicates from CDC before joining
    drop_cols = [
        c for c in ["state", "state_name", "state_abbr", "year"] if c in cdc.columns
    ]
    cdc_outcomes = cdc.drop(columns=drop_cols, errors="ignore")

    cdc_merged = acs_keys.merge(
        pd.concat([cdc[["state_name"]], cdc_outcomes], axis=1),
        on="state_name",
        how="left",
        validate="one_to_one",
    )

    #  Final combined dataset
    # predictors (ACS) + access (ALZ) + outcomes (CDC)

    m = acs.merge(
        alz_merged.drop(columns=["state_fips"]), on="state_name", how="left"
    ).merge(cdc_merged.drop(columns=["state_fips"]), on="state_name", how="left")

    # Step 5: Reorder columns for readability

    first = ["state_name", "state_fips"]
    predictors = [
        "%_65_plus",
        "median_income",
        "poverty_rate",
        "uninsured_rate",
        "%_hs_or_less",
    ]
    access = [
        "support_groups_count",
        "education_count",
        "total_programs",
        "has_programs",
    ]
    # outcomes = all remaining columns not in the lists above
    outcomes = [
        c
        for c in m.columns
        if c not in first + predictors + access
        and c not in ("state", "year", "state_abbr", "chapter_url", "pages_crawled")
    ]
    ordered = [c for c in first + predictors + access + outcomes if c in m.columns]
    m = m[ordered].sort_values("state_name").reset_index(drop=True)

    #  Write outputs
    m.to_csv(OUT_PATH, index=False)
    logging.info(f"Wrote {OUT_PATH} ({m.shape[0]} rows, {m.shape[1]} cols)")

    cov = (m.notna().mean() * 100).round(1).rename("percent_non_null").to_frame()
    cov.to_csv(COVERAGE)
    logging.info(f"Wrote {COVERAGE}\n", cov.head(12))
    return {"message": "Successfully merged clean data"}

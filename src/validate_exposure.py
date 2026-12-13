"""
Step 3: Validate an exposure file against our data standard.

Two severities, like a real CAT team would use:
  * CRITICAL - the record cannot be modeled as-is (bad location, bad value,
    duplicate ID). It is excluded from the clean file and sent back to the
    business unit to fix.
  * WARNING  - the record can be modeled with a conservative default (unknown
    construction/occupancy code, implausible year built). It stays in the
    clean file with the field set to "unknown", and the fix is logged.

Usage:
    python src/validate_exposure.py --in data/raw_portfolio.csv --outdir output
Outputs:
    output/clean_portfolio.csv       records fit to model
    output/flagged_records.csv       every record with at least one issue
    output/data_quality_report.csv   one row per check: count, % of TIV, action
"""
import argparse
import os

import numpy as np
import pandas as pd

from config import (
    CONSTRUCTION_CODES, MAX_RESIDENTIAL_TIV, MAX_SINGLE_LOCATION_TIV, MAX_YEAR_BUILT, MIN_YEAR_BUILT,
    OCCUPANCY_CODES, STATE_BBOX, UNKNOWN_CONSTRUCTION, UNKNOWN_OCCUPANCY,
)

# check name -> (severity, plain-English description, action taken)
CHECKS = {
    "missing_coordinates": ("CRITICAL", "Latitude or longitude is blank", "Excluded; return to submitter"),
    "coords_outside_state": ("CRITICAL", "Point falls outside its state (swap, sign flip or 0,0)", "Excluded; return to submitter"),
    "nonpositive_building_tiv": ("CRITICAL", "Building TIV is zero, negative or blank", "Excluded; return to submitter"),
    "building_tiv_too_large": ("CRITICAL", f"Building TIV above ${MAX_SINGLE_LOCATION_TIV:,.0f} "
                               f"(${MAX_RESIDENTIAL_TIV:,.0f} for homes); likely typo", "Excluded; confirm value"),
    "duplicate_locnumber": ("CRITICAL", "LocNumber appears more than once", "Kept first; extra copies excluded"),
    "invalid_construction_code": ("WARNING", "Construction code not in standard list", "Set to Unknown (5000)"),
    "invalid_occupancy_code": ("WARNING", "Occupancy code not in standard list", "Set to Unknown (1000)"),
    "implausible_year_built": ("WARNING", f"Year built outside {MIN_YEAR_BUILT}-{MAX_YEAR_BUILT}", "Set to blank (unknown)"),
}


def run_checks(df: pd.DataFrame) -> pd.DataFrame:
    """Return a True/False column per check (True = problem found)."""
    flags = pd.DataFrame(index=df.index)

    lat, lon = df["Latitude"], df["Longitude"]
    flags["missing_coordinates"] = lat.isna() | lon.isna()

    def outside_state(row):
        if pd.isna(row["Latitude"]) or pd.isna(row["Longitude"]):
            return False  # already caught by missing_coordinates
        box = STATE_BBOX.get(row["AreaCode"])
        if box is None:
            return True
        lat_min, lat_max, lon_min, lon_max = box
        return not (lat_min <= row["Latitude"] <= lat_max and lon_min <= row["Longitude"] <= lon_max)

    flags["coords_outside_state"] = df.apply(outside_state, axis=1)

    tiv = pd.to_numeric(df["BuildingTIV"], errors="coerce")
    flags["nonpositive_building_tiv"] = tiv.isna() | (tiv <= 0)
    # Typos with extra zeros: a hard cap for everything, and a lower cap for homes.
    is_residential = df["OccupancyCode"] == 1050
    flags["building_tiv_too_large"] = (tiv > MAX_SINGLE_LOCATION_TIV) | (
        is_residential & (tiv > MAX_RESIDENTIAL_TIV))

    # keep="first" means the first copy passes and later copies are flagged
    flags["duplicate_locnumber"] = df["LocNumber"].duplicated(keep="first")

    flags["invalid_construction_code"] = ~df["ConstructionCode"].isin(CONSTRUCTION_CODES.keys())
    flags["invalid_occupancy_code"] = ~df["OccupancyCode"].isin(OCCUPANCY_CODES.keys())

    yb = pd.to_numeric(df["YearBuilt"], errors="coerce")
    flags["implausible_year_built"] = yb.notna() & ((yb < MIN_YEAR_BUILT) | (yb > MAX_YEAR_BUILT))
    return flags


def build_report(df: pd.DataFrame, flags: pd.DataFrame) -> pd.DataFrame:
    """One row per check with counts and share of total insured value."""
    # Records whose TIV itself is bad (zero, negative, typo) can't be trusted
    # for a "% of value" figure, so they are left out of the total and their
    # own checks show a blank share.
    value_checks = ["nonpositive_building_tiv", "building_tiv_too_large"]
    bad_value = flags[value_checks].any(axis=1)
    tiv = pd.to_numeric(df["BuildingTIV"], errors="coerce").where(~bad_value, 0).fillna(0)
    total_tiv = tiv.sum()
    rows = []
    for check, (severity, desc, action) in CHECKS.items():
        hit = flags[check]
        pct_tiv = (None if check in value_checks
                   else round(100 * tiv[hit].sum() / total_tiv, 2) if total_tiv else 0.0)
        rows.append({
            "check": check,
            "severity": severity,
            "description": desc,
            "records_flagged": int(hit.sum()),
            "pct_of_records": round(100 * hit.mean(), 2),
            "pct_of_building_tiv": pct_tiv,
            "action": action,
        })
    return pd.DataFrame(rows)


def clean(df: pd.DataFrame, flags: pd.DataFrame) -> pd.DataFrame:
    """Drop CRITICAL records and default WARNING fields to 'unknown'."""
    critical = [c for c, (sev, _, _) in CHECKS.items() if sev == "CRITICAL"]
    keep = ~flags[critical].any(axis=1)
    out = df[keep].copy()
    f = flags[keep]
    out.loc[f["invalid_construction_code"], "ConstructionCode"] = UNKNOWN_CONSTRUCTION
    out.loc[f["invalid_occupancy_code"], "OccupancyCode"] = UNKNOWN_OCCUPANCY
    out.loc[f["implausible_year_built"], "YearBuilt"] = np.nan
    return out.drop(columns=["_injected_error"], errors="ignore")


def score_against_answer_key(df: pd.DataFrame, flags: pd.DataFrame) -> None:
    """If the file came from make_portfolio.py, report how many errors we caught."""
    if "_injected_error" not in df.columns:
        return
    err = df["_injected_error"].fillna("")

    # Duplicates are scored by ID: a pair is caught if the ID was flagged.
    # (The validator cannot know which copy is the "original".)
    dup_ids = set(df.loc[err == "duplicate", "LocNumber"])
    flagged_dup_ids = set(df.loc[flags["duplicate_locnumber"], "LocNumber"])
    dup_caught = len(dup_ids & flagged_dup_ids)

    # Everything else is scored row by row, ignoring rows that share a duplicated ID.
    other = ~df["LocNumber"].isin(dup_ids)
    row_flagged = flags.drop(columns="duplicate_locnumber").any(axis=1)
    injected = other & (err != "")
    caught = (injected & row_flagged).sum()
    false_alarms = (other & (err == "") & row_flagged).sum()

    print(f"\nAnswer-key check: caught {caught} of {injected.sum()} injected record errors "
          f"and {dup_caught} of {len(dup_ids)} duplicate IDs; {false_alarms} clean records flagged.")
    missed = err[injected & ~row_flagged].value_counts()
    if len(missed):
        print("Missed error types:\n" + missed.to_string())


def main():
    parser = argparse.ArgumentParser(description="Validate an exposure file.")
    parser.add_argument("--in", dest="inp", default="data/raw_portfolio.csv")
    parser.add_argument("--outdir", default="output")
    args = parser.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    df = pd.read_csv(args.inp, dtype={"CountyFIPS": str})
    flags = run_checks(df)
    report = build_report(df, flags)
    clean_df = clean(df, flags)

    flagged = df[flags.any(axis=1)].copy()
    flagged["issues"] = flags[flags.any(axis=1)].apply(
        lambda r: "; ".join(c for c in flags.columns if r[c]), axis=1
    )

    report.to_csv(os.path.join(args.outdir, "data_quality_report.csv"), index=False)
    flagged.drop(columns=["_injected_error"], errors="ignore").to_csv(
        os.path.join(args.outdir, "flagged_records.csv"), index=False)
    clean_df.to_csv(os.path.join(args.outdir, "clean_portfolio.csv"), index=False)

    print(report[["check", "severity", "records_flagged", "pct_of_records", "pct_of_building_tiv"]]
          .to_string(index=False))
    print(f"\nInput records: {len(df):,} | Clean records: {len(clean_df):,} | "
          f"Excluded: {len(df) - len(clean_df):,}")
    score_against_answer_key(df, flags)


if __name__ == "__main__":
    main()

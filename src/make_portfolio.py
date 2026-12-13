"""
Step 1-2: Build a mock property portfolio in OED-style columns, then inject
realistic data errors so the validation step has something to catch.

Usage:
    python src/make_portfolio.py --n 5000 --out data/raw_portfolio.csv
"""
import argparse

import numpy as np
import pandas as pd

from config import COUNTIES, STATE_BBOX


def build_clean_portfolio(n: int, rng: np.random.Generator) -> pd.DataFrame:
    """Generate n plausible, error-free locations."""
    counties = pd.DataFrame(
        COUNTIES, columns=["CountyFIPS", "CountyName", "AreaCode", "lat0", "lon0", "share"]
    )
    weights = counties["share"] / counties["share"].sum()
    idx = rng.choice(len(counties), size=n, p=weights)
    df = counties.iloc[idx].reset_index(drop=True)

    # Scatter points around each county centroid (about +/- 12 km).
    df["Latitude"] = (df["lat0"] + rng.normal(0, 0.07, n)).round(5)
    df["Longitude"] = (df["lon0"] + rng.normal(0, 0.07, n)).round(5)
    # Keep clean points inside their state's box (e.g. Cameron County, TX sits
    # right on the Mexico border), so only injected errors fail the check.
    for st, (la0, la1, lo0, lo1) in STATE_BBOX.items():
        m = df["AreaCode"] == st
        df.loc[m, "Latitude"] = df.loc[m, "Latitude"].clip(la0 + 0.05, la1 - 0.05)
        df.loc[m, "Longitude"] = df.loc[m, "Longitude"].clip(lo0 + 0.05, lo1 - 0.05)

    # Occupancy: mostly residential, some commercial and industrial.
    occ = [1050, 1100, 1150]
    df["OccupancyCode"] = rng.choice(occ, size=n, p=[0.70, 0.25, 0.05])

    # Construction mix differs by occupancy.
    res_con = rng.choice([5050, 5100, 5150], size=n, p=[0.45, 0.45, 0.10])
    com_con = rng.choice([5100, 5150, 5200], size=n, p=[0.30, 0.45, 0.25])
    df["ConstructionCode"] = np.where(df["OccupancyCode"] == 1050, res_con, com_con)

    df["YearBuilt"] = rng.integers(1950, 2025, n)
    df["NumberOfStoreys"] = np.where(
        df["OccupancyCode"] == 1050, rng.integers(1, 3, n), rng.integers(1, 15, n)
    )

    # Building value: log-normal, much larger for commercial/industrial.
    res_tiv = rng.lognormal(mean=np.log(450_000), sigma=0.5, size=n)
    com_tiv = rng.lognormal(mean=np.log(4_000_000), sigma=0.9, size=n)
    df["BuildingTIV"] = np.where(df["OccupancyCode"] == 1050, res_tiv, com_tiv).round(-3)
    df["ContentsTIV"] = (df["BuildingTIV"] * rng.uniform(0.2, 0.6, n)).round(-3)
    df["BITIV"] = np.where(
        df["OccupancyCode"] == 1050, 0, (df["BuildingTIV"] * rng.uniform(0.05, 0.2, n)).round(-3)
    )

    df["PortNumber"] = "PORT1"
    df["AccNumber"] = ["ACC" + str(i // 5).zfill(5) for i in range(n)]
    df["LocNumber"] = ["LOC" + str(i).zfill(6) for i in range(n)]
    df["CountryCode"] = "US"
    df["LocCurrency"] = "USD"

    cols = [
        "PortNumber", "AccNumber", "LocNumber", "CountryCode", "AreaCode",
        "CountyFIPS", "CountyName", "Latitude", "Longitude",
        "OccupancyCode", "ConstructionCode", "YearBuilt", "NumberOfStoreys",
        "BuildingTIV", "ContentsTIV", "BITIV", "LocCurrency",
    ]
    return df[cols]


def inject_errors(df: pd.DataFrame, rng: np.random.Generator, rate: float = 0.05) -> pd.DataFrame:
    """
    Corrupt about `rate` of rows with the kinds of mistakes real submissions
    contain. Returns a copy with an `_injected_error` column (answer key) that
    the validation script never reads; it is only used to score the validator.
    """
    df = df.copy()
    df["_injected_error"] = ""
    n_bad = int(len(df) * rate)
    bad_rows = rng.choice(df.index, size=n_bad, replace=False)

    error_types = [
        "missing_coords", "lon_sign_flip", "lat_lon_swapped", "zero_coords",
        "zero_tiv", "negative_tiv", "tiv_typo", "bad_construction",
        "bad_occupancy", "bad_year",
    ]
    for row, err in zip(bad_rows, rng.choice(error_types, size=n_bad)):
        if err == "missing_coords":
            df.loc[row, ["Latitude", "Longitude"]] = np.nan
        elif err == "lon_sign_flip":
            df.loc[row, "Longitude"] = abs(df.loc[row, "Longitude"])
        elif err == "lat_lon_swapped":
            lat, lon = df.loc[row, "Latitude"], df.loc[row, "Longitude"]
            df.loc[row, "Latitude"], df.loc[row, "Longitude"] = lon, lat
        elif err == "zero_coords":
            df.loc[row, ["Latitude", "Longitude"]] = 0.0
        elif err == "zero_tiv":
            df.loc[row, "BuildingTIV"] = 0
        elif err == "negative_tiv":
            df.loc[row, "BuildingTIV"] = -abs(df.loc[row, "BuildingTIV"])
        elif err == "tiv_typo":
            df.loc[row, "BuildingTIV"] = df.loc[row, "BuildingTIV"] * 1000
        elif err == "bad_construction":
            df.loc[row, "ConstructionCode"] = rng.choice([999, 1234, 0])
        elif err == "bad_occupancy":
            df.loc[row, "OccupancyCode"] = rng.choice([9, 2000, 0])
        elif err == "bad_year":
            df.loc[row, "YearBuilt"] = rng.choice([0, 19985, 2099])
        df.loc[row, "_injected_error"] = err

    # Duplicate location IDs: copy ~0.5% of rows onto the end.
    n_dup = max(1, int(len(df) * 0.005))
    dups = df.sample(n_dup, random_state=int(rng.integers(1_000_000))).copy()
    dups["_injected_error"] = "duplicate"
    df = pd.concat([df, dups], ignore_index=True)

    # Shuffle so errors are not grouped at the end.
    return df.sample(frac=1, random_state=int(rng.integers(1_000_000))).reset_index(drop=True)


def main():
    parser = argparse.ArgumentParser(description="Build a mock exposure portfolio.")
    parser.add_argument("--n", type=int, default=5000, help="number of locations")
    parser.add_argument("--error-rate", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default="data/raw_portfolio.csv")
    args = parser.parse_args()

    rng = np.random.default_rng(args.seed)
    df = inject_errors(build_clean_portfolio(args.n, rng), rng, args.error_rate)
    df.to_csv(args.out, index=False)

    print(f"Wrote {len(df):,} rows to {args.out}")
    print("Injected errors (answer key):")
    print(df["_injected_error"].replace("", "none").value_counts().to_string())


if __name__ == "__main__":
    main()

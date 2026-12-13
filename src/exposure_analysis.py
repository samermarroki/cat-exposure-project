"""
Steps 5-7: Measure the clean portfolio's hurricane exposure.

For each location:
  * hurricane_hits   = how many distinct hurricanes (64+ kt) since 1950
                       passed within HIT_RADIUS_KM
  * annual_hit_rate  = hits / number of years in the record
  * max_wind_kt      = strongest wind of any hurricane passing within the radius

Then roll up by county, join FEMA National Risk Index (NRI) hurricane
scores, and rank where the portfolio's value is concentrated.

Usage:
    python src/exposure_analysis.py --portfolio output/clean_portfolio.csv \
        --hurdat data/hurdat2.txt --nri data/NRI_Table_Counties.csv --outdir output
"""
import argparse
import json
import os

import numpy as np
import pandas as pd

from config import HIT_RADIUS_KM, HURDAT_START_YEAR, HURRICANE_MIN_WIND_KT
from hurdat2 import interpolate_tracks, read_hurdat2

EARTH_RADIUS_KM = 6371.0

# NRI county table columns we try to use. Names can change between NRI
# releases; check the data dictionary that comes with the download.
NRI_COLUMNS = {
    "STCOFIPS": "CountyFIPS",
    "HRCN_RISKS": "nri_hurricane_risk_score",
    "HRCN_RISKR": "nri_hurricane_risk_rating",
    "HRCN_EALT": "nri_hurricane_eal_total_usd",
    "HRCN_EALB": "nri_hurricane_eal_building_usd",
    "HRCN_EXPB": "nri_hurricane_exposure_building_usd",
}


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance; inputs in degrees, broadcasts like numpy."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def hurricane_hits(locs: pd.DataFrame, tracks: pd.DataFrame, radius_km: float):
    """Count distinct storms passing within radius_km of each location."""
    lat = locs["Latitude"].to_numpy()[:, None]
    lon = locs["Longitude"].to_numpy()[:, None]
    hits = np.zeros(len(locs), dtype=int)
    max_wind = np.zeros(len(locs))

    # Only keep track points near the portfolio (speeds things up a lot).
    pad = radius_km / 100 + 0.5  # degrees, generous
    near = tracks[
        tracks["lat"].between(locs["Latitude"].min() - pad, locs["Latitude"].max() + pad)
        & tracks["lon"].between(locs["Longitude"].min() - pad, locs["Longitude"].max() + pad)
    ]
    for _, storm in near.groupby("storm_id"):
        d = haversine_km(lat, lon, storm["lat"].to_numpy()[None, :], storm["lon"].to_numpy()[None, :])
        within = d <= radius_km                     # locations x track points
        hit = within.any(axis=1)
        hits += hit
        wind = np.where(within, storm["max_wind_kt"].to_numpy()[None, :], 0).max(axis=1)
        max_wind = np.maximum(max_wind, wind)
    return hits, max_wind


def load_nri(path: str) -> pd.DataFrame:
    nri = pd.read_csv(path, dtype={"STCOFIPS": str})
    available = {k: v for k, v in NRI_COLUMNS.items() if k in nri.columns}
    missing = set(NRI_COLUMNS) - set(available)
    if missing:
        print(f"Note: NRI file has no column(s) {sorted(missing)}; skipping them.")
    nri = nri[list(available)].rename(columns=available)
    nri["CountyFIPS"] = nri["CountyFIPS"].str.zfill(5)
    if {"nri_hurricane_eal_building_usd", "nri_hurricane_exposure_building_usd"} <= set(nri.columns):
        # FEMA's expected annual building loss as a share of building value.
        nri["nri_building_loss_rate"] = (
            nri["nri_hurricane_eal_building_usd"] / nri["nri_hurricane_exposure_building_usd"]
        )
    return nri


def main():
    parser = argparse.ArgumentParser(description="Hurricane exposure analysis.")
    parser.add_argument("--portfolio", default="output/clean_portfolio.csv")
    parser.add_argument("--hurdat", default="data/hurdat2.txt")
    parser.add_argument("--nri", default="data/NRI_Table_Counties.csv")
    parser.add_argument("--outdir", default="output")
    args = parser.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    locs = pd.read_csv(args.portfolio, dtype={"CountyFIPS": str})
    locs["TotalTIV"] = locs[["BuildingTIV", "ContentsTIV", "BITIV"]].sum(axis=1)

    # --- Hazard -----------------------------------------------------------
    tracks = read_hurdat2(args.hurdat)
    tracks = tracks[tracks["year"] >= HURDAT_START_YEAR]
    last_year = int(tracks["year"].max())
    n_years = last_year - HURDAT_START_YEAR + 1
    hourly = interpolate_tracks(tracks)
    hourly = hourly[hourly["max_wind_kt"] >= HURRICANE_MIN_WIND_KT]

    locs["hurricane_hits"], locs["max_wind_kt"] = hurricane_hits(locs, hourly, HIT_RADIUS_KM)
    locs["annual_hit_rate"] = locs["hurricane_hits"] / n_years

    # --- County rollup ----------------------------------------------------
    total_tiv = locs["TotalTIV"].sum()
    county = (
        locs.assign(
            exposed_tiv=np.where(locs["hurricane_hits"] > 0, locs["TotalTIV"], 0),
            tiv_x_rate=locs["TotalTIV"] * locs["annual_hit_rate"],
        )
        .groupby(["CountyFIPS", "CountyName", "AreaCode"], as_index=False)
        .agg(locations=("LocNumber", "count"),
             building_tiv=("BuildingTIV", "sum"),
             total_tiv=("TotalTIV", "sum"),
             exposed_tiv=("exposed_tiv", "sum"),
             tiv_x_rate=("tiv_x_rate", "sum"),
             max_wind_kt=("max_wind_kt", "max"))
    )
    county["pct_of_portfolio_tiv"] = 100 * county["total_tiv"] / total_tiv
    # TIV-weighted hurricane hits per year for the county
    county["annual_hit_rate"] = county["tiv_x_rate"] / county["total_tiv"]
    county["hits_per_decade"] = 10 * county["annual_hit_rate"]
    # Share of "value x frequency": where value AND hurricane frequency overlap.
    # A county can be big by value but small here, or the reverse.
    county["pct_of_risk_weighted_tiv"] = 100 * county["tiv_x_rate"] / county["tiv_x_rate"].sum()

    if args.nri and os.path.exists(args.nri):
        county = county.merge(load_nri(args.nri), on="CountyFIPS", how="left")
        if "nri_building_loss_rate" in county.columns:
            # Rough benchmark: apply FEMA's county-wide loss rate to our
            # building values. Not a cat model result - a sense check.
            county["benchmark_building_aal_usd"] = county["building_tiv"] * county["nri_building_loss_rate"]
    else:
        print("No NRI file found; skipping the FEMA join.")

    county = county.sort_values("total_tiv", ascending=False)

    # --- Headline numbers -------------------------------------------------
    top3 = county.head(3)
    summary = {
        "hurdat_years": f"{HURDAT_START_YEAR}-{last_year}",
        "hit_radius_km": HIT_RADIUS_KM,
        "locations": int(len(locs)),
        "total_tiv_usd": float(total_tiv),
        "pct_tiv_hit_at_least_once": round(100 * locs.loc[locs["hurricane_hits"] > 0, "TotalTIV"].sum() / total_tiv, 1),
        "pct_tiv_hit_3_plus_times": round(100 * locs.loc[locs["hurricane_hits"] >= 3, "TotalTIV"].sum() / total_tiv, 1),
        "top3_counties_by_tiv": top3["CountyName"].tolist(),
        "top3_pct_of_tiv": round(float(top3["pct_of_portfolio_tiv"].sum()), 1),
    }
    if "benchmark_building_aal_usd" in county.columns:
        summary["benchmark_building_aal_usd"] = round(float(county["benchmark_building_aal_usd"].sum()), 0)

    locs.to_csv(os.path.join(args.outdir, "location_results.csv"), index=False)
    county.drop(columns=["tiv_x_rate"]).to_csv(os.path.join(args.outdir, "county_summary.csv"), index=False)
    with open(os.path.join(args.outdir, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)

    print(json.dumps(summary, indent=2))
    show = ["CountyName", "AreaCode", "locations", "total_tiv", "pct_of_portfolio_tiv",
            "hits_per_decade", "pct_of_risk_weighted_tiv"]
    show += [c for c in ["nri_hurricane_risk_rating"] if c in county.columns]
    fmt = lambda x: f"{x:,.2f}"
    print("\nTop 10 counties by TIV:")
    print(county[show].head(10).to_string(index=False, float_format=fmt))
    print("\nTop 10 counties by risk-weighted TIV (value x hurricane frequency):")
    print(county.sort_values("pct_of_risk_weighted_tiv", ascending=False)[show]
          .head(10).to_string(index=False, float_format=fmt))
    # Saved for the charts step
    hourly.to_csv(os.path.join(args.outdir, "hurricane_tracks_hourly.csv"), index=False)


if __name__ == "__main__":
    main()

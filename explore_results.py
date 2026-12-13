"""
Walk through what the pipeline did, step by step.

Run AFTER `python run_all.py`, from the project folder:
    python explore_results.py
Or in Jupyter:
    %run explore_results.py

Each section prints what happened at that stage so you can see (and explain
in an interview) exactly how the raw file became the final numbers.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "src")
from config import HIT_RADIUS_KM, HURDAT_START_YEAR, HURRICANE_MIN_WIND_KT
from exposure_analysis import haversine_km
from hurdat2 import interpolate_tracks, read_hurdat2

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)
money = lambda x: f"${x/1e6:,.1f}M"


def section(title):
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


# ---------------------------------------------------------------------------
section("1. THE RAW EXPOSURE FILE")
# ---------------------------------------------------------------------------
raw = pd.read_csv("data/raw_portfolio.csv", dtype={"CountyFIPS": str})
print(f"{len(raw):,} rows came in. Here are the first 5 (what a submission looks like):\n")
print(raw.drop(columns="_injected_error").head().to_string(index=False))

# ---------------------------------------------------------------------------
section("2. WHAT THE VALIDATION CAUGHT")
# ---------------------------------------------------------------------------
report = pd.read_csv("output/data_quality_report.csv")
print(report[["check", "severity", "records_flagged", "action"]].to_string(index=False))

flagged = pd.read_csv("output/flagged_records.csv", dtype={"CountyFIPS": str})
print("\nOne real example of each problem:\n")
cols = ["LocNumber", "AreaCode", "Latitude", "Longitude", "BuildingTIV",
        "ConstructionCode", "OccupancyCode", "YearBuilt", "issues"]
examples = flagged.drop_duplicates("issues").head(10)
print(examples[cols].to_string(index=False))

clean = pd.read_csv("output/clean_portfolio.csv", dtype={"CountyFIPS": str})
print(f"\nResult: {len(raw):,} in -> {len(clean):,} clean records "
      f"({len(raw) - len(clean)} excluded and sent back to the submitter).")

# ---------------------------------------------------------------------------
section("3. THE HURRICANE DATA")
# ---------------------------------------------------------------------------
tracks = read_hurdat2("data/hurdat2.txt")
print(f"HURDAT2 holds {tracks['storm_id'].nunique():,} Atlantic storms, "
      f"{tracks['year'].min()}-{tracks['year'].max()}, {len(tracks):,} track points.")
modern = tracks[tracks["year"] >= HURDAT_START_YEAR]
hurr = modern[modern["max_wind_kt"] >= HURRICANE_MIN_WIND_KT]
print(f"Since {HURDAT_START_YEAR}: {modern['storm_id'].nunique():,} storms, of which "
      f"{hurr['storm_id'].nunique():,} reached hurricane strength ({HURRICANE_MIN_WIND_KT}+ kt).")

print("\nWhat a single storm looks like (Hurricane Ian, 2022, near Florida landfall):")
ian = tracks[(tracks["name"] == "IAN") & (tracks["year"] == 2022)]
print(ian[(ian["lat"].between(25, 28.5))][["time", "status", "lat", "lon", "max_wind_kt", "record_id"]]
      .to_string(index=False))
print("('L' in record_id marks landfall.)")

print("\nInterpolating 6-hourly points to hourly so fast storms don't skip over locations...")
hourly = interpolate_tracks(modern)
hourly = hourly[hourly["max_wind_kt"] >= HURRICANE_MIN_WIND_KT]
print(f"{len(hurr):,} hurricane-strength points became {len(hourly):,} hourly points.")

# ---------------------------------------------------------------------------
section("4. WHICH HISTORICAL HURRICANES HIT THE PORTFOLIO HARDEST")
# ---------------------------------------------------------------------------
# For each storm: how much of TODAY's portfolio value sat within 50 km of its
# hurricane-strength track. This is an "as-if" view: what if this storm
# happened again tomorrow? CAT teams do this for every major event.
clean["TotalTIV"] = clean[["BuildingTIV", "ContentsTIV", "BITIV"]].sum(axis=1)
lat = clean["Latitude"].to_numpy()[:, None]
lon = clean["Longitude"].to_numpy()[:, None]
rows = []
for sid, s in hourly.groupby("storm_id"):
    d = haversine_km(lat, lon, s["lat"].to_numpy()[None, :], s["lon"].to_numpy()[None, :])
    within = d <= HIT_RADIUS_KM
    hit = within.any(axis=1)
    if hit.any():
        wind_at_loc = np.where(within, s["max_wind_kt"].to_numpy()[None, :], 0).max(axis=1)
        rows.append({
            "storm": f"{s['name'].iloc[0].title()} ({int(s['year'].iloc[0])})",
            "locations_hit": int(hit.sum()),
            "tiv_within_50km": clean.loc[hit, "TotalTIV"].sum(),
            "max_wind_kt": int(wind_at_loc.max()),
            "counties": ", ".join(clean.loc[hit, "CountyName"].value_counts().head(3).index),
        })
events = pd.DataFrame(rows).sort_values("tiv_within_50km", ascending=False)
events["pct_of_portfolio"] = 100 * events["tiv_within_50km"] / clean["TotalTIV"].sum()
show = events.head(15).copy()
show["tiv_within_50km"] = show["tiv_within_50km"].map(money)
show["pct_of_portfolio"] = show["pct_of_portfolio"].map(lambda x: f"{x:.1f}%")
print(f"{len(events)} hurricanes since {HURDAT_START_YEAR} passed within {HIT_RADIUS_KM} km "
      f"of at least one location. The 15 that touched the most value:\n")
print(show.to_string(index=False))
events.to_csv("output/storms_by_portfolio_impact.csv", index=False)

# ---------------------------------------------------------------------------
section("5. ONE PROPERTY'S STORY")
# ---------------------------------------------------------------------------
results = pd.read_csv("output/location_results.csv", dtype={"CountyFIPS": str})
loc = results.sort_values(["hurricane_hits", "TotalTIV"], ascending=False).iloc[0]
print(f"The most-hit location: {loc['LocNumber']} in {loc['CountyName']}, {loc['AreaCode']} "
      f"({loc['Latitude']:.3f}, {loc['Longitude']:.3f}), insured for {money(loc['TotalTIV'])}.")
print(f"{int(loc['hurricane_hits'])} hurricanes passed within {HIT_RADIUS_KM} km since {HURDAT_START_YEAR}:\n")
story = []
for sid, s in hourly.groupby("storm_id"):
    d = haversine_km(loc["Latitude"], loc["Longitude"], s["lat"].to_numpy(), s["lon"].to_numpy())
    if (d <= HIT_RADIUS_KM).any():
        i = d.argmin()
        story.append({"storm": s["name"].iloc[0].title(), "year": int(s["year"].iloc[0]),
                      "closest_km": round(float(d[i]), 1),
                      "wind_kt_at_closest": int(s["max_wind_kt"].iloc[i])})
print(pd.DataFrame(story).sort_values("year").to_string(index=False))

zero = results[results["hurricane_hits"] == 0]
print(f"\nAt the other end: {len(zero):,} locations had zero hits, mostly in "
      f"{', '.join(zero['CountyName'].value_counts().head(3).index)}.")

# ---------------------------------------------------------------------------
section("6. WHERE THE RISK IS CONCENTRATED")
# ---------------------------------------------------------------------------
county = pd.read_csv("output/county_summary.csv", dtype={"CountyFIPS": str})
if "pct_of_risk_weighted_tiv" not in county.columns:  # older version of the pipeline
    county["hits_per_decade"] = 10 * county["annual_hit_rate"]
    w = county["total_tiv"] * county["annual_hit_rate"]
    county["pct_of_risk_weighted_tiv"] = 100 * w / w.sum()
c = county.sort_values("pct_of_risk_weighted_tiv", ascending=False)
c = c[["CountyName", "AreaCode", "pct_of_portfolio_tiv", "hits_per_decade", "pct_of_risk_weighted_tiv"]]
print("Share of value vs. share of risk-weighted value (value x hurricane frequency):\n")
print(c.head(10).round(2).to_string(index=False))
se_fl = county[county["CountyName"].isin(["Miami-Dade", "Broward", "Palm Beach"])]
print(f"\nSoutheast Florida: {se_fl['pct_of_portfolio_tiv'].sum():.1f}% of value, "
      f"{se_fl['pct_of_risk_weighted_tiv'].sum():.1f}% of risk-weighted value.")

with open("output/summary.json") as f:
    print("\nHeadline numbers (output/summary.json):")
    print(json.dumps(json.load(f), indent=2))

# ---------------------------------------------------------------------------
section("7. CHARTS")
# ---------------------------------------------------------------------------
charts = ["output/map_exposure.png", "output/county_tiv.png", "output/data_quality.png"]
try:
    from IPython import get_ipython
    from IPython.display import Image, display
    if get_ipython() is not None:
        for c in charts:
            display(Image(c))
    else:
        raise ImportError
except ImportError:
    print("Open these files to see the charts:\n  " + "\n  ".join(charts))

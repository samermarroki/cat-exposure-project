"""
Step 4: Read NOAA's HURDAT2 Atlantic best-track file into a tidy table.

HURDAT2 is a text file with two kinds of lines:
  header:  AL092021,                IDA,     40,
  data:    20210829, 1655, L, HU, 29.1N,  90.2W, 130,  931, ...
The header gives the storm ID, name and how many data lines follow.
Each data line is one observation (usually every 6 hours).

Download: https://www.nhc.noaa.gov/data/#hurdat  ->  "Atlantic hurricane
database (HURDAT2)". Save it as data/hurdat2.txt.
"""
import numpy as np
import pandas as pd


def _parse_coord(text: str) -> float:
    """'29.1N' -> 29.1, '90.2W' -> -90.2"""
    text = text.strip()
    value = float(text[:-1])
    return -value if text[-1] in ("S", "W") else value


def read_hurdat2(path: str) -> pd.DataFrame:
    """Return one row per track point."""
    records = []
    storm_id = name = None
    with open(path) as f:
        for line in f:
            parts = [p.strip() for p in line.split(",")]
            if not parts or not parts[0]:
                continue
            if parts[0][:2].isalpha():          # header line, e.g. AL092021
                storm_id, name = parts[0], parts[1]
                continue
            wind = int(parts[6])
            pressure = int(parts[7])
            records.append({
                "storm_id": storm_id,
                "name": name,
                "time": pd.to_datetime(parts[0] + parts[1], format="%Y%m%d%H%M"),
                "record_id": parts[2],          # "L" = landfall
                "status": parts[3],             # HU = hurricane, TS = tropical storm...
                "lat": _parse_coord(parts[4]),
                "lon": _parse_coord(parts[5]),
                "max_wind_kt": wind if wind >= 0 else np.nan,
                "min_pressure_mb": pressure if pressure > 0 else np.nan,
            })
    df = pd.DataFrame(records)
    df["year"] = df["time"].dt.year
    return df


def interpolate_tracks(tracks: pd.DataFrame, freq: str = "1h") -> pd.DataFrame:
    """
    Fill in points between the 6-hourly observations.

    A fast hurricane can move 100+ km in 6 hours, so checking only the
    observed points would miss locations that sit between them.
    Linear interpolation of lat, lon and wind is a standard simplification.
    """
    out = []
    for storm_id, g in tracks.groupby("storm_id", sort=False):
        g = g.drop_duplicates("time").set_index("time").sort_index()
        if len(g) < 2:
            out.append(g.reset_index())
            continue
        new_index = pd.date_range(g.index[0], g.index[-1], freq=freq)
        num = g[["lat", "lon", "max_wind_kt"]].reindex(g.index.union(new_index))
        num = num.interpolate(method="time").reindex(new_index)
        num["storm_id"] = storm_id
        num["name"] = g["name"].iloc[0]
        num["year"] = num.index.year
        out.append(num.rename_axis("time").reset_index())
    return pd.concat(out, ignore_index=True)

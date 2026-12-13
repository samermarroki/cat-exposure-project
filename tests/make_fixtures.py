"""
Make small FAKE stand-ins for HURDAT2 and the FEMA NRI table so the pipeline
can be tested without downloading anything. Do not use these for real results.
"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from config import COUNTIES

rng = np.random.default_rng(0)
here = os.path.dirname(__file__)

# Fake storms: straight-ish tracks heading NW/N across the Gulf and Florida.
lines = []
for k in range(60):
    year = 1950 + k
    lat, lon = rng.uniform(22, 25.5), rng.uniform(-96, -78)
    dlat, dlon = rng.uniform(0.25, 0.45), rng.uniform(-0.45, 0.15)
    n = 16
    lines.append(f"AL{k%30+1:02d}{year},{'FAKE'+str(k):>19},{n:>7},")
    for i in range(n):
        t = pd.Timestamp(year, 9, 1) + pd.Timedelta(hours=6 * i)
        wind = int(max(35, 60 + 45 * np.sin(np.pi * i / n) + rng.normal(0, 8)))
        la, lo = lat + dlat * i, lon + dlon * i
        lines.append(f"{t:%Y%m%d}, {t:%H%M},  , HU, {abs(la):4.1f}N, {abs(lo):5.1f}W, {wind:3d},  {980:4d}, -999, -999, -999, -999,")
with open(os.path.join(here, "FAKE_hurdat2.txt"), "w") as f:
    f.write("\n".join(lines) + "\n")

ratings = ["Very Low", "Relatively Low", "Relatively Moderate", "Relatively High", "Very High"]
rows = []
for fips, name, st, lat, lon, _ in COUNTIES:
    coastal = lat < 30.6 and name not in ("Orange", "Travis", "East Baton Rouge")
    score = rng.uniform(70, 99) if coastal else rng.uniform(20, 60)
    rows.append({"STCOFIPS": fips, "COUNTY": name, "STATEABBRV": st,
                 "HRCN_RISKS": round(score, 2), "HRCN_RISKR": ratings[min(4, int(score // 20))],
                 "HRCN_EALT": round(score * 1e6), "HRCN_EALB": round(score * 6e5),
                 "HRCN_EXPB": round(rng.uniform(5e10, 3e11))})
pd.DataFrame(rows).to_csv(os.path.join(here, "FAKE_NRI_Table_Counties.csv"), index=False)
print("Fake fixtures written to tests/")

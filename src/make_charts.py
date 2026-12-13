"""
Step 8: Three visuals for the README and memo.

  1. map_exposure.png       locations shaded by hurricane hits, with tracks
  2. county_tiv.png         top 10 counties by TIV, labeled with FEMA rating
  3. data_quality.png       records flagged by each validation check

Usage:
    python src/make_charts.py --outdir output
"""
import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

INK = "#191919"
INK_2 = "#666666"
BLUE = "#257de0"
GRID = "#e6e6e6"
# Single-hue sequential ramp (light -> dark blue) for "how many hits"
HITS_CMAP = LinearSegmentedColormap.from_list(
    "hits", ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": INK_2, "axes.labelcolor": INK_2,
    "xtick.color": INK_2, "ytick.color": INK_2, "axes.titlecolor": INK,
    "axes.spines.top": False, "axes.spines.right": False,
})


def map_exposure(outdir):
    locs = pd.read_csv(os.path.join(outdir, "location_results.csv"))
    tracks = pd.read_csv(os.path.join(outdir, "hurricane_tracks_hourly.csv"))
    fig, ax = plt.subplots(figsize=(10, 6.2))
    pad = 1.5
    x0, x1 = locs["Longitude"].min() - pad, locs["Longitude"].max() + pad
    y0, y1 = locs["Latitude"].min() - pad, locs["Latitude"].max() + pad
    tr = tracks[tracks["lon"].between(x0, x1) & tracks["lat"].between(y0, y1)]
    for _, s in tr.groupby("storm_id"):
        ax.plot(s["lon"], s["lat"], color="#b5b5b5", lw=0.5, alpha=0.6, zorder=1)
    locs = locs.sort_values("hurricane_hits")
    sc = ax.scatter(locs["Longitude"], locs["Latitude"], c=locs["hurricane_hits"],
                    cmap=HITS_CMAP, s=9, edgecolors="none", zorder=2)
    cb = fig.colorbar(sc, ax=ax, shrink=0.7, pad=0.01)
    cb.set_label("Hurricanes within 50 km since 1950", color=INK_2)
    cb.outline.set_visible(False)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect(1.1)
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_title("Portfolio locations and historical hurricane tracks (gray)", loc="left")
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "map_exposure.png"), dpi=160)
    plt.close(fig)


def county_tiv(outdir):
    c = pd.read_csv(os.path.join(outdir, "county_summary.csv")).head(10).iloc[::-1]
    labels = c["CountyName"] + ", " + c["AreaCode"]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(labels, c["total_tiv"] / 1e9, color=BLUE, height=0.6)
    ax.xaxis.grid(True, color=GRID)
    ax.set_axisbelow(True)
    for i, (v, row) in enumerate(zip(c["total_tiv"] / 1e9, c.itertuples())):
        rating = getattr(row, "nri_hurricane_risk_rating", None)
        text = f"{row.pct_of_portfolio_tiv:.1f}% of TIV"
        if isinstance(rating, str):
            text += f"  ·  FEMA: {rating}"
        ax.text(v, i, "  " + text, va="center", color=INK, fontsize=9)
    ax.set_xlabel("Total insured value ($ billions)")
    ax.set_title("Top 10 counties by insured value", loc="left")
    ax.set_xlim(0, (c["total_tiv"] / 1e9).max() * 1.6)
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "county_tiv.png"), dpi=160)
    plt.close(fig)


def data_quality(outdir):
    r = pd.read_csv(os.path.join(outdir, "data_quality_report.csv"))
    r = r.sort_values("records_flagged")
    names = (r["check"].str.replace("_", " ").str.capitalize()
             .str.replace("tiv", "TIV").str.replace("locnumber", "LocNumber"))
    labels = names + "  (" + r["severity"].str.lower() + ")"
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.barh(labels, r["records_flagged"], color=BLUE, height=0.6)
    ax.xaxis.grid(True, color=GRID)
    ax.set_axisbelow(True)
    for i, v in enumerate(r["records_flagged"]):
        ax.text(v, i, f"  {v}", va="center", color=INK, fontsize=9)
    ax.set_xlabel("Records flagged")
    ax.set_title("Exposure data quality checks", loc="left")
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "data_quality.png"), dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--outdir", default="output")
    args = parser.parse_args()
    map_exposure(args.outdir)
    county_tiv(args.outdir)
    data_quality(args.outdir)
    print(f"Charts saved to {args.outdir}/")


if __name__ == "__main__":
    main()

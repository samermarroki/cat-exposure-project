# Hurricane Exposure Analysis: Gulf Coast Property Portfolio

> **Key finding:** 92% of the portfolio's insured value sits within 50 km of at
> least one hurricane track since 1950. Southeast Florida (Miami-Dade, Broward,
> Palm Beach) holds 21% of insured value but 31% of risk-weighted exposure,
> making it the portfolio's largest hurricane concentration.
> [Read the one-page memo](memo.pdf).

![Portfolio map](output/map_exposure.png)

## What this project does

A catastrophe (CAT) analyst's job starts with clean exposure data and ends with
a recommendation. This project walks that full path on a mock property
portfolio of about 5,000 locations across Florida, Texas and Louisiana.

1. **Build the exposure file.** Generate a portfolio in
   [Oasis Open Exposure Data (OED)](https://github.com/OasisLMF/ODS_OpenExposureData)-style
   columns, then inject about 5% realistic errors: missing or flipped
   coordinates, zero or typo'd values, invalid codes, duplicate IDs.
2. **Validate it.** Run 8 data-quality checks with two severities.
   *Critical* records are excluded and sent back; *warning* records are kept
   with conservative "unknown" defaults. Output: a data quality report.
3. **Measure hurricane exposure.** Using NOAA's HURDAT2 best-track data
   (1950-2025, hurricane strength only, interpolated to hourly), count how
   many hurricanes passed within 50 km of each location.
4. **Replay historical storms.** For each hurricane since 1950, measure how
   much of today's portfolio value would sit within 50 km of its track.
5. **Find concentration and recommend.** Rank counties by insured value and by
   risk-weighted value (value x hurricane frequency), and summarize in a
   one-page memo ([memo.pdf](memo.pdf)).

## Results

| Metric | Value |
| --- | --- |
| Locations modeled (after validation) | 4,834 of 5,025 |
| Total insured value | $15.5 billion |
| % of value within 50 km of 1+ hurricanes since 1950 | 92.1% |
| % of value within 50 km of 3+ hurricanes | 69.4% |
| Top 3 counties' share of value | 24.8% |
| Southeast Florida: share of value vs. risk-weighted value | 21.2% vs. 31.4% |
| Validation: injected errors caught | 247 of 247, plus 25 of 25 duplicate IDs |

**Largest by value is not largest by risk.** Harris County (Houston) holds the
most insured value (9.2%) but ranks fourth by risk-weighted value (5.8%),
because hurricanes pass near it less than half as often as Southeast Florida.

**Historical storms that would touch the most of today's portfolio:**

| Storm | Share of portfolio value within 50 km |
| --- | --- |
| Katrina (2005) | 23.6% |
| King (1950) | 22.5% |
| Irene (1999) | 20.9% |
| Cleo (1964) | 20.8% |
| Milton (2024) | 16.3% |

![Top counties](output/county_tiv.png)
![Data quality](output/data_quality.png)

## How to run it

```bash
pip install -r requirements.txt

# 1. Quick test with fake data (no downloads)
python run_all.py --test

# 2. Real run: download the hurricane file described in data/README.md, then
python run_all.py

# 3. Step-by-step walkthrough of what happened at each stage
python explore_results.py
```

The FEMA National Risk Index join is optional: if `data/NRI_Table_Counties.csv`
is present, FEMA's county hurricane ratings are added to the results.

## Project layout

```
src/config.py              settings: counties, valid codes, limits, hazard radius
src/make_portfolio.py      builds the mock portfolio and injects errors
src/validate_exposure.py   data-quality checks -> clean file + report
src/hurdat2.py             reads NOAA HURDAT2 and interpolates tracks
src/exposure_analysis.py   hurricane hits per location, county rollup, FEMA join
src/make_charts.py         the three charts
explore_results.py         walkthrough: errors caught, storm replay, one property's history
tests/make_fixtures.py     FAKE hurricane and FEMA files for testing only
```

## Limitations

- The portfolio is synthetic. Locations are scattered around county centers.
- "Within 50 km of a track" is a simple proxy for hazard frequency, not loss.
  It ignores storm size, wind decay over land and storm surge. New Orleans,
  for example, scores below Southeast Florida here despite its flood history.
- Storm replay counts every pass of a track. Katrina ranks first partly
  because it crossed South Florida as a Category 1 before its Louisiana landfall.
- Construction and occupancy codes are simplified from the OED standard.

## Next step

Run the open-source [Oasis PiWind](https://github.com/OasisLMF/OasisPiWind)
catastrophe model end to end to produce exceedance-probability curves and
average annual loss.

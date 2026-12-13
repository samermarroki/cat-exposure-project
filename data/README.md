# Data downloads

Raw data is not stored in this repo. Download these two files into this folder.

## 1. NOAA HURDAT2 (Atlantic hurricane tracks)

- Go to https://www.nhc.noaa.gov/data/#hurdat
- Download "Atlantic hurricane database (HURDAT2) 1851-2025" (a .txt file, about 7 MB)
- Save it here as `hurdat2.txt`

## 2. FEMA National Risk Index (county table)

- Go to https://hazards.fema.gov/nri/data-resources
- Under the table (CSV) downloads, get the **Counties** table
- Unzip it and save the CSV here as `NRI_Table_Counties.csv`

FEMA has been moving this data into its Resilience Analysis and Planning Tool
(RAPT). If the page has moved, search "FEMA National Risk Index data download".
The code expects the columns `STCOFIPS`, `HRCN_RISKS`, `HRCN_RISKR`,
`HRCN_EALT`, `HRCN_EALB` and `HRCN_EXPB`. If any are renamed, check the data
dictionary that comes with the download and update `NRI_COLUMNS` in
`src/exposure_analysis.py`.

"""
Shared settings for the project: the counties in the mock portfolio, the
valid exposure codes, and the analysis parameters.

Everything a reviewer might want to change lives here, so the other scripts
contain only logic.
"""

# ---------------------------------------------------------------------------
# Counties in the mock portfolio
# ---------------------------------------------------------------------------
# (FIPS code, county name, state, approx. centroid latitude, approx. centroid
#  longitude, share of locations)
# Centroids are approximate and only used to scatter mock locations around.
# The mix is deliberately coastal-heavy (Miami, Houston, New Orleans) with a
# few inland counties (Orlando, Dallas, Austin, Baton Rouge) for contrast.
COUNTIES = [
    # Florida
    ("12086", "Miami-Dade", "FL", 25.65, -80.45, 0.10),
    ("12011", "Broward", "FL", 26.15, -80.30, 0.07),
    ("12099", "Palm Beach", "FL", 26.65, -80.20, 0.06),
    ("12071", "Lee", "FL", 26.58, -81.85, 0.04),
    ("12021", "Collier", "FL", 26.20, -81.70, 0.03),
    ("12115", "Sarasota", "FL", 27.20, -82.40, 0.03),
    ("12103", "Pinellas", "FL", 27.90, -82.72, 0.05),
    ("12057", "Hillsborough", "FL", 27.95, -82.35, 0.05),
    ("12031", "Duval", "FL", 30.33, -81.65, 0.03),
    ("12033", "Escambia", "FL", 30.55, -87.25, 0.02),
    ("12005", "Bay", "FL", 30.25, -85.65, 0.02),
    ("12009", "Brevard", "FL", 28.30, -80.75, 0.03),
    ("12095", "Orange", "FL", 28.50, -81.35, 0.04),
    # Texas
    ("48201", "Harris", "TX", 29.85, -95.40, 0.10),
    ("48167", "Galveston", "TX", 29.38, -94.95, 0.03),
    ("48039", "Brazoria", "TX", 29.20, -95.45, 0.02),
    ("48245", "Jefferson", "TX", 29.88, -94.15, 0.02),
    ("48355", "Nueces", "TX", 27.75, -97.45, 0.03),
    ("48061", "Cameron", "TX", 26.10, -97.55, 0.02),
    ("48113", "Dallas", "TX", 32.77, -96.78, 0.04),
    ("48453", "Travis", "TX", 30.30, -97.75, 0.03),
    # Louisiana
    ("22071", "Orleans", "LA", 30.00, -90.02, 0.04),
    ("22051", "Jefferson", "LA", 29.85, -90.12, 0.03),
    ("22103", "St. Tammany", "LA", 30.40, -89.95, 0.02),
    ("22019", "Calcasieu", "LA", 30.20, -93.35, 0.02),
    ("22055", "Lafayette", "LA", 30.20, -92.05, 0.01),
    ("22109", "Terrebonne", "LA", 29.50, -90.80, 0.01),
    ("22033", "East Baton Rouge", "LA", 30.50, -91.10, 0.02),
]

# Rough state bounding boxes (lat_min, lat_max, lon_min, lon_max).
# A location outside its own state's box is almost certainly a geocoding
# error: swapped lat/lon, a missing minus sign on longitude, or 0,0.
STATE_BBOX = {
    "FL": (24.3, 31.1, -87.7, -79.8),
    "TX": (25.8, 36.6, -106.7, -93.5),
    "LA": (28.9, 33.1, -94.1, -88.8),
}

# ---------------------------------------------------------------------------
# Exposure codes
# ---------------------------------------------------------------------------
# Simplified code lists in the spirit of the Oasis Open Exposure Data (OED)
# standard. Before publishing, check these against the official OED spec
# (github.com/OasisLMF/ODS_OpenExposureData) and update the numbers/labels.
CONSTRUCTION_CODES = {
    5000: "Unknown",
    5050: "Wood frame",
    5100: "Masonry",
    5150: "Reinforced concrete",
    5200: "Steel",
}
OCCUPANCY_CODES = {
    1000: "Unknown",
    1050: "Residential",
    1100: "Commercial",
    1150: "Industrial",
}
UNKNOWN_CONSTRUCTION = 5000
UNKNOWN_OCCUPANCY = 1000

# ---------------------------------------------------------------------------
# Validation limits
# ---------------------------------------------------------------------------
MIN_YEAR_BUILT = 1800
MAX_YEAR_BUILT = 2026
MAX_SINGLE_LOCATION_TIV = 500_000_000  # above this, likely a typo (extra zeros)
MAX_RESIDENTIAL_TIV = 20_000_000       # a home worth more than this is suspect

# ---------------------------------------------------------------------------
# Hazard analysis parameters
# ---------------------------------------------------------------------------
HURDAT_START_YEAR = 1950     # reliable modern record
HURRICANE_MIN_WIND_KT = 64   # Category 1 threshold
HIT_RADIUS_KM = 50           # a location is "hit" if a hurricane-strength
                             # track point passes within this distance

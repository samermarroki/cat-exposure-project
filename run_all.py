"""
Run the whole pipeline in order.

    python run_all.py                       # uses data/hurdat2.txt and data/NRI_Table_Counties.csv
    python run_all.py --test                # uses the FAKE files in tests/ (no downloads needed)
"""
import argparse
import subprocess
import sys


def run(*args):
    print(f"\n=== {' '.join(args)} ===")
    subprocess.run([sys.executable, *args], check=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--test", action="store_true", help="use fake test data")
    a = p.parse_args()
    hurdat = "tests/FAKE_hurdat2.txt" if a.test else "data/hurdat2.txt"
    nri = "tests/FAKE_NRI_Table_Counties.csv" if a.test else "data/NRI_Table_Counties.csv"
    if a.test:
        run("tests/make_fixtures.py")
    run("src/make_portfolio.py", "--out", "data/raw_portfolio.csv")
    run("src/validate_exposure.py", "--in", "data/raw_portfolio.csv", "--outdir", "output")
    run("src/exposure_analysis.py", "--portfolio", "output/clean_portfolio.csv",
        "--hurdat", hurdat, "--nri", nri, "--outdir", "output")
    run("src/make_charts.py", "--outdir", "output")


if __name__ == "__main__":
    main()

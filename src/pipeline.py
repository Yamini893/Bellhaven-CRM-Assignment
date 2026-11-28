
import subprocess
import sys
from pathlib import Path

# Identify the main project folder.
ROOT = Path(__file__).resolve().parent.parent

# Scripts to run, in the correct order.
SCRIPTS = [
    ROOT / "src" / "scraper.py",
    ROOT / "src" / "crm_client.py",
    ROOT / "src" / "matcher.py"
]


def main():
    print("\n===================================")
    print("BELLHAVEN DATA PIPELINE")
    print("===================================\n")

    for script in SCRIPTS:
        print(f"\nRunning: {script.name}")
        print("-----------------------------------")

        subprocess.run(
            [sys.executable, str(script)],
            cwd=ROOT,
            check=True
        )

    print("\n===================================")
    print("PIPELINE COMPLETED SUCCESSFULLY")
    print("===================================")
    print("\nReview these generated files:")
    print("data/bellhaven_locations.csv")
    print("data/crm_accounts.csv")
    print("data/match_results.csv")
    print("data/unmatched_bellhaven_crm_accounts.csv")


if __name__ == "__main__":
    main()

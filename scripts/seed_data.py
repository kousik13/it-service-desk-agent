"""Seed synthetic employees, service-status fixtures, runbooks, tickets, and reviewers."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from app.seed import seed_all_data


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed IT Service Desk SQLite database.")
    parser.add_argument("--reset", action="store_true", help="Reset and re-seed all tables.")
    args = parser.parse_args()

    app = create_app({"SKIP_AUTO_SEED": True, "SKIP_FAISS_INIT": True})
    with app.app_context():
        counts = seed_all_data(reset=args.reset)
        print(f"Database seeded successfully: {counts}")


if __name__ == "__main__":
    main()

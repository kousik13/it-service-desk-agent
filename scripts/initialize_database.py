"""Initialize the SQLite database tables."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from app.extensions import db


def main() -> None:
    app = create_app({"SKIP_AUTO_SEED": True, "SKIP_FAISS_INIT": True})
    with app.app_context():
        db.create_all()
        print("SQLite database initialized successfully.")


if __name__ == "__main__":
    main()

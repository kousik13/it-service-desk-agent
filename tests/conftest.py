"""Shared Pytest fixtures for IT Service Desk Triage Agent."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from app.extensions import db
from app.seed import seed_all_data


@pytest.fixture()
def app(tmp_path):
    db_file = tmp_path / "test_service_desk.db"
    application = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
            "WTF_CSRF_ENABLED": False,
            "SKIP_AUTO_SEED": True,
            "SKIP_FAISS_INIT": True,
        }
    )
    with application.app_context():
        db.create_all()
        seed_all_data(reset=True)
        yield application
        db.session.remove()


@pytest.fixture()
def client(app):
    return app.test_client()

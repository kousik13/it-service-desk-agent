"""Flask application factory for IT Service Desk Triage Agent."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Optional

from flask import Flask

from app.config.settings import get_settings
from app.extensions import csrf, db, login_manager
from app.models.reviewer_user import ReviewerUser


def create_app(test_config: Optional[dict] = None) -> Flask:
    settings = get_settings()
    settings.ensure_directories()

    flask_app = Flask(
        __name__,
        instance_path=str(settings.base_dir / "instance"),
        template_folder="templates",
        static_folder="static",
    )

    flask_app.config["SECRET_KEY"] = settings.secret_key
    flask_app.config["SQLALCHEMY_DATABASE_URI"] = settings.database_url
    flask_app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    flask_app.config["WTF_CSRF_TIME_LIMIT"] = None

    if test_config:
        flask_app.config.update(test_config)

    db.init_app(flask_app)
    csrf.init_app(flask_app)
    login_manager.init_app(flask_app)
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "warning"

    @login_manager.user_loader
    def load_user(user_id: str) -> Optional[ReviewerUser]:
        try:
            return db.session.get(ReviewerUser, int(user_id))
        except (TypeError, ValueError):
            return None

    # Register blueprints
    from app.routes.api import api_bp
    from app.routes.auth import auth_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.reviews import reviews_bp
    from app.routes.tickets import tickets_bp

    flask_app.register_blueprint(auth_bp)
    flask_app.register_blueprint(dashboard_bp)
    flask_app.register_blueprint(tickets_bp)
    flask_app.register_blueprint(reviews_bp)
    flask_app.register_blueprint(api_bp)

    with flask_app.app_context():
        importlib.import_module("app.models")
        db.create_all()
        if not flask_app.config.get("SKIP_AUTO_SEED", False):
            from app.models.employee import Employee
            from app.seed import seed_all_data

            if Employee.query.count() == 0:
                seed_all_data(reset=False)

        if not flask_app.config.get("SKIP_FAISS_INIT", False):
            from app.retrieval.retriever import RunbookRetriever
            from app.retrieval.vector_store import load_or_build_faiss_index
            from app.tools.search_runbooks import set_shared_retriever

            vs = load_or_build_faiss_index(
                runbooks_dir=settings.runbooks_dir,
                public_docs_dir=settings.public_docs_dir,
                index_path=settings.faiss_index_path,
                embedding_model_name=settings.embedding_model,
            )
            set_shared_retriever(RunbookRetriever(vectorstore=vs))

    return flask_app

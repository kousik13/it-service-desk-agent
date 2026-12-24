"""Environment-backed application settings for IT Service Desk Triage Agent."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")


def _resolve_path(raw: str, default_rel: str) -> Path:
    path = Path(raw) if raw else Path(default_rel)
    if not path.is_absolute():
        path = BASE_DIR / path
    return path


def _normalize_db_uri(raw_url: str, base_dir: Path) -> str:
    default_db = (base_dir / "instance" / "service_desk.db").resolve()
    if not raw_url:
        return f"sqlite:///{default_db}"
    if raw_url.startswith("sqlite:///"):
        rel = raw_url[len("sqlite:///"):]
        if rel == ":memory:":
            return raw_url
        p = Path(rel)
        if not p.is_absolute():
            # Keep Flask-SQLAlchemy default instance/ convention if just filename
            if "/" not in rel and "\\" not in rel:
                p = (base_dir / "instance" / rel).resolve()
            else:
                p = (base_dir / rel).resolve()
        return f"sqlite:///{p}"
    return raw_url


@dataclass(frozen=True)
class Settings:
    base_dir: Path = BASE_DIR
    groq_api_key: str = os.getenv("GROQ_API_KEY", "").strip()
    groq_model: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
    groq_backup_model: str = os.getenv("GROQ_BACKUP_MODEL", "openai/gpt-oss-20b").strip()
    secret_key: str = os.getenv("FLASK_SECRET_KEY", "dev-service-desk-secret-change-me").strip()
    database_url: str = _normalize_db_uri(os.getenv("DATABASE_URL", "").strip(), BASE_DIR)
    faiss_index_path: Path = _resolve_path(os.getenv("FAISS_INDEX_PATH", ""), "data/faiss_index")
    runbooks_dir: Path = _resolve_path(os.getenv("RUNBOOKS_DIR", ""), "data/runbooks")
    public_docs_dir: Path = _resolve_path(os.getenv("PUBLIC_DOCS_DIR", ""), "data/public_docs")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2").strip()
    chunk_size: int = int(os.getenv("CHUNK_SIZE", "450"))
    chunk_overlap: int = int(os.getenv("CHUNK_OVERLAP", "50"))

    def ensure_directories(self) -> None:
        (self.base_dir / "instance").mkdir(parents=True, exist_ok=True)
        self.faiss_index_path.mkdir(parents=True, exist_ok=True)
        self.runbooks_dir.mkdir(parents=True, exist_ok=True)
        self.public_docs_dir.mkdir(parents=True, exist_ok=True)


def get_settings() -> Settings:
    return Settings(
        groq_api_key=os.getenv("GROQ_API_KEY", "").strip(),
        groq_model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip(),
        groq_backup_model=os.getenv("GROQ_BACKUP_MODEL", "openai/gpt-oss-20b").strip(),
        secret_key=os.getenv("FLASK_SECRET_KEY", "dev-service-desk-secret-change-me").strip(),
        database_url=_normalize_db_uri(os.getenv("DATABASE_URL", "").strip(), BASE_DIR),
        faiss_index_path=_resolve_path(os.getenv("FAISS_INDEX_PATH", ""), "data/faiss_index"),
        runbooks_dir=_resolve_path(os.getenv("RUNBOOKS_DIR", ""), "data/runbooks"),
        public_docs_dir=_resolve_path(os.getenv("PUBLIC_DOCS_DIR", ""), "data/public_docs"),
        embedding_model=os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2").strip(),
        chunk_size=int(os.getenv("CHUNK_SIZE", "450")),
        chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "50")),
    )

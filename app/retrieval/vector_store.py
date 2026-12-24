"""FAISS vector store build, persistence, and loading."""

from __future__ import annotations

from pathlib import Path
from langchain_community.vectorstores import FAISS

from app.config.settings import get_settings
from app.retrieval.embeddings import get_embedding_model
from app.retrieval.ingestion import load_knowledge_documents


def build_and_persist_faiss_index(
    runbooks_dir: Path | str | None = None,
    public_docs_dir: Path | str | None = None,
    index_path: Path | str | None = None,
    embedding_model_name: str | None = None,
) -> FAISS:
    settings = get_settings()
    target_index = Path(index_path) if index_path else settings.faiss_index_path
    target_index.mkdir(parents=True, exist_ok=True)

    chunks = load_knowledge_documents(
        runbooks_dir=runbooks_dir,
        public_docs_dir=public_docs_dir,
    )
    embeddings = get_embedding_model(embedding_model_name)
    vectorstore = FAISS.from_documents(chunks, embeddings)
    vectorstore.save_local(str(target_index))
    return vectorstore


def load_or_build_faiss_index(
    runbooks_dir: Path | str | None = None,
    public_docs_dir: Path | str | None = None,
    index_path: Path | str | None = None,
    embedding_model_name: str | None = None,
    rebuild: bool = False,
) -> FAISS:
    settings = get_settings()
    target_index = Path(index_path) if index_path else settings.faiss_index_path
    if not rebuild and (target_index / "index.faiss").exists() and (target_index / "index.pkl").exists():
        embeddings = get_embedding_model(embedding_model_name)
        return FAISS.load_local(
            str(target_index),
            embeddings,
            allow_dangerous_deserialization=True,
        )

    return build_and_persist_faiss_index(
        runbooks_dir=runbooks_dir,
        public_docs_dir=public_docs_dir,
        index_path=target_index,
        embedding_model_name=embedding_model_name,
    )

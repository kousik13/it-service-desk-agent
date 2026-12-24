"""Document ingestion and section-aware chunking for runbooks and trusted public docs."""

from __future__ import annotations

import re
from pathlib import Path
from langchain_community.document_loaders import TextLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config.settings import get_settings

SECTION_PATTERN = re.compile(r"\[([A-Z0-9-]+)\]")


def _parse_doc_header(raw_text: str, filename: str) -> tuple[dict[str, str], str]:
    lines = raw_text.splitlines()
    meta: dict[str, str] = {
        "document_id": filename,
        "title": filename,
        "category": "GENERAL",
        "source_type": "INTERNAL_RUNBOOK",
        "source_url": "",
        "retrieval_date": "",
        "approval_status": "DRAFT",
        "source_document": filename,
    }
    body_start = 0
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            body_start = idx + 1
            break
        if ":" in stripped and not stripped.startswith("#") and not stripped.startswith(">"):
            key, value = stripped.split(":", 1)
            k = key.strip()
            v = value.strip()
            if k in meta:
                meta[k] = v
        else:
            body_start = idx
            break
    body = "\n".join(lines[body_start:]).strip()
    return meta, body


def load_knowledge_documents(
    runbooks_dir: Path | str | None = None,
    public_docs_dir: Path | str | None = None,
) -> list[Document]:
    """Load approved internal runbooks and selected public docs into chunked LangChain Documents."""
    settings = get_settings()
    folders = [
        Path(runbooks_dir) if runbooks_dir else settings.runbooks_dir,
        Path(public_docs_dir) if public_docs_dir else settings.public_docs_dir,
    ]

    files: list[Path] = []
    for folder in folders:
        if folder.exists():
            files.extend(
                sorted(
                    p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in {".md", ".txt"}
                )
            )
    if not files:
        raise FileNotFoundError("No runbook or public documentation files found for ingestion.")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        separators=["\n## ", "\n\n", "\n", " ", ""],
    )

    chunks: list[Document] = []
    for file_path in files:
        loader = TextLoader(str(file_path), encoding="utf-8")
        raw_docs = loader.load()
        raw_text = raw_docs[0].page_content if raw_docs else ""
        base_meta, body_text = _parse_doc_header(raw_text, file_path.name)

        section_blocks = [
            sec.strip()
            for sec in re.split(r"(?=^## \[)", body_text, flags=re.MULTILINE)
            if sec.strip() and SECTION_PATTERN.search(sec)
        ]
        if not section_blocks:
            section_blocks = [body_text]

        split_docs = splitter.create_documents(
            section_blocks,
            metadatas=[dict(base_meta) for _ in section_blocks],
        )
        for idx, doc in enumerate(split_docs, start=1):
            match = SECTION_PATTERN.search(doc.page_content)
            section_id = match.group(1) if match else f"{base_meta['document_id']}-SEC-{idx:02d}"
            doc.metadata = {
                **base_meta,
                "section_id": section_id,
                "source_document": file_path.name,
            }
            chunks.append(doc)

    return chunks

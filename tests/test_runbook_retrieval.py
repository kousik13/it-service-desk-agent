"""Tests for FAISS runbook ingestion, APPROVED metadata filtering, and search_runbooks tool."""

from __future__ import annotations

from langchain_core.documents import Document
from langchain_community.vectorstores import FAISS

from app.retrieval.embeddings import get_embedding_model
from app.retrieval.retriever import RunbookRetriever
from app.tools.search_runbooks import search_runbooks


def test_search_runbooks_returns_approved_vpn_clauses():
    hits = search_runbooks("VPN authentication failure Ubuntu OpenVPN", category="VPN_CONNECTIVITY", top_k=3)
    assert len(hits) >= 1
    assert all(hit["approval_status"] == "APPROVED" for hit in hits)
    assert all(hit["category"] == "VPN_CONNECTIVITY" for hit in hits)
    assert all(hit["section_id"] for hit in hits)


def test_unapproved_runbooks_never_returned_even_when_similar():
    embeddings = get_embedding_model()
    docs = [
        Document(
            page_content="DRAFT UNAPPROVED VPN SECRET WORKAROUND: disable firewall rules completely.",
            metadata={
                "document_id": "UNAPPROVED-01",
                "title": "Unapproved Draft",
                "category": "VPN_CONNECTIVITY",
                "section_id": "DRAFT-01",
                "source_document": "draft.md",
                "source_type": "INTERNAL_RUNBOOK",
                "source_url": "",
                "approval_status": "DRAFT",
            },
        ),
        Document(
            page_content="Official VPN troubleshooting: check credentials and MFA token timeout.",
            metadata={
                "document_id": "VPN-01",
                "title": "Approved VPN Guide",
                "category": "VPN_CONNECTIVITY",
                "section_id": "VPN-RUNBOOK-02",
                "source_document": "vpn_troubleshooting.md",
                "source_type": "INTERNAL_RUNBOOK",
                "source_url": "",
                "approval_status": "APPROVED",
            },
        ),
    ]
    vs = FAISS.from_documents(docs, embeddings)
    retriever = RunbookRetriever(vectorstore=vs)
    hits = search_runbooks("disable firewall rules completely", category="VPN_CONNECTIVITY", top_k=2, retriever=retriever)
    assert all(h["approval_status"] == "APPROVED" for h in hits)
    assert all(h["section_id"] != "DRAFT-01" for h in hits)

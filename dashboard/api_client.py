"""Synchronous httpx wrapper for the Inversion Thesis Engine API."""

import os

import httpx
import streamlit as st

API_BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:8000")


@st.cache_resource
def get_client() -> httpx.Client:
    """Returns a cached httpx client for the API."""
    return httpx.Client(base_url=API_BASE_URL, timeout=60.0)


# ── Companies ──────────────────────────────────────────────────────────────

def list_companies(limit: int = 200) -> dict:
    """Lists all companies."""
    return get_client().get("/api/v1/companies", params={"limit": limit}).json()


def create_company(name: str, sector: str | None = None) -> dict:
    """Creates a new company."""
    payload = {"name": name}
    if sector:
        payload["sector"] = sector
    return get_client().post("/api/v1/companies", json=payload).json()


def get_company(company_id: str) -> dict:
    """Fetches a single company by ID."""
    return get_client().get(f"/api/v1/companies/{company_id}").json()


# ── Documents ──────────────────────────────────────────────────────────────

def upload_document(company_id: str, file_bytes: bytes, filename: str, doc_type: str) -> dict:
    """Uploads a PDF document to a company."""
    resp = get_client().post(
        f"/api/v1/companies/{company_id}/documents",
        files={"file": (filename, file_bytes, "application/pdf")},
        params={"doc_type": doc_type},
    )
    resp.raise_for_status()
    return resp.json()


def list_documents(company_id: str, limit: int = 100) -> dict:
    """Lists documents for a company."""
    return get_client().get(
        f"/api/v1/companies/{company_id}/documents", params={"limit": limit}
    ).json()


# ── Jobs ───────────────────────────────────────────────────────────────────

def list_jobs(job_type: str | None = None, status: str | None = None, limit: int = 100) -> dict:
    """Lists jobs with optional filters."""
    params: dict = {"limit": limit}
    if job_type:
        params["job_type"] = job_type
    if status:
        params["status"] = status
    return get_client().get("/api/v1/jobs", params=params).json()


def get_job(job_id: str) -> dict:
    """Fetches a single job by ID."""
    return get_client().get(f"/api/v1/jobs/{job_id}").json()


def retry_job(job_id: str) -> dict:
    """Retries a failed job."""
    resp = get_client().post(f"/api/v1/jobs/{job_id}/retry")
    resp.raise_for_status()
    return resp.json()


# ── Extractions ────────────────────────────────────────────────────────────

def list_extractions(
    company_id: str,
    kind: str | None = None,
    field_name: str | None = None,
    validation_status: str | None = None,
    limit: int = 100,
) -> dict:
    """Lists extractions for a company with optional filters."""
    params: dict = {"limit": limit}
    if kind:
        params["kind"] = kind
    if field_name:
        params["field_name"] = field_name
    if validation_status:
        params["validation_status"] = validation_status
    return get_client().get(
        f"/api/v1/companies/{company_id}/extractions", params=params
    ).json()


def get_chunk(chunk_id: str) -> dict:
    """Fetches a single chunk by ID."""
    return get_client().get(f"/api/v1/chunks/{chunk_id}").json()


# ── Scorecard ──────────────────────────────────────────────────────────────

def get_scorecard(company_id: str) -> dict | None:
    resp = get_client().get(f"/api/v1/companies/{company_id}/scorecard")
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


# ── Rankings ───────────────────────────────────────────────────────────────

def get_rankings() -> list[dict]:
    """Fetches cross-company rankings."""
    return get_client().get("/api/v1/screener/rankings").json()


# ── Contradictions ─────────────────────────────────────────────────────────

def list_contradictions(
    company_id: str,
    severity: str | None = None,
    review_status: str | None = None,
    limit: int = 100,
) -> dict:
    """Lists contradictions for a company with optional filters."""
    params: dict = {"limit": limit}
    if severity:
        params["severity"] = severity
    if review_status:
        params["review_status"] = review_status
    return get_client().get(
        f"/api/v1/companies/{company_id}/contradictions", params=params
    ).json()


def review_contradiction(
    contradiction_id: str, review_status: str, review_notes: str | None = None,
) -> dict:
    """Submits a review for a contradiction."""
    payload: dict = {"review_status": review_status}
    if review_notes:
        payload["review_notes"] = review_notes
    resp = get_client().post(
        f"/api/v1/contradictions/{contradiction_id}/review", json=payload
    )
    resp.raise_for_status()
    return resp.json()


# ── Bridge ─────────────────────────────────────────────────────────────────

def run_bridge(company_id: str, scenario_name: str, assumptions: dict) -> dict:
    """Queues a bridge scenario computation."""
    resp = get_client().post(
        f"/api/v1/companies/{company_id}/bridge",
        json={"scenario_name": scenario_name, "assumptions": assumptions},
    )
    resp.raise_for_status()
    return resp.json()


def list_bridge_scenarios(company_id: str, limit: int = 100) -> dict:
    """Lists bridge scenarios for a company."""
    return get_client().get(
        f"/api/v1/companies/{company_id}/bridge/scenarios", params={"limit": limit}
    ).json()


# ── Chat ───────────────────────────────────────────────────────────────────

def create_chat_session(company_id: str, title: str = "New Chat") -> dict:
    """Creates a new chat session."""
    resp = get_client().post(
        f"/api/v1/companies/{company_id}/chat/sessions",
        json={"title": title},
    )
    resp.raise_for_status()
    return resp.json()


def list_chat_sessions(company_id: str, limit: int = 50) -> dict:
    """Lists chat sessions for a company."""
    return get_client().get(
        f"/api/v1/companies/{company_id}/chat/sessions", params={"limit": limit}
    ).json()


def list_chat_messages(session_id: str, limit: int = 200) -> dict:
    """Lists messages in a chat session."""
    return get_client().get(
        f"/api/v1/chat/sessions/{session_id}/messages", params={"limit": limit}
    ).json()


def send_chat_message(session_id: str, content: str) -> dict:
    """Sends a message and returns the assistant response."""
    resp = get_client().post(
        f"/api/v1/chat/sessions/{session_id}/messages",
        json={"content": content},
        timeout=120.0,
    )
    resp.raise_for_status()
    return resp.json()

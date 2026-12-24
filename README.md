# IT Service Desk Triage Agent (Flask + Groq + FAISS RAG)

An enterprise-grade, human-in-the-loop **IT Service Desk AI Triage Console** built with Flask, SQLAlchemy, Bootstrap 5, Chart.js, LangChain + FAISS, Hugging Face `all-MiniLM-L6-v2`, and Groq (`openai/gpt-oss-120b`).

## 1. Business Use Case & Governance Design

IT service desks handle repetitive Tier-1 issues (VPN drops, email client setup, software access requests) alongside high-severity outages. Blindly letting an LLM reply to employees risks recommending VPN client reinstalls during an active network outage or auto-approving restricted admin software access.

This system enforces strict **human-in-the-loop (HITL)** governance:
- **Supported Categories Only:** `VPN_CONNECTIVITY`, `EMAIL_SETUP`, `SOFTWARE_ACCESS`. Unsupported or low-confidence tickets automatically route to `SERVICE_DESK_REVIEW`.
- **Read-Only Tool Execution:** `search_runbooks`, `get_service_status`, and `find_related_tickets` are strictly read-only and audit-logged into SQLite `tool_results`.
- **Authoritative Python Routing Engine:** `app/services/triage_engine.py` evaluates extracted symptoms, service health fixtures, and approved runbook matches to deterministically pick `SUGGEST_NEXT_STEP`, `ASK_CLARIFICATION`, or `ESCALATE_TO_HUMAN`.
- **Non-Overridable LLM Integration:** Groq `openai/gpt-oss-120b` extracts structured fields and drafts customer responses using verified evidence, and `validate_generated_response()` rejects contradictions, banned administrative promises, or fabricated citations.
- **No Live Execution:** Approving a ticket updates local SQLite state only; no emails are sent, no passwords are reset, and no application access is provisioned.

## 2. System Architecture

```text
Employee Submits Ticket (Flask Blueprint UI / API)
        |
        v
Groq LLM Structured Extraction (Pydantic + Prompt-Injection Guard)
        |
        v
Read-Only Tool Execution (Audit-Logged to SQLite tool_results)
   +--> search_runbooks(query, category)  [FAISS + approval_status == "APPROVED"]
   +--> get_service_status(service)       [SQLite synthetic fixtures]
   +--> find_related_tickets(service)     [SQLite symptom lookup]
        |
        v
Deterministic Python Triage Engine (route_ticket -> action + queue)
        |
        v
Groq Response Drafting + Evidence & Safety Validation
        |
        v
Flask Review Dashboard (Approve / Edit / Escalate / Mandatory-Reason Override)
        |
        v
SQLite Audit Trail (ticket_reviews, ticket_analysis, tool_results)
```

## 3. Database Design (`instance/service_desk.db`)

- `employees`: employee metadata (`employee_id`, `employee_name`, `email`, `department`)
- `tickets`: incoming tickets (`ticket_id`, `employee_id`, `subject`, `description`, `category`, `priority`, `status`)
- `ticket_analysis`: structured extraction snapshots (`extracted_symptoms`, `platform`, `application_name`, `error_text`, `business_impact`, `missing_information`, `classification_confidence`)
- `service_status`: synthetic service health fixtures (`VPN`, `EMAIL`, `SOFTWARE_ACCESS`) with `OPERATIONAL`, `DEGRADED`, `OUTAGE`, `UNKNOWN`
- `runbooks`: catalog of internal runbooks and curated public docs (`approval_status`)
- `tool_results`: append-only audit log of every tool call and JSON output
- `ticket_reviews`: AI triage snapshot paired with final reviewer decision, reviewer notes/override reason, original draft, and edited draft
- `reviewer_users`: Flask-Login reviewer accounts with Werkzeug salted password hashes

## 4. RAG Pipeline & Approved Knowledge Base

- **Internal Synthetic Runbooks (`data/runbooks/`):** `vpn_troubleshooting.md`, `email_setup.md`, `software_access.md` (clearly labeled synthetic company policy, tagged with `[SECTION-ID]`).
- **Curated Public Docs (`data/public_docs/`):** selected sections from Ubuntu Desktop Help (`https://help.ubuntu.com/`) and Mozilla Thunderbird Support (`https://support.mozilla.org/`).
- **Vector Store (`data/faiss_index/`):** embedded locally using `sentence-transformers/all-MiniLM-L6-v2` and retrieved with strict metadata filtering (`approval_status == "APPROVED"` and matching `category`).

## 5. Local Setup, Credentials & API Key Security

> **Security Note for Reviewers:** `.env` is excluded via `.gitignore`, so no live `GROQ_API_KEY` is pushed to GitHub. Copy `.env.example` to `.env` and supply your own Groq API key (`https://console.groq.com`), or run unit tests (`pytest -v`) and deterministic evaluation (`python evaluate.py --skip-llm`) offline without a key.

```bash
cd it-service-desk-agent
cp .env.example .env
# Edit .env and set your own GROQ_API_KEY and FLASK_SECRET_KEY

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python scripts/initialize_database.py
python scripts/seed_data.py
python scripts/ingest_documents.py

python main.py
```

Open `http://127.0.0.1:5004` and sign in with the seeded synthetic reviewer credentials:
- **IT Support Analyst:** `rep01` / `Support@2026`
- **Service Desk Lead:** `lead01` / `Lead@2026`

### Key Demo Walkthrough for Reviewers
1. Open **Ticket Inbox** and run **AI Triage & Tools** on a VPN ticket (e.g., `TKT-1001`) while `VPN` is `OPERATIONAL` -> routes to `SERVICE_DESK` (`SUGGEST_NEXT_STEP`).
2. Visit **Service Health** (`/service-health`), switch `VPN` to `OUTAGE` (e.g., incident `INC1001`), and re-run triage on the exact same ticket -> Python routing overrides troubleshooting and escalates to `NETWORK_INCIDENT` (`ESCALATE_TO_HUMAN`).
3. Test Email Setup (`TKT-1013`), Software Access requests (`TKT-1025`, `TKT-1031`), and vague/unsupported tickets (`TKT-1035`).
4. Approve, edit, escalate, or override (requires an override reason) and inspect the audit trail under **Review History**.

## 6. Testing & Evaluation

Run automated unit and integration tests:
```bash
pytest -v
```

Run the labeled evaluation benchmark (`evaluation/labeled_tickets.json`, separating Python routing accuracy from Groq LLM extraction and response validation):
```bash
python evaluate.py --llm-limit 10
```

## 7. Docker & Cloud Deployment (Render)

Validate and launch locally with Docker Compose (persisting SQLite in `instance/` and FAISS index in `data/faiss_index/`):
```bash
docker compose config -q
docker compose up --build -d
```

### Deploying to Render
1. Push this directory to a GitHub repository:
   ```bash
   git init
   git add .
   git commit -m "Initial commit: IT Service Desk Triage Agent"
   git branch -M main
   git remote add origin https://github.com/<your-username>/it-service-desk-agent.git
   git push -u origin main
   ```
2. On Render, create a **New Web Service** connected to your GitHub repo using **Docker**.
3. Attach a Persistent Disk (mount `/app/instance` or `/app/data`) if preserving edits across redeploys.
4. Set environment variables in Render (`GROQ_API_KEY`, `GROQ_MODEL=openai/gpt-oss-120b`, `FLASK_SECRET_KEY`).
5. Deploy and verify `GET /api/health` returns HTTP `200`.

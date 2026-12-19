# JobPilot AI — Multimodal AI Job Application Agent

**JobPilot AI** is a production-quality, multi-agent job application automation web application built with **React + Tailwind CSS + Vite**, **FastAPI + PyMongo + MongoDB**, **LangGraph**, **PyMuPDF**, **Playwright + BeautifulSoup**, and the official **Gmail API (OAuth 2.0)**.

It automates applying for **AI / Machine Learning** and **Software Developer** roles via personalized, human-sounding professional emails — while keeping the user strictly in control with explicit preview & approval before anything is sent.

---

## Key Features

- **Simple 2-Step Setup**: Connect one or more Gmail accounts via Google OAuth 2.0 and upload your two PDF resumes (**AI / ML Resume** and **Software Developer Resume**) once.
- **Multimodal Job Ingestion**: Paste messy unstructured text (LinkedIn, Naukri, Indeed, ChatGPT, Claude, emails), upload up to 8 screenshots (`PNG/JPG/JPEG/WEBP`), provide public job URLs, or **combine all three** in a single submission.
- **5-Agent LangGraph Pipeline**:
  1. **Multimodal Input Processing Agent** — Vision LLM (Gemini/OpenAI) with optional PaddleOCR/Tesseract fallback + BeautifulSoup/Playwright scraping + deduplication + prompt-injection defense.
  2. **Job Information Extraction Agent** — Structured JSON output without inventing missing fields; flags uncertain fields and portal-only postings.
  3. **Resume Analysis & Automatic Selection Agent** — Scores **both** resumes against required/preferred skills, role domain, projects, and education; explains selection and requests confirmation if scores are close.
  4. **Company Research & Email Verification Agent** — Verifies extracted HR/careers emails, inspects official careers/contact pages when needed, shows evidence, and **never invents emails**.
  5. **Professional Email Generation Agent** — Writes concise (120–180 words) natural emails grounded strictly in the selected resume, runs automated quality checks (with retry loop), and appends editable signature with clickable **LinkedIn**, **GitHub**, and **LeetCode** links.
- **Human-in-the-Loop Approval**: Preview HTML and plain-text email, edit subject/body/recipient, switch resumes (auto-regenerates email), check duplicate warnings, and explicitly approve before sending via Gmail API with the selected PDF attached.
- **Application Tracker & Follow-up Architecture**: Search, filter by AI/Software track or status, inspect agent execution traces, detect duplicates, block accidental double-sending, and draft polite follow-up emails for approval.
- **Security Hardened**: Encrypted refresh tokens (Fernet), HMAC-signed OAuth state (CSRF protection), PDF/image magic-byte & size validation, SSRF protection for URL scraping, strict HTML escaping, prompt-injection delimiter neutralization, and rate limiting.

---

## Architecture Overview

```text
job search/
├── .env.example                 # Environment variables template
├── docs/
│   ├── GOOGLE_CLOUD_SETUP.md    # Step-by-step Gmail OAuth 2.0 setup
│   └── API_REFERENCE.md         # Full REST API reference
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI entry point
│   │   ├── core/                # Config, DB, security, rate limit, logging
│   │   ├── models/models.py     # MongoDB collections & document builders
│   │   ├── schemas/schemas.py   # Pydantic request/response & LLM schemas
│   │   ├── services/            # LLM, PyMuPDF, Vision/OCR, Scraper, Gmail, Research, Quality, Celery
│   │   ├── agents/              # LangGraph 5-agent workflow & prompt templates
│   │   └── api/                 # REST routers
│   ├── tests/                   # Comprehensive pytest suite (against MongoDB)
│   ├── requirements.txt
│   └── run.py
└── frontend/
    ├── src/
    │   ├── api/client.js        # API client wrapper
    │   ├── context/             # Theme (Light/Dark) & Toast notifications
    │   ├── components/          # Sidebar, Header, EmailPreviewPanel, ResumeDropzone, AgentTimeline, etc.
    │   └── pages/               # Dashboard, NewApplication, AllApplications, ResumeManager, GmailSettings, ProfileSettings
    └── package.json
```

---

## Quick Start

### 1. Configure Environment Variables

Copy `.env.example` to `.env` in the project root:

```powershell
Copy-Item .env.example .env
```

Generate a strong `TOKEN_ENCRYPTION_KEY` and `SECRET_KEY`:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Configure in `.env`:
- `MONGODB_URI` — MongoDB connection string (local default: `mongodb://localhost:27017`, or MongoDB Atlas `mongodb+srv://...`).
- `MONGODB_DB_NAME` — database name (default: `jobpilot_ai`).
- `GEMINI_API_KEY` (recommended for multimodal screenshot + text LLM), and/or `GROQ_API_KEY`, `OPENAI_API_KEY`.
- `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` — follow [docs/GOOGLE_CLOUD_SETUP.md](docs/GOOGLE_CLOUD_SETUP.md).

### 2. Backend Setup (FastAPI + MongoDB)

```powershell
cd backend
pip install -r requirements.txt

# Optional: install Chromium for dynamic JS job page extraction
playwright install chromium

# Start FastAPI server (indexes & default profile are created automatically in MongoDB)
# http://localhost:8000 | Swagger: http://localhost:8000/docs
python run.py
```

### 3. Frontend Setup (React + Tailwind CSS + Vite)

```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** in your browser.

---

## Running Tests

```powershell
cd backend
pytest -v tests/test_api_and_agents.py
```

To verify frontend production build:

```powershell
cd frontend
npm run build
```

---

## Important Behavior Notes

- **Unconfigured Integrations**: If `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` are missing, JobPilot AI clearly displays that Gmail OAuth requires configuration and disables live sending until configured. It never fakes sending emails.
- **MongoDB Indexes & Collections**: On startup, the backend automatically creates indexes and unique constraints across `users`, `gmail_accounts`, `resumes`, `job_applications`, `email_drafts`, `follow_up_logs`, and `counters`.
- **Access Controls**: Playwright/BeautifulSoup only fetch publicly accessible job pages and never attempt to bypass logins, CAPTCHAs, or bot walls. When a page is restricted, the UI asks you to paste text or upload screenshots.
- **Strict User Approval**: No email is ever sent automatically without explicit user confirmation (`explicit_approval: true`).

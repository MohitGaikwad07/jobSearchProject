# JobPilot AI — API Reference

Interactive OpenAPI/Swagger documentation is automatically served at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Health & Configuration
- `GET /api/health` — Backend & database health check.
- `GET /api/config/status` — Readiness status for Gmail OAuth, uploaded resumes, LLM providers, vision model, Playwright, and MongoDB database name/dialect.

## Authentication (Optional Strict Mode)
- `POST /api/auth/login` — Authenticate with email/password when `REQUIRE_AUTH=true`.
- `GET /api/auth/me` — Get current user profile.
- `POST /api/auth/session` — Bootstrap default local user session.

## Profile
- `GET /api/profile` — Fetch editable user profile (name, education, skills, LinkedIn/GitHub/LeetCode URLs, signature template).
- `PUT /api/profile` — Update user profile & signature template.

## Gmail OAuth 2.0
- `GET /api/gmail/status` — Check OAuth configuration, redirect URI, requested scopes, and connected accounts.
- `GET /api/gmail/accounts` — List all connected Gmail accounts.
- `GET /api/gmail/oauth/url` — Generate HMAC-signed Google OAuth 2.0 authorization URL.
- `GET /api/gmail/oauth/callback` — Handle OAuth callback, encrypt refresh token, and save account.
- `POST /api/gmail/accounts/{account_id}/default` — Set default sender Gmail account.
- `DELETE /api/gmail/accounts/{account_id}` — Revoke token and disconnect Gmail account.

## Resume Manager
- `GET /api/resumes` — List uploaded resumes with extracted text and metadata.
- `POST /api/resumes/upload` — Multipart upload (`resume_type`: `ai` or `software`, `file`: PDF). Validates PDF magic bytes & size, parses via PyMuPDF, stores securely.
- `GET /api/resumes/{resume_id}` — Get resume details and parsed metadata.
- `GET /api/resumes/{resume_id}/download` — Download stored PDF.
- `DELETE /api/resumes/{resume_id}` — Delete resume record and stored PDF.

## Applications & LangGraph Multi-Agent Pipeline
- `GET /api/dashboard/stats` — KPI counts + 8 most recent applications.
- `POST /api/applications/analyze` — Multipart submission (`pasted_text`, `urls_text`, `screenshots[]`). Runs all 5 LangGraph agents and saves draft application (`Pending Approval`).
- `GET /api/applications?search=&role_category=&status=` — Search & filter application tracker.
- `GET /api/applications/{id}` — Full application detail, duplicate warning, agent trace, draft, follow-up logs.
- `PATCH /api/applications/{id}` — Update metadata, status, or notes.
- `DELETE /api/applications/{id}` — Delete application record.
- `POST /api/applications/{id}/follow-up/draft` — Generate a polite follow-up email draft for approval (enforces `MAX_FOLLOW_UPS_PER_APPLICATION`).

## Email Drafts, Approval & Sending
- `PUT /api/applications/{id}/draft` — Save edited subject, body, recipient, or sender email; re-runs quality checks and safe HTML rendering.
- `POST /api/applications/{id}/switch-resume` — Switch attached resume and optionally regenerate personalized email.
- `POST /api/applications/{id}/regenerate` — Regenerate draft email with quality checks.
- `POST /api/applications/{id}/cancel` — Cancel application (`Cancelled`).
- `POST /api/applications/{id}/approve-send` — **Requires `explicit_approval: true`**. Sends MIME HTML + plain text + PDF attachment via Gmail API, blocks duplicates by default, stores Gmail message ID and timestamp.

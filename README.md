# Resume Intelligence Studio

A FastAPI resume-review app using Cloudflare Workers AI, optional Tavily search, temporary in-memory browser sessions, and optional Brevo email.

## Before deploying
- Configure secrets in your hosting provider (never commit `.env`).
- Use HTTPS and set `COOKIE_SECURE=true`.
- The app supports text-based PDFs and DOCX files. Scanned PDFs need OCR and are not supported.
- Optimized resumes use the supplied LaTeX template's A4 page size, Helvetica styling, blue section headings, compact bullets, footer, and clickable links without copying its sample personal details.
- Generated PDF and LaTeX source are held in memory for download/email. PDF/DOCX links are extracted and preserved in the rewrite and generated files.
- Job-detail searches use DDGS by default and prefer Tavily when `TAVILY_API_KEY` is configured; search results are shown as source-linked suggestions that users should verify.
- ATS estimates use fixed category weights (role alignment, skills/keywords, projects/experience, impact, and structure); the displayed total is their sum. Scores are heuristic and can differ from ChatGPT or proprietary ATS systems, especially when the target job description differs or is omitted.
- Resume emails include the complete report, job-search results, score breakdown, optimized resume text, and attached PDF/LaTeX source.
- Company suggestions are research leads, not confirmed openings.
- The daily quota is five analyses per browser session. Session results and quotas are memory-only; they expire after 30 minutes or when the service restarts.
- The service does not create a database or save uploaded resumes or generated files to persistent disk. Responses are marked `no-store`; uploads are limited to 10 MB and multipart buffers are temporary.
- At most eight active sessions are kept in memory. Run one web-service process; additional workers do not share session data.
- Cloudflare account ID and API token are required for resume analysis. Tavily credentials are optional (DDGS is the no-key search fallback); Brevo credentials enable email delivery.
- This is a small-app starter. Before handling sensitive/high-volume traffic, add a reverse-proxy rate limit, monitoring, backups, and a privacy/data-retention policy.

## Local setup (Windows PowerShell)
```powershell
# Run these commands from the project directory.
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN in .env.
# TAVILY_API_KEY and BREVO_API_KEY/BREVO_SENDER_EMAIL enable optional features.
uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```

The interactive terminal workflow is available separately with `python main.py`.

## Tests
```powershell
python -m unittest discover -s tests -v
```

## Deploy
For Render, create a Python web service. Build command: `pip install -r requirements.txt`. Start command: `PYTHONDONTWRITEBYTECODE=1 uvicorn app:app --host 0.0.0.0 --port $PORT` (one process). Set `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` in the service dashboard; set optional Tavily/Brevo settings only if those integrations are used. Set `COOKIE_SECURE=true`. No persistent disk or SQLite database is needed. Generated files and session quotas are temporary and are lost after the 30-minute session timeout or a service restart/sleep.

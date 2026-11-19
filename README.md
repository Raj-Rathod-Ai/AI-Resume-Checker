# Resume Intelligence Studio

Resume Intelligence Studio is a Python application for reviewing resumes, comparing them with target roles, and producing an ATS-friendly rewrite with downloadable documents. The browser application uses FastAPI and Cloudflare Workers AI. Optional integrations provide job-detail search through Tavily or DuckDuckGo Search (DDGS), and report delivery through Brevo.

> **Important:** The ATS score is an evidence-based estimate produced by this application. It is not an output from a proprietary applicant-tracking system and does not guarantee an interview or job match.

## Contents

- [Features](#features)
- [Technology stack](#technology-stack)
- [Repository structure](#repository-structure)
- [Architecture](#architecture)
- [Web application](#web-application)
- [LangGraph command-line workflow](#langgraph-command-line-workflow)
- [Tools and integrations](#tools-and-integrations)
- [Configuration](#configuration)
- [Run locally](#run-locally)
- [API reference](#api-reference)
- [Tests](#tests)
- [Deployment](#deployment)
- [Limitations and operational notes](#limitations-and-operational-notes)
- [Security and privacy](#security-and-privacy)
- [Potential next improvements](#potential-next-improvements)

## Features

- Upload a text-based PDF or DOCX resume.
- Extract resume text, including links embedded in PDF annotations and DOCX hyperlinks.
- Review strengths, issues, practical improvements, skills, and suggested role titles.
- Compare a resume with an optional job title and job description.
- Calculate a weighted score from five categories: target alignment (25), skills and keywords (25), project evidence (20), quantified impact (15), and structure/readability (15).
- Search for job-role context using Tavily when configured, with DDGS as a no-key fallback.
- Rewrite resumes without intentionally adding unsupported credentials, experience, skills, or achievements.
- Preserve original source URLs and place them together in one final PROJECT LINKS section.
- Preview the optimized resume in the browser and download a PDF or LaTeX source file.
- Email the report and generated files through Brevo when configured.
- Keep analysis state in short-lived, in-memory browser sessions rather than writing uploaded resumes to application storage.

## Technology stack

| Area | Technology | Purpose |
| --- | --- | --- |
| Web API | FastAPI, Uvicorn | HTTP routes, multipart uploads, and ASGI serving |
| AI model | Cloudflare Workers AI | Resume analysis and rewrite generation |
| AI orchestration | LangChain, LangGraph | Model calls, tools, and the optional multi-stage CLI workflow |
| Resume input | pypdf, python-docx | Read PDF and DOCX content and extract hyperlinks |
| Resume output | ReportLab | Generate the web application's PDF in memory |
| Resume output | Python string/template generation | Create downloadable LaTeX source |
| Web search | Tavily, DDGS | Retrieve role and job-detail search results |
| Email | Brevo HTTP API, httpx | Send report emails and file attachments |
| Configuration | python-dotenv | Load local environment variables |
| Tests | unittest, FastAPI TestClient | Regression tests for parsing, endpoints, outputs, search, and email |

## Repository structure

The project is intentionally compact. The FastAPI page and its embedded browser UI live in app.py, while model tools and the separate LangGraph command-line workflow are split into focused modules.

~~~text
AI-Resume-Checker-ready/
├── .env.example                    # Environment variable template (no secrets)
├── .gitignore                      # Local files, virtual environments, and outputs
├── README.md                       # Project, setup, architecture, and operations guide
├── agents.py                       # LangGraph agent-node prompts and model calls
├── app.py                          # FastAPI web app, UI, parsing, scoring, and exports
├── brevo_mail.py                   # Email report rendering and Brevo API integration
├── langgraph_workflow.py            # LangGraph StateGraph and tool routing
├── main.py                         # Interactive terminal entry point for the graph workflow
├── requirements.txt                # Python runtime dependencies
├── tools.py                        # LangChain tools and Cloudflare model configuration
└── tests/
    ├── test_email_report.py         # Brevo payload and attachment coverage
    ├── test_job_search.py           # Search-result parsing and DDGS fallback
    ├── test_report_normalization.py # Report normalization, scoring, API/session coverage
    └── test_resume_links.py         # PDF/DOCX/LaTeX hyperlink preservation
~~~

## Architecture

### Web application request flow

~~~mermaid
flowchart TD
    A[Browser UI] --> B[FastAPI app.py]
    B --> C[Validate upload and session quota]
    C --> D[Extract PDF or DOCX text]
    D --> E[Extract and normalize source URLs]
    E --> F[Optional role search]
    F --> G[Cloudflare Workers AI]
    G --> H[Normalize report and weighted score]
    H --> I[Preserve source links in final section]
    I --> J[Generate PDF and LaTeX in memory]
    J --> K[Store result in browser session]
    K --> L[Browser preview and downloads]
    K --> M[Optional Brevo email]
~~~

1. The browser submits a PDF/DOCX file and optional role details to POST /api/analyze.
2. FastAPI validates file size and the short-lived session, then extracts text. PDF annotations and DOCX hyperlink relationships are inspected in addition to visible document text.
3. When a target title or job description is supplied, the application searches for role context. Search results are displayed as links and should be verified by the user.
4. The Cloudflare model returns a structured analysis and optimized resume. The application normalizes the response, validates score categories, and retries incomplete model output.
5. The total ATS estimate is calculated from the five normalized category scores. The uploaded resume is the source of truth for links: original URLs are moved into one final PROJECT LINKS section.
6. ReportLab creates a PDF byte stream, and the LaTeX renderer creates source text. Both are held in memory for session-scoped downloads.
7. The browser renders the report and the percentage-driven green score ring. PDF and LaTeX download actions are grouped below the optimized resume preview.
8. The user may submit an email address to send the report and attachments through Brevo.

### LangGraph command-line workflow

The terminal entry point is a separate workflow from the FastAPI web application:

~~~mermaid
flowchart TD
    A[main.py input loop] --> B[check_resume agent]
    B -->|tool call| C[check_tools ToolNode]
    C --> B
    B -->|continue| D[review_resume agent]
    D -->|tool call| E[review_tools ToolNode]
    E --> D
    D -->|continue| F[write_resume agent]
    F -->|tool call| G[write_tools ToolNode]
    G --> F
    F -->|continue| H[final agent]
    H --> I[END]
~~~

- agents.py defines the resume analysis, job-description review, resume-writing, and final-response nodes.
- langgraph_workflow.py connects those nodes with StateGraph, MessagesState, ToolNode, and tools_condition.
- tools.py binds the LangChain tools to the configured Cloudflare model.
- main.py keeps terminal conversation history and invokes the compiled graph until the user types exit or quit.

The web API does not call this graph. It uses the model and web-search tool directly for a single request/response flow. The two entry points share the AI tool module but have different orchestration and file-generation behavior.

## Web application

### Resume scoring

The web score is based on five categories whose maximum weights total 100 points:

| Category | Maximum |
| --- | ---: |
| Target alignment | 25 |
| Skills and keywords | 25 |
| Experience and project evidence | 20 |
| Quantified impact | 15 |
| Structure and readability | 15 |
| **Total** | **100** |

Each category is normalized to its allowed range. The displayed total is the sum of the category scores, not an unrelated model-generated total. If a complete category breakdown is unavailable, the application labels the score as an uncalibrated model estimate.

### Resume documents and links

- The PDF is created with ReportLab, uses A4 page layout, and includes clickable HTTP/HTTPS links.
- The .tex endpoint returns LaTeX source using a single-column, Helvetica-based template, blue section headings, compact bullets, and hyperref links.
- Source URLs detected in the original resume are consolidated into the final PROJECT LINKS section. The application does not rely on links invented by the rewrite model.
- Markdown headings, bold markers, and Markdown link syntax are cleaned before the browser preview and document exports.
- Email delivery through Brevo attaches the PDF and a plain-text copy of the LaTeX source named `optimized_resume_latex.txt`. Brevo accepts `.txt` but rejects `.tex`; the browser download remains `optimized_resume.tex`.
- Generated web files are served from memory and are available only while the browser session remains active.

### Session behavior

- Maximum upload size defaults to 10 MB and can be changed with MAX_UPLOAD_MB.
- At most eight active browser sessions are held in memory per process.
- A session expires after two hours of inactivity by default. Set `SESSION_TTL_SECONDS` to change the timeout (minimum 60 seconds).
- The web interface allows up to five analyses per browser session per day.
- Run one Uvicorn worker and one application instance unless session state is moved to shared storage. Multiple workers or instances have separate in-memory session stores and can return `401` on downloads or email when a request reaches a process without the original report.

## LangGraph command-line workflow

Run the optional interactive workflow with:

~~~bash
python main.py
~~~

This workflow is a chat-style graph, not the browser upload interface. The model may call the registered tools based on the conversation. The document tools in tools.py are independent of the web application's in-memory PDF and LaTeX endpoints; the Word and PDF CLI tools write their output files into the current working directory.

## Tools and integrations

### LangChain tool registry (tools.py)

| Tool | Purpose |
| --- | --- |
| get_latest_information | Search job and career information through Tavily or DDGS |
| analyze_resume | Review skills, experience, education, projects, strengths, weaknesses, and readability |
| calculate_ats_score | Ask the model for an estimated ATS score, breakdown, gaps, and improvements |
| suggest_resume_improvements | Compare a resume with a job description and recommend concrete edits |
| resume_quality_score | Evaluate general resume quality |
| count_resume_words | Count words, characters, and non-empty lines |
| generate_latex_resume | Return LaTeX source for an optimized resume |
| generate_word_resume | Optimize and save a DOCX file |
| generate_pdf_resume | Optimize and save a PDF file |

The LangGraph workflow can route tool calls through ToolNode. The web application currently uses get_latest_information and the shared model directly, while creating its PDF/LaTeX outputs with the dedicated in-memory functions in app.py.

### External services

- **Cloudflare Workers AI** — required for AI analysis. Configure an account ID, API token, and optionally a model name.
- **Tavily** — optional search provider. If a usable Tavily result is not returned, the tool falls back to DDGS.
- **DDGS** — no-key search fallback through the ddgs Python package.
- **Brevo** — optional email delivery provider. It is used only when a user asks to email the report and valid Brevo credentials are configured.
- **Render** — one example hosting target. Any ASGI host that supports the app's environment and single-process session model can be used.

### Environment variables

Copy .env.example to .env and fill in the values required for your deployment.

| Variable | Required | Description |
| --- | --- | --- |
| CLOUDFLARE_ACCOUNT_ID | Yes | Cloudflare account used by Workers AI |
| CLOUDFLARE_API_TOKEN | Yes | Token with access to the configured Workers AI model |
| CLOUDFLARE_MODEL | No | Model identifier; defaults to @cf/qwen/qwen3-30b-a3b-fp8 |
| TAVILY_API_KEY | No | Enables Tavily search; DDGS remains the fallback |
| BREVO_API_KEY | No | Enables sending report emails |
| BREVO_SENDER_EMAIL | For email | Verified sender address configured in Brevo |
| BREVO_SENDER_NAME | No | Sender display name; defaults to Resume Intelligence Studio |
| MAX_UPLOAD_MB | No | Maximum upload size in MB; defaults to 10 |
| COOKIE_SECURE | Production | Set to true when serving over HTTPS |

Never commit .env or real API credentials. Keep the example file limited to empty placeholders and safe defaults.

## Configuration

### Python requirements

- Python 3.10 or newer is recommended.
- Install the packages from requirements.txt.
- The dependency file uses compatible version ranges rather than a fully locked dependency set. For reproducible production deployments, consider adding a tested lock file.

### Run locally

#### macOS / Linux

~~~bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add Cloudflare credentials.
uvicorn app:app --host 127.0.0.1 --port 8000 --reload
~~~

#### Windows PowerShell

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env and add Cloudflare credentials.
uvicorn app:app --host 127.0.0.1 --port 8000 --reload
~~~

Open http://127.0.0.1:8000 in your browser.

The browser app needs CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN. Tavily and Brevo are optional.

## API reference

| Method | Path | Description |
| --- | --- | --- |
| GET | / | Serve the browser application and create/reuse a short-lived session cookie |
| POST | /api/analyze | Accept a multipart resume upload plus optional job_title and job_description fields |
| GET | /api/resume.pdf | Download the generated PDF for the current browser session |
| GET | /api/resume.tex | Download the generated LaTeX source for the current browser session |
| POST | /api/email | Email the report and generated attachments to the submitted address |

POST /api/analyze expects a multipart form with:

- resume_file: required .pdf or .docx file.
- job_title: optional target role.
- job_description: optional job description text.

POST /api/email expects JSON:

~~~json
{"email": "candidate@example.com"}
~~~

The download routes use the session cookie created by GET /. They return 401 when the session is missing or expired and 404 when no corresponding document has been generated.

## Tests

Run the standard-library unittest suite from the repository root:

~~~bash
python -m unittest discover -s tests -v
~~~

The tests cover:

- Report field normalization, score bounds, and weighted score calculation.
- Upload-size rejection and expired-session handling.
- Resume PDF and DOCX text extraction, including embedded hyperlinks.
- Clickable URL output in generated PDF and LaTeX.
- Job-search result normalization and DDGS fallback behavior.
- Brevo email HTML and PDF/LaTeX attachment construction.
- Resume source-link preservation and the browser's score/download UI.

The suite uses mocks for the model and external services; a live Cloudflare, Tavily, or Brevo account is not needed to run those tests. Run tests after changing scoring rules, file parsing, prompts, integrations, or API behavior.

## Deployment

### Render example

1. Create a Python web service connected to this repository.
2. Build command: pip install -r requirements.txt
3. Start command:

~~~bash
PYTHONDONTWRITEBYTECODE=1 uvicorn app:app --host 0.0.0.0 --port $PORT
~~~

4. Configure CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN as service environment variables.
5. Add TAVILY_API_KEY and the Brevo settings only when those integrations are needed.
6. Set the Render health check path to `/health`; the endpoint returns a small JSON readiness response.
7. Set COOKIE_SECURE=true when the service is behind HTTPS.
8. Run one application process unless session state is moved to shared storage.

No persistent disk or database is required for the web app's current session-based flow. Uploaded bytes and generated outputs remain in memory, and state is cleared when a session expires or the process restarts.

## Limitations and operational notes

- Scanned/image-only PDFs are not OCR'd. Upload a text-based PDF or DOCX.
- The score is a heuristic estimate. Real ATS products use different parsing, ranking, and employer-specific configurations.
- Search results and company leads are research starting points, not verified job openings.
- Search results depend on the configured provider and network availability.
- Browser sessions, quotas, and generated file bytes are process-local and not shared across workers or service instances.
- The CLI graph and browser UI are separate entry points and do not share a durable conversation or file store.
- The CLI Word/PDF tools write files to the current working directory; the web PDF generator uses in-memory output.
- There is no database, persistent resume history, account system, background task queue, or OCR pipeline.

## Security and privacy

- Keep Cloudflare, Tavily, and Brevo credentials in environment variables or the hosting provider's secret manager.
- The app sets Cache-Control: no-store on HTTP responses and uses an HTTP-only, same-site session cookie.
- Set COOKIE_SECURE=true in production when HTTPS is enabled.
- Configure a reverse-proxy/WAF rate limit and request-size limits before exposing the service to untrusted traffic.
- Add a published privacy policy and retention statement before processing real candidate data at scale.
- Provider exception messages are logged server-side and are no longer returned in the analysis and email API error responses.

## Potential next improvements

The current codebase is a compact starter. The highest-value next steps are:

1. Move the in-memory session store to Redis or another shared TTL store before scaling beyond one process.
2. Add automated dependency scanning and a CI workflow that runs the unittest suite.
3. Add an OCR option for scanned resumes, with explicit user consent.
4. Improve metrics, rate limiting, and operational alerts.
5. Add a dedicated resume-domain test set for edge cases such as multiple links per line, malformed URLs, and unusual PDF annotations.
6. Unify the scoring definitions used by the browser API and the optional LangGraph tool workflow.

## License

No license file is currently included. Add a LICENSE file before distributing or reusing the project under an open-source license.

import os
import base64
import re
from html import escape
from urllib.parse import urlsplit

import httpx
from dotenv import load_dotenv

load_dotenv()

WEB_URL_PATTERN = re.compile(r"""https?://[^\s<>"']+""", re.IGNORECASE)


def send_resume_email(
    recipient: str,
    report: dict,
    pdf_bytes: bytes,
    optimized_text: str,
    latex_source: str | None = None,
):
    """Send the complete resume report with generated PDF and LaTeX source."""

    api_key = os.getenv("BREVO_API_KEY")
    sender_email = os.getenv("BREVO_SENDER_EMAIL")
    sender_name = os.getenv("BREVO_SENDER_NAME", "Resume Intelligence Studio")

    if not api_key:
        raise RuntimeError("BREVO_API_KEY is missing.")
    if not sender_email:
        raise RuntimeError("BREVO_SENDER_EMAIL is missing.")
    if not pdf_bytes:
        raise RuntimeError("The generated PDF was not found.")

    def safe(value):
        return escape(str("" if value is None else value))

    def linkify_resume(value):
        text = str(value or "")
        parts = []
        position = 0
        for match in WEB_URL_PATTERN.finditer(text):
            raw_url = match.group(0)
            url = raw_url.rstrip(".,;:!?")
            suffix = raw_url[len(url):]
            parsed_url = urlsplit(url)
            parts.append(safe(text[position:match.start()]))
            if parsed_url.scheme.lower() in {"http", "https"} and parsed_url.netloc:
                parts.append(
                    f'<a href="{safe(url)}" target="_blank" rel="noopener noreferrer">{safe(url)}</a>'
                )
            else:
                parts.append(safe(url))
            parts.append(safe(suffix))
            position = match.end()
        parts.append(safe(text[position:]))
        return "".join(parts).replace("\r\n", "\n").replace("\n", "<br>")

    def bullets(items, empty_message):
        if not items:
            return f"<p>{safe(empty_message)}</p>"
        return "<ul>" + "".join(
            f"<li>{safe(item)}</li>" for item in items
        ) + "</ul>"

    score_rows = "".join(
        "<tr>"
        f"<td>{safe(item.get('label'))}</td>"
        f"<td>{safe(item.get('score'))}/{safe(item.get('maximum'))}</td>"
        f"<td>{safe(item.get('rationale'))}</td>"
        "</tr>"
        for item in (report.get("score_breakdown") or {}).values()
        if isinstance(item, dict)
    )
    score_breakdown_html = (
        "<table style=\"width:100%;border-collapse:collapse\">"
        "<thead><tr><th align=\"left\">Category</th><th align=\"left\">Score</th>"
        "<th align=\"left\">Evidence</th></tr></thead>"
        f"<tbody>{score_rows}</tbody></table>"
        if score_rows
        else "<p>Category breakdown unavailable for this report.</p>"
    )

    companies_html = ""
    for company in report.get("companies") or []:
        if not isinstance(company, dict):
            continue
        company_name = safe(company.get("company") or company.get("name"))
        role = safe(company.get("role") or company.get("title"))
        rationale = safe(company.get("rationale") or company.get("reason"))
        source_note = safe(company.get("source_note") or company.get("source"))
        companies_html += (
            f"<li><b>{company_name}</b>"
            f"{f' — {role}' if role else ''}"
            f"{f'<br>{rationale}' if rationale else ''}"
            f"{f'<br><small>{source_note}</small>' if source_note else ''}</li>"
        )
    if not companies_html:
        companies_html = "<li>No company leads were returned.</li>"

    job_search_html = ""
    for result in report.get("job_search_results") or []:
        if not isinstance(result, dict):
            continue
        url = safe(result.get("url"))
        title = safe(result.get("title") or url)
        summary = safe(result.get("summary"))
        job_search_html += (
            f'<li><a href="{url}" target="_blank" rel="noopener noreferrer">{title}</a>'
            f"{f'<br>{summary}' if summary else ''}</li>"
        )
    if not job_search_html:
        job_search_html = f"<li>{safe(report.get('job_search_status') or 'No web search results were returned.')}</li>"

    resume_html = linkify_resume(optimized_text)
    body_html = f"""
    <div style="font-family:Arial,sans-serif;color:#14243a;line-height:1.6">
      <h1 style="color:#2563eb">Your resume analysis</h1>
      <h2>Estimated ATS readiness: {safe(report.get('ats_score', 'N/A'))}/100</h2>
      <p>{safe(report.get('score_explanation'))}</p>
      <h3>Score breakdown</h3>{score_breakdown_html}
      <h3>Target job title</h3><p>{safe(report.get('job_title')) or 'Not provided'}</p>
      <h3>Job description</h3>
      <p style="white-space:pre-wrap">{safe(report.get('job_description')) or 'Not provided'}</p>
      <h3>Job-detail search results</h3>
      <p>{safe(report.get('job_search_status'))}</p>
      <ul>{job_search_html}</ul>
      <h3 style="color:#15803d">What is working</h3>
      {bullets(report.get('good_points'), 'No strengths were returned.')}
      <h3 style="color:#dc2626">Problems to address</h3>
      {bullets(report.get('problems'), 'No problems were returned.')}
      <h3 style="color:#a16207">Recommended improvements</h3>
      {bullets(report.get('improvements'), 'No improvements were returned.')}
      <h3>Skills identified</h3>
      {bullets(report.get('skills'), 'No skills were returned.')}
      <h3>Best-fit roles</h3>
      {bullets(report.get('best_fit_titles'), 'No role matches were returned.')}
      <h3>Suggested companies to research</h3><ul>{companies_html}</ul>
      <h2>Optimized resume</h2>
      <div style="white-space:pre-wrap;overflow-wrap:anywhere;border:1px solid #d7e2ef;padding:16px">{resume_html}</div>
      <p>The optimized resume is attached as a PDF{f' and a plain-text copy of the LaTeX source (optimized_resume_latex.txt)' if latex_source else ''}. Company suggestions and search results are leads; verify job details on the linked source sites. The ATS score is an estimate, not a result from a proprietary ATS.</p>
    </div>
    """

    attachments = [{
        "name": "optimized_resume.pdf",
        "content": base64.b64encode(pdf_bytes).decode("ascii")
    }]
    if latex_source:
        attachments.append({
            "name": "optimized_resume_latex.txt",
            "content": base64.b64encode(latex_source.encode("utf-8")).decode("ascii"),
        })

    payload = {
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": recipient}],
        "subject": f"Your Resume Analysis - Estimated ATS Readiness {safe(report.get('ats_score', 'N/A'))}/100",
        "htmlContent": body_html,
        "attachment": attachments
    }

    headers = {
        "api-key": api_key,
        "Content-Type": "application/json",
        "accept": "application/json"
    }

    with httpx.Client(timeout=30) as client:
        response = client.post(
            "https://api.brevo.com/v3/smtp/email",
            headers=headers,
            json=payload
        )

    if response.status_code not in (200, 201, 202):
        raise RuntimeError(f"Brevo API error ({response.status_code}): {response.text}")
    return response.json() if response.text else {"ok": True}

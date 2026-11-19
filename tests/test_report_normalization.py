import io
import json
import unittest
import time
from types import SimpleNamespace
from unittest.mock import Mock, patch

import app as app_module
from fastapi.testclient import TestClient
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate
from pypdf import PdfReader

normalize_analysis_report = app_module.normalize_analysis_report


class AnalysisReportNormalizationTests(unittest.TestCase):
    def test_expired_session_is_removed_from_memory(self):
        sid = app_module.create_session()
        with app_module.SESSION_LOCK:
            app_module.SESSIONS[sid]["last_access"] = (
                time.monotonic() - app_module.SESSION_TTL_SECONDS - 1
            )
        client = TestClient(app_module.app)
        client.cookies.set("resume_session", sid)

        response = client.get("/api/resume.pdf")

        self.assertEqual(response.status_code, 401)
        self.assertNotIn(sid, app_module.SESSIONS)

    def test_email_endpoint_requires_the_existing_analysis_session(self):
        client = TestClient(app_module.app)

        response = client.post(
            "/api/email",
            json={"email": "person@example.com"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.json()["detail"],
            "Session unavailable. Refresh the page.",
        )

    def test_expired_email_session_is_rejected_before_email_delivery(self):
        sid = app_module.create_session()
        with app_module.SESSION_LOCK:
            app_module.SESSIONS[sid]["last_access"] = (
                time.monotonic() - app_module.SESSION_TTL_SECONDS - 1
            )
        client = TestClient(app_module.app)
        client.cookies.set("resume_session", sid)

        response = client.post(
            "/api/email",
            json={"email": "person@example.com"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.json()["detail"],
            "Session expired. Refresh the page.",
        )
        self.assertNotIn(sid, app_module.SESSIONS)

    def test_home_cookie_uses_the_configured_session_timeout(self):
        client = TestClient(app_module.app)

        response = client.get("/")

        self.assertEqual(response.status_code, 200)
        cookie = response.headers["set-cookie"].lower()
        self.assertIn("resume_session=", cookie)
        self.assertIn("httponly", cookie)
        self.assertIn("samesite=lax", cookie)
        self.assertIn(
            f"max-age={app_module.SESSION_TTL_SECONDS}",
            cookie,
        )

    def test_health_endpoint_and_head_probe_return_successful_responses(self):
        client = TestClient(app_module.app)

        health_response = client.get("/health")
        head_response = client.head("/")

        self.assertEqual(health_response.status_code, 200)
        self.assertEqual(
            health_response.json(),
            {"ok": True, "service": "resume-intelligence-studio"},
        )
        self.assertEqual(head_response.status_code, 200)

    def test_oversized_analysis_request_is_rejected_early(self):
        client = TestClient(app_module.app)
        response = client.post(
            "/api/analyze",
            content=b"",
            headers={
                "content-length": str(
                    app_module.MAX_UPLOAD_BYTES + 1024 * 1024 + 1
                )
            },
        )

        self.assertEqual(response.status_code, 413)

    def test_normalizes_aliases_and_discards_blank_items(self):
        report = normalize_analysis_report(
            {
                "strengths": [{"text": "Clear project outcomes"}, " ", None],
                "problems": [],
                "recommendations": "- Add measurable results\n\n",
                "best_fit_roles": [{"title": "Data Analyst"}],
                "identified_skills": [{"skill": "Python"}],
                "company_leads": [
                    {
                        "name": "Example Co",
                        "title": "Data Analyst",
                        "reason": "Relevant domain",
                        "source": "Search suggestion",
                    }
                ],
                "score": "87",
            },
            "Target role details",
        )

        self.assertEqual(report["good_points"], ["Clear project outcomes"])
        self.assertEqual(report["problems"], [])
        self.assertEqual(report["improvements"], ["- Add measurable results"])
        self.assertEqual(report["best_fit_titles"], ["Data Analyst"])
        self.assertEqual(report["skills"], ["Python"])
        self.assertEqual(
            report["companies"],
            [{
                "company": "Example Co",
                "role": "Data Analyst",
                "rationale": "Relevant domain",
                "source_note": "Search suggestion",
            }],
        )
        self.assertEqual(report["ats_score"], 87)
        self.assertEqual(report["job_description"], "Target role details")

    def test_clamps_score_and_preserves_no_company_leads(self):
        report = normalize_analysis_report({"ats_score": 130, "companies": []})

        self.assertEqual(report["ats_score"], 100)
        self.assertEqual(report["companies"], [])
        self.assertIn("Weighted category breakdown unavailable", report["score_explanation"])

    def test_weighted_breakdown_is_the_reported_ats_score(self):
        report = normalize_analysis_report(
            {
                "ats_score": 65,
                "score_breakdown": {
                    "target_alignment": {"score": 22, "rationale": "Matches the requested role."},
                    "skills_match": {"score": 21, "rationale": "Most required skills appear."},
                    "project_evidence": {"score": 16, "rationale": "Projects demonstrate relevant work."},
                    "quantified_impact": {"score": 10, "rationale": "Some outcomes are measurable."},
                    "structure_readability": {"score": 13, "rationale": "Sections are easy to scan."},
                },
            },
            "AI Engineer",
        )

        self.assertEqual(report["ats_score"], 82)
        self.assertIn("supplied job description", report["score_explanation"])
        self.assertEqual(report["score_breakdown"]["skills_match"]["maximum"], 25)

    def test_analysis_retries_missing_sections_and_serves_generated_pdf(self):
        first_response = {
            "good_points": ["Relevant project work"],
            "problems": [],
            "improvements": ["Quantify impact"],
            "best_fit_titles": [],
            "skills": ["Python"],
            "companies": [],
            "ats_score": 65,
            "score_breakdown": {
                "target_alignment": {"score": 18, "rationale": "Project work fits the target."},
                "skills_match": {"score": 19, "rationale": "Relevant technical skills are listed."},
                "project_evidence": {"score": 14, "rationale": "Projects demonstrate applied work."},
                "quantified_impact": {"score": 9, "rationale": "Some results are measurable."},
                "structure_readability": {"score": 12, "rationale": "Sections are clear."},
            },
            "optimized_resume": (
                "Candidate Name\nname@example.test | Example City\n"
                "PROFESSIONAL SUMMARY\nExperienced analyst with documented project work.\n"
                "TECHNICAL SKILLS\nProgramming: Python, SQL\n"
                "PROJECTS\nDocument Assistant\n- Built a search-based assistant.\n"
                "PROJECT LINKS\n- GitHub: https://github.com/example_user/project"
            ),
        }
        retry_response = {
            "problems": ["Dates need clarification"],
            "best_fit_titles": ["Data Analyst"],
            "ats_score": 75,
        }
        resume = io.BytesIO()
        document = SimpleDocTemplate(resume)
        document.build([
            Paragraph(
                "Candidate Name. Experienced analyst with project work and documented outcomes, "
                "including analysis, stakeholder communication, and clear written documentation.",
                getSampleStyleSheet()["BodyText"],
            )
        ])

        invoke = Mock(
            side_effect=[
                SimpleNamespace(content=json.dumps(first_response)),
                SimpleNamespace(content=json.dumps(retry_response)),
            ]
        )
        with patch.object(
            app_module,
            "model",
            SimpleNamespace(invoke=invoke),
        ), patch.object(
            app_module,
            "get_search",
            return_value=json.dumps({
                "provider": "ddgs",
                "results": [{
                    "title": "Data Analyst",
                    "href": "https://jobs.example.test/data-analyst",
                    "body": "Analyze business data.",
                }],
            }),
        ) as search:
            client = TestClient(app_module.app, base_url="https://testserver")
            page = client.get("/")
            self.assertEqual(page.status_code, 200)
            self.assertEqual(page.headers["cache-control"], "no-store")

            response = client.post(
                "/api/analyze",
                files={"resume_file": ("resume.pdf", resume.getvalue(), "application/pdf")},
                data={"job_title": "Data Analyst", "job_description": ""},
            )

            self.assertEqual(response.status_code, 200, response.text)
            report = response.json()["report"]
            self.assertEqual(report["problems"], ["Dates need clarification"])
            self.assertEqual(report["best_fit_titles"], ["Data Analyst"])
            self.assertEqual(report["good_points"], ["Relevant project work"])
            self.assertEqual(report["companies"], [])
            self.assertEqual(report["ats_score"], 72)
            self.assertEqual(report["job_title"], "Data Analyst")
            self.assertEqual(
                report["job_search_results"][0]["url"],
                "https://jobs.example.test/data-analyst",
            )
            self.assertIn("target role (Data Analyst)", report["score_explanation"])
            self.assertEqual(invoke.call_count, 2)
            search.assert_called_once_with(
                "Data Analyst job details responsibilities qualifications"
            )

            pdf_response = client.get("/api/resume.pdf")
            self.assertEqual(pdf_response.status_code, 200)
            self.assertEqual(pdf_response.headers["cache-control"], "no-store")
            self.assertTrue(pdf_response.content.startswith(b"%PDF"))
            pdf_text = "\n".join(
                page.extract_text() or ""
                for page in PdfReader(io.BytesIO(pdf_response.content)).pages
            )
            self.assertIn("Candidate Name", pdf_text)
            self.assertIn("TECHNICAL SKILLS", pdf_text)
            self.assertIn("Programming:", pdf_text)
            self.assertIn("Document Assistant", pdf_text)
            self.assertNotIn("RATHOD RAJ", pdf_text)
            tex_response = client.get("/api/resume.tex")
            self.assertEqual(tex_response.status_code, 200)
            self.assertIn(
                r"\href{https://github.com/example\_user/project}",
                tex_response.text,
            )
            self.assertEqual(
                app_module.SESSIONS[
                    page.cookies["resume_session"]
                ]["pdf_bytes"],
                pdf_response.content,
            )


if __name__ == "__main__":
    unittest.main()

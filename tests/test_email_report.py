import os
import unittest
from unittest.mock import Mock, patch

from brevo_mail import send_resume_email


class ResumeEmailTests(unittest.TestCase):
    def test_email_includes_report_breakdown_resume_and_pdf(self):
        report = {
            "ats_score": 82,
            "score_explanation": "Weighted heuristic estimate.",
            "score_breakdown": {
                "skills_match": {
                    "label": "Skills and keywords",
                    "score": 21,
                    "maximum": 25,
                    "rationale": "Python and SQL match.",
                },
            },
            "job_title": "AI Engineer",
            "job_description": "Build AI services.",
            "good_points": ["Relevant projects"],
            "problems": ["Add outcomes"],
            "improvements": ["Quantify results"],
            "skills": ["Python", "SQL"],
            "best_fit_titles": ["AI Engineer"],
            "companies": [{
                "company": "<Example>",
                "role": "AI Engineer",
                "rationale": "Related projects",
                "source_note": "Research lead",
            }],
            "job_search_status": "Found one result.",
            "job_search_results": [{
                "title": "AI Engineer role",
                "url": "https://jobs.example.test/ai-engineer",
                "summary": "Build AI services.",
            }],
        }

        client = Mock()
        client.__enter__ = Mock(return_value=client)
        client.__exit__ = Mock(return_value=False)
        response = Mock(status_code=201, text='{"messageId":"test"}')
        response.json.return_value = {"messageId": "test"}
        client.post.return_value = response
        with patch.dict(
            os.environ,
            {
                "BREVO_API_KEY": "test-api-key",
                "BREVO_SENDER_EMAIL": "sender@example.test",
            },
        ), patch("brevo_mail.httpx.Client", return_value=client):
            send_resume_email(
                "recipient@example.test",
                report,
                b"%PDF-1.4 test",
                "Candidate Example\nTECHNICAL SKILLS\nPython and SQL\n"
                "PROJECT LINKS\nGitHub: https://github.com/example/project",
                r"\documentclass{article}",
            )

        payload = client.post.call_args.kwargs["json"]
        html = payload["htmlContent"]
        self.assertIn("82/100", html)
        self.assertIn("Skills and keywords", html)
        self.assertIn("AI Engineer", html)
        self.assertIn("Relevant projects", html)
        self.assertIn("Candidate Example", html)
        self.assertIn(
            '<a href="https://github.com/example/project"',
            html,
        )
        self.assertIn("&lt;Example&gt;", html)
        self.assertIn("AI Engineer role", html)
        self.assertEqual(
            [attachment["name"] for attachment in payload["attachment"]],
            ["optimized_resume.pdf", "optimized_resume_latex.txt"],
        )
        self.assertEqual(
            payload["attachment"][0]["content"],
            "JVBERi0xLjQgdGVzdA==",
        )
        self.assertEqual(
            payload["attachment"][1]["content"],
            "XGRvY3VtZW50Y2xhc3N7YXJ0aWNsZX0=",
        )
        self.assertEqual(
            payload["attachment"][1]["content"],
            "XGRvY3VtZW50Y2xhc3N7YXJ0aWNsZX0=",
        )


if __name__ == "__main__":
    unittest.main()

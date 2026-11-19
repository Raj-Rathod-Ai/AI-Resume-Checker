import app as app_module
import io
import unittest
from unittest.mock import patch

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from pypdf import PdfReader

from app import (
    DOCX_HYPERLINK_REL,
    _clean_resume_markup,
    _preserve_source_links,
    _source_links,
    create_latex_resume,
    create_pdf,
    extract_text,
)


class ResumeLinkTests(unittest.TestCase):
    def test_generated_files_are_returned_without_disk_writes(self):
        resume_text = "Candidate Example\nPROJECTS\nDemo Project\n- Built a demo."

        with patch("builtins.open", side_effect=AssertionError("unexpected disk write")):
            pdf_bytes = create_pdf(resume_text)
            latex_source = create_latex_resume(resume_text)

        self.assertTrue(pdf_bytes.startswith(b"%PDF"))
        self.assertIn(r"\documentclass[a4paper,10pt]{article}", latex_source)

    def test_extracts_pdf_hyperlink_annotations(self):
        url = "https://github.com/example/project"
        stream = io.BytesIO()
        canvas = Canvas(stream, pagesize=A4)
        canvas.drawString(72, 720, "GitHub")
        canvas.linkURL(url, (70, 710, 130, 730), relative=0, thickness=0)
        canvas.save()

        extracted = extract_text("resume.pdf", stream.getvalue())

        self.assertIn("PROJECT LINKS", extracted)
        self.assertIn("- GitHub: " + url, extracted)

    def test_extracts_docx_hyperlink_text_and_target(self):
        url = "https://github.com/example/project"
        document = Document()
        paragraph = document.add_paragraph("Project repository: ")
        relationship_id = document.part.relate_to(
            url,
            DOCX_HYPERLINK_REL,
            is_external=True,
        )
        hyperlink = OxmlElement("w:hyperlink")
        hyperlink.set(qn("r:id"), relationship_id)
        run = OxmlElement("w:r")
        text = OxmlElement("w:t")
        text.text = "GitHub"
        run.append(text)
        hyperlink.append(run)
        paragraph._p.append(hyperlink)
        stream = io.BytesIO()
        document.save(stream)

        extracted = extract_text("resume.docx", stream.getvalue())

        self.assertIn("GitHub: " + url, extracted)

    def test_generated_latex_and_pdf_keep_urls_clickable(self):
        resume_text = (
            "Candidate Example\nexample@example.test\n"
            "PROFESSIONAL SUMMARY\nPython developer with project experience.\n"
            "TECHNICAL SKILLS\nProgramming Languages: Python, SQL\n"
            "PROJECTS\nResume Checker\n- Built an ATS resume checker.\n"
            "PROJECT LINKS\n"
            "- GitHub: https://github.com/example_user/project"
        )

        latex = create_latex_resume(resume_text)
        pdf_reader = PdfReader(io.BytesIO(create_pdf(resume_text)))
        pdf_links = [
            annotation.get_object().get("/A").get_object().get("/URI")
            for page in pdf_reader.pages
            for annotation in page.get("/Annots", [])
            if annotation.get_object().get("/A")
        ]

        self.assertIn(r"\documentclass[a4paper,10pt]{article}", latex)
        self.assertIn(r"\definecolor{primaryblue}{RGB}{0,85,170}", latex)
        self.assertIn(r"\section{PROFESSIONAL SUMMARY}", latex)
        self.assertIn(r"\BulletListStart", latex)
        self.assertIn("Candidate Example", latex)
        self.assertNotIn("RATHOD RAJ", latex)
        self.assertIn(
            r"\href{https://github.com/example\_user/project}",
            latex,
        )
        self.assertIn("https://github.com/example_user/project", pdf_links)

    def test_all_source_urls_are_moved_to_one_final_section(self):
        source = (
            "Candidate Example\n"
            "PROJECTS\n"
            "- Demo: https://demo.example.test/app\n"
            "- GitHub: https://github.com/example/project"
        )
        optimized = (
            "Candidate Example\n"
            "PROJECTS\n"
            "- Built a project with https://model.example.test/generated\n"
            "- Source repository: https://github.com/example/project\n"
            "PROJECT LINKS\n"
            "- Old generated link: https://model.example.test/old"
        )

        rewritten = _preserve_source_links(source, optimized)
        body, links = rewritten.split("PROJECT LINKS", 1)

        self.assertIn("- Built a project with", body)
        self.assertNotIn("https://", body)
        self.assertNotIn("model.example.test", rewritten)
        self.assertEqual(rewritten.count("PROJECT LINKS"), 1)
        self.assertIn("- Demo: https://demo.example.test/app", links)
        self.assertIn("- GitHub: https://github.com/example/project", links)

    def test_model_cannot_add_links_when_source_has_none(self):
        rewritten = _preserve_source_links(
            "Candidate Example\nPROJECTS\n- Built a project.",
            "Candidate Example\nPROJECTS\n- Built a project: https://model.example.test",
        )

        self.assertNotIn("https://", rewritten)
        self.assertIn("- Built a project:", rewritten)

    def test_markdown_resume_formatting_is_cleaned_before_preview_and_exports(self):
        markdown = (
            "**RATHOD RAJ (He/Him)**\n"
            "#### PROFESSIONAL SUMMARY\n"
            "**AI/ML Engineer** with hands-on experience.\n"
            "#### TECHNICAL SKILLS\n"
            "**Programming:** Python, Java, SQL\n"
            "• Built a **RAG assistant**.\n"
            "GitHub: [Project repository](https://github.com/example/project)"
        )

        cleaned = _clean_resume_markup(markdown)

        self.assertIn("RATHOD RAJ (He/Him)", cleaned)
        self.assertIn("PROFESSIONAL SUMMARY", cleaned)
        self.assertIn("AI/ML Engineer with hands-on experience.", cleaned)
        self.assertIn("Programming: Python, Java, SQL", cleaned)
        self.assertIn("• Built a RAG assistant.", cleaned)
        self.assertIn("Project repository", cleaned)
        self.assertNotIn("**", cleaned)
        self.assertNotIn("####", cleaned)
        self.assertNotIn("](https://", cleaned)

    def test_source_links_keep_labels_and_include_domains_without_scheme(self):
        source = (
            "linkedin.com/in/raj-rathod-ai | github.com/Raj-Rathod-Ai\n"
            "PROJECT LINKS\n"
            "- GitHub | Live Demo: "
            "[https://github.com/Raj-Rathod-Ai/AI-Code-Reviewer]"
            "(https://github.com/Raj-Rathod-Ai/AI-Code-Reviewer)"
        )

        links = _source_links(source)

        self.assertIn("https://linkedin.com/in/raj-rathod-ai", links)
        self.assertIn("https://github.com/Raj-Rathod-Ai", links)
        self.assertIn(
            "https://github.com/Raj-Rathod-Ai/AI-Code-Reviewer",
            links,
        )
        self.assertEqual(
            links["https://github.com/Raj-Rathod-Ai/AI-Code-Reviewer"],
            "GitHub | Live Demo",
        )

    def test_api_fetches_handle_html_errors_without_json_parse_crashes(self):
        self.assertIn("async function readApiJson(response, actionLabel)", app_module.UI)
        self.assertIn("readApiJson(response,'Email delivery failed')", app_module.UI)
        self.assertNotIn("await r.json()", app_module.UI)
        self.assertNotIn("await response.json()", app_module.UI)
        self.assertIn("instead of JSON", app_module.UI)
        self.assertIn("Refresh the page and retry", app_module.UI)

    def test_score_ring_and_download_actions_are_part_of_results_ui(self):
        self.assertIn("score-ring", app_module.UI)
        self.assertIn("conic-gradient(#16a34a var(--score-progress)", app_module.UI)
        self.assertIn("/api/resume.pdf", app_module.UI)
        self.assertIn("/api/resume.tex", app_module.UI)
        self.assertIn("Your optimized files", app_module.UI)


if __name__ == "__main__":
    unittest.main()

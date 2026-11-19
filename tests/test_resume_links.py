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
    _preserve_source_links,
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

    def test_resume_rewrite_cannot_drop_source_urls(self):
        source = "PROJECT LINKS\n- GitHub: https://github.com/example/project"

        rewritten = _preserve_source_links(source, "Candidate Example\nPROJECTS\n- Built a project.")

        self.assertIn("GitHub: https://github.com/example/project", rewritten)


if __name__ == "__main__":
    unittest.main()

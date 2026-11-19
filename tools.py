import json
import os
import time
from xml.sax.saxutils import escape

from dotenv import load_dotenv
from langchain.tools import tool
from langchain_cloudflare.chat_models import ChatCloudflareWorkersAI
from tavily import TavilyClient
from ddgs import DDGS

from docx import Document
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4


load_dotenv()


# ==================================================
# MODEL
# ==================================================

model = ChatCloudflareWorkersAI(
    account_id=os.getenv("CLOUDFLARE_ACCOUNT_ID"),
    api_token=os.getenv("CLOUDFLARE_API_TOKEN"),
    model=os.getenv(
        "CLOUDFLARE_MODEL",
        "@cf/google/gemma-4-26b-a4b-it"
    )
)


def invoke_model_safe(prompt: str, attempts: int = 2):
    """Retry a transient model failure once in standalone tool workflows."""
    last_error = None
    for attempt in range(attempts):
        try:
            return model.invoke(prompt)
        except Exception as exc:
            last_error = exc
            message = str(exc).lower()
            transient = any(token in message for token in ("timeout", "timed out", "408", "429", "502", "503", "504"))
            if not transient or attempt + 1 >= attempts:
                break
            time.sleep(1)
    raise RuntimeError(f"Model request failed after retries: {last_error}") from last_error


# ==================================================
# INTERNET SEARCH
# ==================================================

@tool
def get_latest_information(query: str) -> str:
    """Search the web for job and career information using Tavily or DDGS."""

    api_key = os.getenv("TAVILY_API_KEY")
    tavily_error = None

    if api_key:
        try:
            result = TavilyClient(api_key=api_key).search(query=query, max_results=6)
            if result.get("results"):
                return json.dumps(
                    {"provider": "tavily", **result},
                    ensure_ascii=False,
                )
            tavily_error = "Tavily returned no results."
        except Exception as error:
            tavily_error = str(error)

    try:
        with DDGS(timeout=12) as search:
            results = list(search.text(query, max_results=6))
        return json.dumps(
            {"provider": "ddgs", "results": results},
            ensure_ascii=False,
        )
    except Exception as error:
        if tavily_error:
            raise RuntimeError(
                f"Web search failed. Tavily: {tavily_error}; DDGS: {error}"
            ) from error
        raise RuntimeError(f"DDGS web search failed: {error}") from error


# ==================================================
# RESUME ANALYSIS
# ==================================================

@tool
def analyze_resume(resume: str) -> str:
    """Analyze a resume and identify skills, experience, strengths, weaknesses and formatting issues."""

    prompt = f"""
    Read the resume as a careful recruiter would. Give the candidate a practical,
    candid review that is specific to the material they actually provided.

    Cover their skills, experience, education, projects, and achievements;
    identify the strongest parts, gaps or unclear claims, formatting and ATS
    readability concerns, and concrete changes that would improve the document.
    Explain things plainly rather than using generic coaching language.

    Do not fill gaps with assumptions or invent details.

    Resume:
    {resume}
    """

    try:
        return invoke_model_safe(prompt).content
    except Exception as e:
        return f"Resume analysis failed: {e}"


# ==================================================
# ATS SCORE
# ==================================================

@tool
def calculate_ats_score(resume: str, job_description: str) -> str:
    """Calculate an estimated ATS compatibility score out of 100."""

    prompt = f"""
    Evaluate this resume against the job description.

    Score out of 100:

    - Keywords: 20
    - Technical skills: 25
    - Experience: 20
    - Education: 10
    - Projects and achievements: 10
    - Formatting: 10
    - Relevance: 5

    Return:

    - Total score
    - Category scores
    - Missing keywords
    - Skills gaps
    - Improvement suggestions

    This is an estimated score, not an actual ATS result.

    Resume:
    {resume}

    Job Description:
    {job_description}
    """

    try:
        return invoke_model_safe(prompt).content
    except Exception as e:
        return f"ATS evaluation failed: {e}"


# ==================================================
# RESUME IMPROVEMENTS
# ==================================================

@tool
def suggest_resume_improvements(
    resume: str,
    job_description: str
) -> str:
    """Suggest resume improvements based on the target job description."""

    prompt = f"""
    Compare this resume with the job description.

    Provide:

    - Missing keywords
    - Weak bullet points
    - Improved bullet points
    - Skills to highlight
    - Experience gaps
    - Formatting improvements
    - Other actionable improvements

    Do not invent skills, experience or achievements.

    Resume:
    {resume}

    Job Description:
    {job_description}
    """

    try:
        return invoke_model_safe(prompt).content
    except Exception as e:
        return f"Improvement analysis failed: {e}"


# ==================================================
# RESUME QUALITY SCORE
# ==================================================

@tool
def resume_quality_score(resume: str) -> str:
    """Evaluate overall resume quality out of 100."""

    prompt = f"""
    Evaluate this resume out of 100.

    Score:

    - Content quality: 25
    - Experience presentation: 20
    - Skills: 15
    - Achievements: 15
    - Readability: 10
    - Structure: 10
    - Grammar: 5

    Provide:

    - Overall score
    - Category scores
    - Strengths
    - Weaknesses
    - Suggestions

    Resume:
    {resume}
    """

    try:
        return invoke_model_safe(prompt).content
    except Exception as e:
        return f"Resume quality evaluation failed: {e}"


# ==================================================
# WORD COUNT
# ==================================================

@tool
def count_resume_words(resume: str) -> str:
    """Count words, characters and paragraphs in a resume."""

    words = resume.split()
    paragraphs = [p for p in resume.splitlines() if p.strip()]

    return (
        f"Words: {len(words)}\n"
        f"Characters: {len(resume)}\n"
        f"Paragraphs: {len(paragraphs)}"
    )


# ==================================================
# LATEX RESUME
# ==================================================

@tool
def generate_latex_resume(
    resume: str,
    job_description: str
) -> str:
    """Generate an ATS-friendly LaTeX resume source."""

    prompt = f"""
    Generate a complete ATS-friendly LaTeX resume.

    Requirements:

    - Return complete LaTeX source code.
    - Keep the structure clean.
    - Do not invent skills or experience.
    - Optimize relevant keywords naturally.
    - Keep the resume professional.

    Resume:
    {resume}

    Job Description:
    {job_description}
    """

    try:
        return invoke_model_safe(prompt).content
    except Exception as e:
        return f"LaTeX generation failed: {e}"


# ==================================================
# OPTIMIZED RESUME TEXT
# ==================================================

def _optimize_resume_text(
    resume: str,
    job_description: str
) -> str:
    """Internal helper used by document generation tools."""

    prompt = f"""
    Rewrite and optimize this resume for the target job.

    Requirements:

    - Preserve factual information.
    - Do not invent experience, skills, achievements or education.
    - Improve clarity and readability.
    - Improve ATS keyword relevance naturally.
    - Use concise professional bullet points.
    - Use standard resume section headings.
    - Return plain text only.

    Resume:
    {resume}

    Job Description:
    {job_description}
    """

    return invoke_model_safe(prompt).content


# ==================================================
# WORD FILE
# ==================================================

@tool
def generate_word_resume(
    resume: str,
    job_description: str
) -> str:
    """Optimize resume and generate a Word DOCX file."""

    try:
        improved_resume = _optimize_resume_text(
            resume,
            job_description
        )

        doc = Document()
        doc.add_heading("Optimized Resume", 0)

        headings = [
            "SUMMARY",
            "PROFESSIONAL SUMMARY",
            "SKILLS",
            "TECHNICAL SKILLS",
            "EXPERIENCE",
            "WORK EXPERIENCE",
            "PROJECTS",
            "EDUCATION",
            "CERTIFICATIONS",
            "ACHIEVEMENTS"
        ]

        for line in improved_resume.splitlines():

            line = line.strip()

            if not line:
                continue

            elif line.upper() in headings:
                doc.add_heading(line, level=1)

            elif line.startswith(("- ", "* ")):
                doc.add_paragraph(
                    line[2:],
                    style="List Bullet"
                )

            else:
                doc.add_paragraph(line)

        filename = "optimized_resume.docx"
        doc.save(filename)

        return f"Word resume created successfully: {filename}"

    except Exception as e:
        return f"Word resume generation failed: {e}"


# ==================================================
# PDF FILE
# ==================================================

@tool
def generate_pdf_resume(
    resume: str,
    job_description: str
) -> str:
    """Optimize resume and generate a PDF file."""

    try:
        improved_resume = _optimize_resume_text(
            resume,
            job_description
        )

        doc = SimpleDocTemplate(
            "optimized_resume.pdf",
            pagesize=A4
        )

        styles = getSampleStyleSheet()
        story = []

        headings = [
            "SUMMARY",
            "PROFESSIONAL SUMMARY",
            "SKILLS",
            "TECHNICAL SKILLS",
            "EXPERIENCE",
            "WORK EXPERIENCE",
            "PROJECTS",
            "EDUCATION",
            "CERTIFICATIONS",
            "ACHIEVEMENTS"
        ]

        for line in improved_resume.splitlines():

            line = line.strip()

            if not line:
                story.append(Spacer(1, 6))

            elif line.upper() in headings:
                story.append(
                    Paragraph(
                        escape(line),
                        styles["Heading2"]
                    )
                )

            elif line.startswith(("- ", "* ")):
                story.append(
                    Paragraph(
                        "&bull; " + escape(line[2:]),
                        styles["BodyText"]
                    )
                )

            else:
                story.append(
                    Paragraph(
                        escape(line),
                        styles["BodyText"]
                    )
                )

            story.append(Spacer(1, 4))

        doc.build(story)

        return "PDF resume created successfully: optimized_resume.pdf"

    except Exception as e:
        return f"PDF resume generation failed: {e}"


# ==================================================
# TOOL REGISTRY
# ==================================================

tools = [
    get_latest_information,
    analyze_resume,
    calculate_ats_score,
    suggest_resume_improvements,
    resume_quality_score,
    count_resume_words,
    generate_latex_resume,
    generate_word_resume,
    generate_pdf_resume,
]


tools_dict = {
    tool_item.name: tool_item
    for tool_item in tools
}


# ==================================================
# MODEL WITH TOOLS
# ==================================================

model_with_tools = model.bind_tools(tools)
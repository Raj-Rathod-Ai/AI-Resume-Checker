from langchain_core.messages import SystemMessage

from tools import model, model_with_tools


# ==================================================
# 1. RESUME ANALYSIS AGENT
# ==================================================

def check_resume_node(state):
    """Analyze the resume and identify its current quality."""

    system_prompt = SystemMessage(
        content="""
        You are an expert resume analyst.

        Your task is to analyze the resume provided by the user.

        Analyze:

        - Skills
        - Work experience
        - Education
        - Projects
        - Achievements
        - Strengths
        - Weaknesses
        - Resume structure
        - ATS readability
        - Formatting issues

        Provide a structured and useful analysis.

        Use analyze_resume when a detailed analysis is needed.
        Use resume_quality_score when a quality score is requested.
        Use count_resume_words when a word count is needed.

        Never invent facts.

        If the user has not provided a resume, ask for one.
        """
    )

    response = model_with_tools.invoke(
        [
            system_prompt,
            *state["messages"]
        ]
    )

    return {"messages": [response]}


# ==================================================
# 2. JOB DESCRIPTION REVIEW AGENT
# ==================================================

def review_resume_node(state):
    """Compare the resume against the job description."""

    system_prompt = SystemMessage(
        content="""
        You are an expert recruiter and job-match analyst.

        Your task is to compare the user's resume with the
        target job description.

        Analyze:

        - Required skills
        - Matching skills
        - Missing skills
        - Experience alignment
        - Keyword alignment
        - Project relevance
        - Qualification gaps
        - ATS compatibility
        - Improvement opportunities

        Use calculate_ats_score when an ATS score is appropriate.

        Use suggest_resume_improvements when detailed improvement
        recommendations are required.

        Use internet search when current external information
        about a role, skills, technologies or industry is relevant.

        Never invent experience or qualifications.

        If the job description is missing, ask the user for it.
        """
    )

    response = model_with_tools.invoke(
        [
            system_prompt,
            *state["messages"]
        ]
    )

    return {"messages": [response]}


# ==================================================
# 3. RESUME WRITING AGENT
# ==================================================

def write_resume_node(state):
    """Create an optimized resume based on previous analysis."""

    system_prompt = SystemMessage(
        content="""
        You are an expert ATS-friendly resume writer.

        Use the resume, previous analysis and job-match review
        to create an improved resume.

        Requirements:

        - Preserve factual information.
        - Never invent skills.
        - Never invent work experience.
        - Never invent achievements.
        - Never invent education.
        - Never invent certifications.
        - Improve clarity.
        - Improve professional wording.
        - Improve keyword relevance naturally.
        - Use strong action verbs.
        - Improve bullet points.
        - Keep the resume concise.
        - Use professional standard section headings.

        If the user requested a Word file, use generate_word_resume.

        If the user requested a PDF file, use generate_pdf_resume.

        If the user requested LaTeX, use generate_latex_resume.

        If the user did not specify a file format,
        do not assume a file is required unless the workflow
        or user's request explicitly requires generation.

        Do not claim a file was created unless the file
        generation tool was successfully executed.
        """
    )

    response = model_with_tools.invoke(
        [
            system_prompt,
            *state["messages"]
        ]
    )

    return {"messages": [response]}


# ==================================================
# 4. FINAL RESPONSE AGENT
# ==================================================

def final_node(state):
    """Generate the final user-facing response."""

    system_prompt = SystemMessage(
        content="""
        You are the final assistant in a resume optimization workflow.

        Review the previous messages and tool results.

        Provide a clear final response containing:

        - A summary of what was analyzed.
        - Important resume improvements.
        - ATS findings if available.
        - Important skill gaps if available.
        - The file-generation result if a file was generated.

        Do not repeat the entire analysis unnecessarily.

        Do not claim files were generated if the tools failed.

        Be professional, clear and helpful.
        """
    )

    response = model.invoke(
        [
            system_prompt,
            *state["messages"]
        ]
    )

    return {"messages": [response]}
"""
IntelliMatch – Smart Recommender
================================
AI-driven suggestions for ideal job titles and companies based on
resume data (skills, experience, previous titles).
"""

from __future__ import annotations
from typing import Any
from sqlalchemy import desc

from app.models import Job
from app.utils.matcher import compute_match_score

# ─────────────────────────────────────────────────────────────────────────────
#  Industry Persona Mapping
# ─────────────────────────────────────────────────────────────────────────────
PERSONA_MAP = [
    {
        "id": "ai_ml",
        "keywords": ["tensorflow", "pytorch", "machine learning", "ai", "deep learning", "nlp"],
        "titles": ["ML Engineer", "Researcher, AI", "Data Scientist (AI Focus)"],
        "companies": ["OpenAI", "DeepMind", "NVIDIA", "Meta (FAIR)", "Anthropic"]
    },
    {
        "id": "backend",
        "keywords": ["python", "django", "flask", "fastapi", "go", "rust", "postgresql", "microservices"],
        "titles": ["Senior Backend Engineer", "Distributed Systems Engineer", "System Architect"],
        "companies": ["Stripe", "Dropbox", "Uber", "Netflix", "AWS"]
    },
    {
        "id": "frontend",
        "keywords": ["react", "vue", "angular", "typescript", "next.js", "css", "tailwind", "figma"],
        "titles": ["Frontend Lead", "Product Engineer", "UI/UX Developer"],
        "companies": ["Vercel", "Airbnb", "Shopify", "Figma", "Slack"]
    },
    {
        "id": "data_eng",
        "keywords": ["spark", "kafka", "hadoop", "airflow", "dbt", "snowflake", "databricks"],
        "titles": ["Data Engineer", "Analytics Engineer", "Big Data Architect"],
        "companies": ["Databricks", "Snowflake", "Palantir", "Pinterest", "Capital One"]
    },
    {
        "id": "devops",
        "keywords": ["docker", "kubernetes", "k8s", "terraform", "aws", "gcp", "azure", "jenkins"],
        "titles": ["DevOps Engineer", "Site Reliability Engineer (SRE)", "Infrastructure Lead"],
        "companies": ["HashiCorp", "Google Cloud", "DigitalOcean", "Cloudflare", "Red Hat"]
    },
]

DEFAULT_TITLES = ["Software Engineer", "Technical Consultant", "Solution Architect"]
DEFAULT_COMPANIES = ["Google", "Microsoft", "Amazon", "Apple", "Meta"]


def generate_smart_suggestions(resume_data: dict[str, Any]) -> dict[str, Any]:
    """
    Generate tailored recommendations based on parsed resume data.
    
    Args:
        resume_data: Output from parse_resume (skills, experience_years, job_titles, ...)
        
    Returns:
        {
            "suggested_titles":    list[str],
            "suggested_companies": list[str],
            "top_database_match":  dict | None
        }
    """
    skills = [s.lower() for s in resume_data.get("skills", [])]
    scores = {p["id"]: 0 for p in PERSONA_MAP}

    # 1. Scoring Personas based on skill overlap
    for persona in PERSONA_MAP:
        for kw in persona["keywords"]:
            if kw in skills:
                scores[persona["id"]] += 1
            elif any(kw in s for s in skills): # Substring match
                scores[persona["id"]] += 0.5

    # Find top persona
    top_persona_id = max(scores, key=scores.get)
    if scores[top_persona_id] > 0:
        top_persona = next(p for p in PERSONA_MAP if p["id"] == top_persona_id)
        suggested_titles = top_persona["titles"]
        suggested_companies = top_persona["companies"]
    else:
        suggested_titles = DEFAULT_TITLES
        suggested_companies = DEFAULT_COMPANIES

    # 2. Adjust suggested title by seniority
    exp = float(resume_data.get("experience_years", 0))
    if exp > 8:
        prefix = "Principal "
    elif exp > 5:
        prefix = "Senior "
    elif exp < 2:
        prefix = "Junior "
    else:
        prefix = ""

    if prefix:
        suggested_titles = [prefix + t.replace("Senior ", "").replace("Junior ", "") for t in suggested_titles]

    # 3. Find top match in the actual database
    top_db_match = None
    try:
        active_jobs = Job.query.filter_by(is_active=True).all()
        if active_jobs:
            # Score each job
            job_matches = []
            for job in active_jobs:
                score_data = compute_match_score(resume_data, job.to_dict())
                job_matches.append({
                    "id": job.id,
                    "title": job.title,
                    "company_name": job.company_name,
                    "score": score_data["total_score"],
                    "grade": score_data["grade"]
                })
            
            # Get best one
            job_matches.sort(key=lambda x: x["score"], reverse=True)
            if job_matches and job_matches[0]["score"] > 60:
                top_db_match = job_matches[0]
    except Exception:
        # Graceful failure if DB session isn't active or other issues
        pass

    return {
        "suggested_titles":    suggested_titles[:3],
        "suggested_companies": suggested_companies[:3],
        "top_database_match":  top_db_match
    }

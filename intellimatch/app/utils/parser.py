"""
IntelliMatch – Resume Parser
Extracts: skills, experience years, job titles, education, certifications
from PDF and DOCX files using spaCy NLP + regex heuristics.
"""

from __future__ import annotations

import io
import re
import os
from datetime import datetime
from pathlib import Path
from typing import Any

# ── Optional heavy deps (graceful fallback for environments without models) ───
try:
    import spacy
    _NLP = spacy.load("en_core_web_sm")
except Exception:
    _NLP = None

try:
    import PyPDF2
    _PYPDF2 = True
except ImportError:
    _PYPDF2 = False

try:
    from docx import Document as DocxDocument
    _DOCX = True
except ImportError:
    _DOCX = False


# ─────────────────────────────────────────────────────────────────────────────
#  Curated skill taxonomy (expand as needed)
# ─────────────────────────────────────────────────────────────────────────────
SKILL_TAXONOMY: dict[str, list[str]] = {
    "programming_languages": [
        "Python", "JavaScript", "TypeScript", "Java", "Kotlin", "Swift",
        "Go", "Rust", "C++", "C#", "Ruby", "PHP", "R", "Scala", "Dart",
    ],
    "web_frameworks": [
        "Django", "Flask", "FastAPI", "React", "Vue", "Angular", "Next.js",
        "Node.js", "Express", "Spring Boot", "Rails", "Laravel",
    ],
    "data_tools": [
        "pandas", "NumPy", "SciPy", "Matplotlib", "Seaborn", "Plotly",
        "Tableau", "PowerBI", "Looker", "dbt", "Jupyter",
    ],
    "ml_ai": [
        "TensorFlow", "PyTorch", "scikit-learn", "Keras", "Hugging Face",
        "OpenAI", "LangChain", "BERT", "GPT", "XGBoost", "LightGBM",
    ],
    "databases": [
        "PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis", "Cassandra",
        "DynamoDB", "Elasticsearch", "Oracle", "SQL Server",
    ],
    "cloud_devops": [
        "AWS", "GCP", "Azure", "Docker", "Kubernetes", "Terraform",
        "Ansible", "Jenkins", "GitHub Actions", "CircleCI", "Heroku",
        "Linux", "Nginx", "Apache",
    ],
    "data_engineering": [
        "Spark", "Hadoop", "Kafka", "Airflow", "dbt", "Flink",
        "Databricks", "Snowflake", "BigQuery", "Redshift", "S3",
    ],
    "soft_skills": [
        "Communication", "Leadership", "Project Management", "Agile",
        "Scrum", "Teamwork", "Problem Solving", "Critical Thinking",
    ],
    "other": [
        "SQL", "Excel", "Git", "REST API", "GraphQL", "Microservices",
        "CI/CD", "TDD", "OOP", "System Design", "Figma",
    ],
}

# Flatten taxonomy into a fast lookup dict  {lower_name: canonical_name}
SKILL_LOOKUP: dict[str, str] = {}
for _skills in SKILL_TAXONOMY.values():
    for _skill in _skills:
        SKILL_LOOKUP[_skill.lower()] = _skill

# Common title keywords
TITLE_KEYWORDS = [
    "engineer", "developer", "analyst", "scientist", "architect", "manager",
    "lead", "director", "designer", "consultant", "specialist", "intern",
    "coordinator", "administrator",
]

# Experience patterns
EXP_PATTERNS = [
    r"(\d+)\+?\s*(?:years?|yrs?)\s*(?:of\s*)?(?:experience|exp)",
    r"(?:experience|exp)\s*(?:of\s*)?(\d+)\+?\s*(?:years?|yrs?)",
    r"(\d{4})\s*[-–]\s*(\d{4}|present|current|now)",  # date range
]


# ─────────────────────────────────────────────────────────────────────────────
#  File text extraction
# ─────────────────────────────────────────────────────────────────────────────
def extract_text_from_pdf(file_bytes: bytes) -> str:
    if not _PYPDF2:
        return ""
    reader = PyPDF2.PdfReader(io.BytesIO(file_bytes))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def extract_text_from_docx(file_bytes: bytes) -> str:
    if not _DOCX:
        return ""
    doc = DocxDocument(io.BytesIO(file_bytes))
    return "\n".join(para.text for para in doc.paragraphs)


def extract_text(file_bytes: bytes, filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_bytes)
    if ext in (".docx", ".doc"):
        return extract_text_from_docx(file_bytes)
    # Plain text fallback
    return file_bytes.decode("utf-8", errors="ignore")


# ─────────────────────────────────────────────────────────────────────────────
#  Skill extraction
# ─────────────────────────────────────────────────────────────────────────────
def extract_skills(text: str) -> list[str]:
    """Return deduplicated list of canonical skill names found in *text*."""
    found: set[str] = set()
    lower_text = text.lower()

    for lower_name, canonical in SKILL_LOOKUP.items():
        # Use word-boundary matching to avoid false positives
        pattern = r"\b" + re.escape(lower_name) + r"\b"
        if re.search(pattern, lower_text):
            found.add(canonical)

    # spaCy noun-chunk pass (catches novel phrases if model is loaded)
    if _NLP:
        doc = _NLP(text[:50_000])  # cap at 50k chars
        for chunk in doc.noun_chunks:
            lower_chunk = chunk.text.strip().lower()
            if lower_chunk in SKILL_LOOKUP:
                found.add(SKILL_LOOKUP[lower_chunk])

    return sorted(found)


# ─────────────────────────────────────────────────────────────────────────────
#  Experience extraction
# ─────────────────────────────────────────────────────────────────────────────
def extract_experience_years(text: str) -> float:
    lower = text.lower()
    max_years = 0.0

    for pattern in EXP_PATTERNS[:2]:
        for match in re.finditer(pattern, lower):
            years = float(match.group(1))
            max_years = max(max_years, years)

    # Date-range pattern: count unique year spans
    if max_years == 0:
        year_pat = r"(\d{4})\s*[-–to]+\s*(\d{4}|present|current|now)"
        spans: list[float] = []
        current_year = datetime.now().year
        for match in re.finditer(year_pat, lower):
            start = int(match.group(1))
            end_raw = match.group(2)
            end = current_year if end_raw in ("present", "current", "now") else int(end_raw)
            if 1980 <= start <= current_year and start <= end <= current_year + 1:
                spans.append(end - start)
        if spans:
            max_years = max(spans)

    return round(min(max_years, 40), 1)  # sanity cap


# ─────────────────────────────────────────────────────────────────────────────
#  Job title extraction
# ─────────────────────────────────────────────────────────────────────────────
def extract_job_titles(text: str) -> list[str]:
    titles: list[str] = []

    if _NLP:
        doc = _NLP(text[:30_000])
        for ent in doc.ents:
            if ent.label_ in ("WORK_OF_ART", "ORG", "PERSON"):
                continue
            chunk = ent.text.strip()
            if any(kw in chunk.lower() for kw in TITLE_KEYWORDS) and len(chunk) < 80:
                titles.append(chunk)

    # Regex fallback – look for lines that look like job titles
    lines = text.split("\n")
    for line in lines:
        stripped = line.strip()
        if (
            5 < len(stripped) < 80
            and any(kw in stripped.lower() for kw in TITLE_KEYWORDS)
            and stripped[0].isupper()
        ):
            titles.append(stripped)

    # Deduplicate while preserving order
    seen: set[str] = set()
    unique: list[str] = []
    for t in titles:
        key = t.lower()
        if key not in seen:
            seen.add(key)
            unique.append(t)
    return unique[:5]


# ─────────────────────────────────────────────────────────────────────────────
#  Education extraction
# ─────────────────────────────────────────────────────────────────────────────
EDU_KEYWORDS = ["bachelor", "master", "phd", "doctorate", "bsc", "msc", "mba",
                "b.sc", "m.sc", "b.eng", "m.eng", "diploma", "associate"]

def extract_education(text: str) -> list[str]:
    lines = text.split("\n")
    edu: list[str] = []
    for line in lines:
        stripped = line.strip()
        if any(kw in stripped.lower() for kw in EDU_KEYWORDS) and len(stripped) < 200:
            edu.append(stripped)
    return list(dict.fromkeys(edu))[:5]


# ─────────────────────────────────────────────────────────────────────────────
#  Certification extraction
# ─────────────────────────────────────────────────────────────────────────────
CERT_KEYWORDS = ["certified", "certification", "certificate", "aws certified",
                 "google cloud", "microsoft certified", "pmp", "cissp", "cpa"]

def extract_certifications(text: str) -> list[str]:
    lines = text.split("\n")
    certs: list[str] = []
    for line in lines:
        stripped = line.strip()
        if any(kw in stripped.lower() for kw in CERT_KEYWORDS) and len(stripped) < 200:
            certs.append(stripped)
    return list(dict.fromkeys(certs))[:10]


# ─────────────────────────────────────────────────────────────────────────────
#  Summary extraction  (first substantial paragraph)
# ─────────────────────────────────────────────────────────────────────────────
def extract_summary(text: str) -> str:
    paragraphs = [p.strip() for p in text.split("\n\n") if len(p.strip()) > 80]
    return paragraphs[0][:500] if paragraphs else ""


# ─────────────────────────────────────────────────────────────────────────────
#  Main entry point
# ─────────────────────────────────────────────────────────────────────────────
def parse_resume(file_bytes: bytes, filename: str) -> dict[str, Any]:
    """
    Parse a resume file and return a structured dict ready to store in the DB.

    Returns:
        {
            "raw_text":        str,
            "skills":          list[str],
            "experience_years": float,
            "job_titles":      list[str],
            "education":       list[str],
            "certifications":  list[str],
            "summary":         str,
        }
    """
    raw_text = extract_text(file_bytes, filename)

    return {
        "raw_text":         raw_text,
        "skills":           extract_skills(raw_text),
        "experience_years": extract_experience_years(raw_text),
        "job_titles":       extract_job_titles(raw_text),
        "education":        extract_education(raw_text),
        "certifications":   extract_certifications(raw_text),
        "summary":          extract_summary(raw_text),
    }

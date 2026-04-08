"""
IntelliMatch – AI Matching Algorithm
=====================================
Weighted scoring model:

  Skills Match        50%
  Experience Match    25%
  Title Relevance     15%
  Location Match      10%
  ─────────────────────────
  TOTAL              100%

Preferred-skills bonus: up to +5 pts on top of skills score.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any

# ── Skill synonyms / aliases ──────────────────────────────────────────────────
SKILL_ALIASES: dict[str, list[str]] = {
    "javascript": ["js", "ecmascript", "es6", "es2015"],
    "typescript": ["ts"],
    "python":     ["py"],
    "postgresql": ["postgres", "psql"],
    "kubernetes": ["k8s"],
    "amazon web services": ["aws"],
    "google cloud platform": ["gcp", "google cloud"],
    "machine learning": ["ml"],
    "artificial intelligence": ["ai"],
    "natural language processing": ["nlp"],
    "react":      ["reactjs", "react.js"],
    "node.js":    ["nodejs", "node"],
    "next.js":    ["nextjs"],
    "vue":        ["vuejs", "vue.js"],
    "tensorflow": ["tf"],
}

# Build reverse map  {alias: canonical}
_ALIAS_MAP: dict[str, str] = {}
for canonical, aliases in SKILL_ALIASES.items():
    for alias in aliases:
        _ALIAS_MAP[alias.lower()] = canonical.lower()


def _normalise_skill(skill: str) -> str:
    """Lowercase + resolve aliases."""
    low = skill.lower().strip()
    return _ALIAS_MAP.get(low, low)


def _skills_match(
    candidate_skills: list[str],
    required_skills: list[str],
    preferred_skills: list[str],
) -> tuple[float, dict]:
    """
    Returns (weighted_score_0_to_55, breakdown_dict).
    Required skills contribute to 50 pts; preferred add up to 5 bonus pts.
    """
    if not required_skills:
        return 50.0, {"required_matched": [], "preferred_matched": [], "missing": []}

    norm_candidate = {_normalise_skill(s) for s in candidate_skills}

    # Required match
    matched_req: list[str] = []
    missing_req: list[str] = []
    for skill in required_skills:
        if _normalise_skill(skill) in norm_candidate:
            matched_req.append(skill)
        else:
            missing_req.append(skill)

    req_ratio = len(matched_req) / len(required_skills)
    req_score = round(req_ratio * 50, 2)

    # Preferred bonus (max 5 pts)
    matched_pref: list[str] = []
    if preferred_skills:
        for skill in preferred_skills:
            if _normalise_skill(skill) in norm_candidate:
                matched_pref.append(skill)
        pref_ratio = len(matched_pref) / len(preferred_skills)
        bonus = round(pref_ratio * 5, 2)
    else:
        bonus = 0.0

    total = min(req_score + bonus, 55.0)
    return total, {
        "required_matched": matched_req,
        "preferred_matched": matched_pref,
        "missing_skills": missing_req,
    }


def _experience_match(
    candidate_years: float,
    job_min_years: float,
) -> float:
    """Returns 0–25 points."""
    if job_min_years <= 0:
        return 25.0
    if candidate_years >= job_min_years:
        return 25.0
    # Partial credit: e.g. 2 yrs for a 4-yr job → 50% → 12.5 pts
    ratio = candidate_years / job_min_years
    return round(ratio * 25, 2)


def _title_relevance(
    candidate_titles: list[str],
    job_title: str,
) -> float:
    """Returns 0–15 points via string similarity."""
    if not candidate_titles or not job_title:
        return 7.5  # neutral when unknown

    job_lower = job_title.lower()
    best = 0.0
    for title in candidate_titles:
        ratio = SequenceMatcher(None, title.lower(), job_lower).ratio()
        # Keyword overlap bonus
        job_words = set(re.findall(r"\w+", job_lower))
        cand_words = set(re.findall(r"\w+", title.lower()))
        overlap = len(job_words & cand_words) / max(len(job_words), 1)
        combined = (ratio * 0.5) + (overlap * 0.5)
        best = max(best, combined)

    return round(best * 15, 2)


def _location_match(
    candidate_location: str | None,
    job_location: str | None,
) -> float:
    """Returns 0–10 points."""
    if not candidate_location or not job_location:
        return 5.0  # neutral

    job_loc_lower = job_location.lower().strip()
    cand_loc_lower = candidate_location.lower().strip()

    # Remote jobs match everyone
    if "remote" in job_loc_lower:
        return 10.0

    # Exact city or state match
    job_parts  = set(re.split(r"[,\s]+", job_loc_lower))
    cand_parts = set(re.split(r"[,\s]+", cand_loc_lower))
    overlap = job_parts & cand_parts - {""}

    if len(overlap) >= 2:
        return 10.0
    if len(overlap) == 1:
        return 7.0
    return 2.0


# ─────────────────────────────────────────────────────────────────────────────
#  Public API
# ─────────────────────────────────────────────────────────────────────────────
def compute_match_score(
    resume: dict[str, Any],
    job: dict[str, Any],
    candidate_location: str | None = None,
) -> dict[str, Any]:
    """
    Compute a match between a parsed resume dict and a job dict.

    Args:
        resume:  {skills, experience_years, job_titles, ...}
        job:     {title, required_skills, preferred_skills, experience_min, location, ...}
        candidate_location: fallback if not in resume

    Returns:
        {
            total_score: float (0-100),
            grade:       str  (Excellent / Good / Fair / Poor),
            breakdown:   {skills, experience, title, location},
            details:     {matched_skills, missing_skills, ...}
        }
    """
    candidate_skills = resume.get("skills", [])
    candidate_years  = float(resume.get("experience_years", 0) or 0)
    candidate_titles = resume.get("job_titles", [])
    cand_loc         = candidate_location or ""

    required_skills  = job.get("required_skills", [])
    preferred_skills = job.get("preferred_skills", [])
    job_min_years    = float(job.get("experience_min", 0) or 0)
    job_title        = job.get("title", "")
    job_location     = job.get("location", "")

    # Component scores
    skills_score, skill_details = _skills_match(
        candidate_skills, required_skills, preferred_skills
    )
    exp_score  = _experience_match(candidate_years, job_min_years)
    title_score = _title_relevance(candidate_titles, job_title)
    loc_score   = _location_match(cand_loc, job_location)

    # Total (cap at 100 because skills can go to 55)
    raw_total = skills_score + exp_score + title_score + loc_score
    total = round(min(raw_total, 100.0), 1)

    # Grade
    if total >= 90:
        grade = "Excellent"
    elif total >= 75:
        grade = "Good"
    elif total >= 60:
        grade = "Fair"
    else:
        grade = "Poor"

    return {
        "total_score": total,
        "grade": grade,
        "breakdown": {
            "skills_score":     round(skills_score, 1),
            "experience_score": round(exp_score, 1),
            "title_score":      round(title_score, 1),
            "location_score":   round(loc_score, 1),
        },
        "details": {
            "required_matched":  skill_details["required_matched"],
            "preferred_matched": skill_details["preferred_matched"],
            "missing_skills":    skill_details["missing_skills"],
            "candidate_years":   candidate_years,
            "job_min_years":     job_min_years,
        },
    }


def rank_candidates(
    candidates: list[dict[str, Any]],
    job: dict[str, Any],
) -> list[dict[str, Any]]:
    """
    Score and rank a list of candidates for a single job.

    Each candidate dict must have: {user_id, resume, location}.
    Returns list sorted by total_score descending.
    """
    results = []
    for cand in candidates:
        resume   = cand.get("resume", {})
        location = cand.get("location", "")
        score    = compute_match_score(resume, job, location)
        results.append({
            "user_id":       cand["user_id"],
            "full_name":     cand.get("full_name", ""),
            "email":         cand.get("email", ""),
            "match_score":   score["total_score"],
            "grade":         score["grade"],
            "breakdown":     score["breakdown"],
            "details":       score["details"],
        })

    results.sort(key=lambda x: x["match_score"], reverse=True)
    return results


def rank_jobs_for_candidate(
    jobs: list[dict[str, Any]],
    resume: dict[str, Any],
    candidate_location: str = "",
) -> list[dict[str, Any]]:
    """
    Score and rank all jobs for a single candidate.
    Returns list sorted by total_score descending.
    """
    results = []
    for job in jobs:
        score = compute_match_score(resume, job, candidate_location)
        results.append({
            **job,
            "match_score": score["total_score"],
            "grade":       score["grade"],
            "breakdown":   score["breakdown"],
            "details":     score["details"],
        })

    results.sort(key=lambda x: x["match_score"], reverse=True)
    return results

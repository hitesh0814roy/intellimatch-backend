"""
IntelliMatch – Matching Routes
GET  /api/matching/jobs          – candidate: ranked job recommendations
GET  /api/matching/candidates/<job_id>  – employer: ranked applicants for a job
POST /api/matching/score         – ad-hoc score for any resume x job pair
"""

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db
from app.models import User, Job, Resume, Application
from app.utils.matcher import (
    compute_match_score,
    rank_jobs_for_candidate,
    rank_candidates,
)

matching_bp = Blueprint("matching", __name__)


def _get_user() -> User | None:
    return db.session.get(User, int(get_jwt_identity()))


def _resume_to_dict(resume: Resume) -> dict:
    return {
        "skills":           resume.skills or [],
        "experience_years": resume.experience_years or 0,
        "job_titles":       resume.job_titles or [],
    }


def _job_to_dict(job: Job) -> dict:
    return {
        "id":               job.id,
        "title":            job.title,
        "company_name":     job.company_name,
        "description":      job.description,
        "location":         job.location,
        "job_type":         job.job_type,
        "salary_min":       job.salary_min,
        "salary_max":       job.salary_max,
        "experience_min":   job.experience_min,
        "required_skills":  job.required_skills or [],
        "preferred_skills": job.preferred_skills or [],
        "created_at":       job.created_at.isoformat(),
        "application_count": len(job.applications),
    }


# ─────────────────────────────────────────────────────────────────────────────
#  GET /api/matching/jobs  – personalised ranked job list for a candidate
# ─────────────────────────────────────────────────────────────────────────────
@matching_bp.get("/jobs")
@jwt_required()
def matched_jobs():
    user = _get_user()
    if not user or user.role != "candidate":
        return jsonify({"error": "Candidate access required"}), 403

    if not user.resume:
        return jsonify({
            "error":   "Upload a resume first to get personalised matches",
            "matches": [],
        }), 200

    min_score = float(request.args.get("min_score", 0))
    limit     = min(int(request.args.get("limit", 50)), 200)

    # Fetch all active jobs
    all_jobs  = Job.query.filter_by(is_active=True).all()
    job_dicts = [_job_to_dict(j) for j in all_jobs]

    resume_dict = _resume_to_dict(user.resume)
    ranked      = rank_jobs_for_candidate(job_dicts, resume_dict, user.location or "")

    # Filter by minimum score
    ranked = [r for r in ranked if r["match_score"] >= min_score][:limit]

    # Mark already-applied jobs
    applied_ids = {
        a.job_id for a in Application.query.filter_by(candidate_id=user.id).all()
    }
    for r in ranked:
        r["already_applied"] = r["id"] in applied_ids

    return jsonify({
        "total":   len(ranked),
        "matches": ranked,
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
#  GET /api/matching/candidates/<job_id>  – ranked applicants for a job
# ─────────────────────────────────────────────────────────────────────────────
@matching_bp.get("/candidates/<int:job_id>")
@jwt_required()
def ranked_candidates(job_id: int):
    user = _get_user()
    if not user or user.role != "employer":
        return jsonify({"error": "Employer access required"}), 403

    job = db.session.get(Job, job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    if job.employer_id != user.id:
        return jsonify({"error": "Not authorised"}), 403

    # Get all applicants with resumes
    applications = (
        Application.query
        .filter_by(job_id=job_id)
        .join(User, Application.candidate_id == User.id)
        .all()
    )

    candidates_data = []
    for app in applications:
        cand = app.candidate
        if cand and cand.resume:
            candidates_data.append({
                "user_id":    cand.id,
                "full_name":  cand.full_name,
                "email":      cand.email,
                "location":   cand.location or "",
                "resume":     _resume_to_dict(cand.resume),
                "app_status": app.status,
                "applied_at": app.applied_at.isoformat(),
            })

    job_dict = _job_to_dict(job)
    ranked   = rank_candidates(candidates_data, job_dict)

    # Merge application status back in
    status_map = {a.candidate_id: a.status for a in applications}
    for r in ranked:
        r["app_status"] = status_map.get(r["user_id"], "applied")

    return jsonify({
        "job_id":     job_id,
        "job_title":  job.title,
        "total":      len(ranked),
        "candidates": ranked,
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
#  POST /api/matching/score  – ad-hoc match score calculation
# ─────────────────────────────────────────────────────────────────────────────
@matching_bp.post("/score")
@jwt_required()
def compute_score():
    """
    Body: { candidate_id: int, job_id: int }
    or   { resume: {...}, job: {...} }
    """
    data = request.get_json(silent=True) or {}

    if "candidate_id" in data and "job_id" in data:
        candidate = db.session.get(User, data["candidate_id"])
        job       = db.session.get(Job, data["job_id"])
        if not candidate or not job:
            return jsonify({"error": "Candidate or Job not found"}), 404
        if not candidate.resume:
            return jsonify({"error": "Candidate has no resume"}), 400

        resume_dict = _resume_to_dict(candidate.resume)
        job_dict    = _job_to_dict(job)
        location    = candidate.location or ""

    elif "resume" in data and "job" in data:
        resume_dict = data["resume"]
        job_dict    = data["job"]
        location    = data.get("location", "")

    else:
        return jsonify({"error": "Provide (candidate_id + job_id) or (resume + job)"}), 400

    result = compute_match_score(resume_dict, job_dict, location)
    return jsonify(result), 200

"""
IntelliMatch – Analytics Routes
GET /api/analytics/employer    – hiring funnel, top skills, match stats
GET /api/analytics/candidate   – application pipeline, match distribution
GET /api/analytics/platform    – admin: platform-wide stats
"""

from collections import Counter
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy import func

from app import db
from app.models import User, Job, Application, Resume

analytics_bp = Blueprint("analytics", __name__)


def _get_user() -> User | None:
    return db.session.get(User, int(get_jwt_identity()))


# ─────────────────────────────────────────────────────────────────────────────
#  GET /api/analytics/employer
# ─────────────────────────────────────────────────────────────────────────────
@analytics_bp.get("/employer")
@jwt_required()
def employer_analytics():
    user = _get_user()
    if not user or user.role != "employer":
        return jsonify({"error": "Employer access required"}), 403

    jobs = Job.query.filter_by(employer_id=user.id).all()
    job_ids = [j.id for j in jobs]

    if not job_ids:
        return jsonify({
            "active_jobs":      0,
            "total_apps":       0,
            "avg_match_score":  0,
            "funnel":           {},
            "top_skills":       [],
            "score_distribution": [],
        }), 200

    apps = Application.query.filter(Application.job_id.in_(job_ids)).all()

    # Funnel breakdown
    funnel: dict[str, int] = Counter(a.status for a in apps)
    funnel_ordered = {
        stage: funnel.get(stage, 0)
        for stage in ("applied", "reviewing", "interview", "offered", "rejected")
    }

    # Average match score
    scores    = [a.match_score for a in apps if a.match_score]
    avg_score = round(sum(scores) / len(scores), 1) if scores else 0

    # Top required skills across all postings
    skill_counter: Counter = Counter()
    for job in jobs:
        for skill in (job.required_skills or []):
            skill_counter[skill] += 1
    top_skills = [{"skill": s, "count": c} for s, c in skill_counter.most_common(10)]

    # Score distribution buckets
    buckets = {"90-100": 0, "75-89": 0, "60-74": 0, "0-59": 0}
    for score in scores:
        if score >= 90:
            buckets["90-100"] += 1
        elif score >= 75:
            buckets["75-89"] += 1
        elif score >= 60:
            buckets["60-74"] += 1
        else:
            buckets["0-59"] += 1
    score_dist = [{"range": k, "count": v} for k, v in buckets.items()]

    return jsonify({
        "active_jobs":        sum(1 for j in jobs if j.is_active),
        "total_jobs":         len(jobs),
        "total_apps":         len(apps),
        "avg_match_score":    avg_score,
        "funnel":             funnel_ordered,
        "top_skills":         top_skills,
        "score_distribution": score_dist,
        "interviews_scheduled": funnel.get("interview", 0),
        "offers_made":        funnel.get("offered", 0),
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
#  GET /api/analytics/candidate
# ─────────────────────────────────────────────────────────────────────────────
@analytics_bp.get("/candidate")
@jwt_required()
def candidate_analytics():
    user = _get_user()
    if not user or user.role != "candidate":
        return jsonify({"error": "Candidate access required"}), 403

    apps = Application.query.filter_by(candidate_id=user.id).all()

    pipeline = Counter(a.status for a in apps)
    scores   = [a.match_score for a in apps if a.match_score]

    # Skill gap analysis: skills in applied jobs that candidate doesn't have
    candidate_skills = set(s.lower() for s in (user.resume.skills if user.resume else []))
    gap_counter: Counter = Counter()
    for app in apps:
        for skill in (app.job.required_skills or []):
            if skill.lower() not in candidate_skills:
                gap_counter[skill] += 1
    skill_gaps = [{"skill": s, "missing_in_jobs": c} for s, c in gap_counter.most_common(8)]

    return jsonify({
        "total_applications":  len(apps),
        "pipeline":            dict(pipeline),
        "avg_match_score":     round(sum(scores) / len(scores), 1) if scores else 0,
        "highest_score":       max(scores, default=0),
        "skill_gaps":          skill_gaps,
        "profile_complete":    bool(user.resume),
        "skills_count":        len(user.resume.skills) if user.resume else 0,
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
#  GET /api/analytics/platform  – overall platform stats (public)
# ─────────────────────────────────────────────────────────────────────────────
@analytics_bp.get("/platform")
def platform_stats():
    total_users      = User.query.count()
    total_candidates = User.query.filter_by(role="candidate").count()
    total_employers  = User.query.filter_by(role="employer").count()
    total_jobs       = Job.query.filter_by(is_active=True).count()
    total_apps       = Application.query.count()
    avg_score_row    = db.session.query(func.avg(Application.match_score)).scalar()

    return jsonify({
        "total_users":      total_users,
        "total_candidates": total_candidates,
        "total_employers":  total_employers,
        "active_jobs":      total_jobs,
        "total_applications": total_apps,
        "avg_match_score":  round(float(avg_score_row or 0), 1),
    }), 200

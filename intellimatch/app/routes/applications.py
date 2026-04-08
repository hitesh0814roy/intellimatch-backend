"""
IntelliMatch – Applications Routes
POST   /api/applications/                   – candidate: apply to a job
GET    /api/applications/mine               – candidate: my applications
GET    /api/applications/job/<job_id>       – employer: applications for a job
PATCH  /api/applications/<id>/status        – employer: update status
DELETE /api/applications/<id>               – candidate: withdraw application
"""

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db
from app.models import User, Job, Application, Resume
from app.utils.matcher import compute_match_score

applications_bp = Blueprint("applications", __name__)


def _get_user() -> User | None:
    return db.session.get(User, int(get_jwt_identity()))


# ─────────────────────────────────────────────────────────────────────────────
#  POST /api/applications/  – one-click apply
# ─────────────────────────────────────────────────────────────────────────────
@applications_bp.post("/")
@jwt_required()
def apply():
    user = _get_user()
    if not user or user.role != "candidate":
        return jsonify({"error": "Candidate access required"}), 403

    data   = request.get_json(silent=True) or {}
    job_id = data.get("job_id")
    if not job_id:
        return jsonify({"error": "job_id is required"}), 400

    job = db.session.get(Job, job_id)
    if not job or not job.is_active:
        return jsonify({"error": "Job not found or no longer active"}), 404

    # Already applied?
    existing = Application.query.filter_by(
        candidate_id=user.id, job_id=job_id
    ).first()
    if existing:
        return jsonify({"error": "You have already applied to this job"}), 409

    # Compute match score
    score_result = {"total_score": 0, "breakdown": {}}
    if user.resume:
        resume_dict = {
            "skills":           user.resume.skills or [],
            "experience_years": user.resume.experience_years or 0,
            "job_titles":       user.resume.job_titles or [],
        }
        job_dict = {
            "title":            job.title,
            "required_skills":  job.required_skills or [],
            "preferred_skills": job.preferred_skills or [],
            "experience_min":   job.experience_min or 0,
            "location":         job.location or "",
        }
        score_result = compute_match_score(resume_dict, job_dict, user.location or "")

    app = Application(
        candidate_id    = user.id,
        job_id          = job_id,
        match_score     = score_result["total_score"],
        score_breakdown = score_result.get("breakdown", {}),
        cover_letter    = data.get("cover_letter", ""),
        status          = "applied",
    )
    db.session.add(app)
    db.session.commit()

    return jsonify({
        "message":     "Application submitted successfully!",
        "application": app.to_dict(),
        "match_score": score_result["total_score"],
        "grade":       score_result.get("grade", ""),
    }), 201


# ─────────────────────────────────────────────────────────────────────────────
#  GET /api/applications/mine
# ─────────────────────────────────────────────────────────────────────────────
@applications_bp.get("/mine")
@jwt_required()
def my_applications():
    user = _get_user()
    if not user or user.role != "candidate":
        return jsonify({"error": "Candidate access required"}), 403

    apps = (
        Application.query
        .filter_by(candidate_id=user.id)
        .order_by(Application.applied_at.desc())
        .all()
    )
    return jsonify({
        "total":        len(apps),
        "applications": [a.to_dict() for a in apps],
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
#  GET /api/applications/job/<job_id>  – employer view
# ─────────────────────────────────────────────────────────────────────────────
@applications_bp.get("/job/<int:job_id>")
@jwt_required()
def job_applications(job_id: int):
    user = _get_user()
    if not user or user.role != "employer":
        return jsonify({"error": "Employer access required"}), 403

    job = db.session.get(Job, job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    if job.employer_id != user.id:
        return jsonify({"error": "Not authorised"}), 403

    apps = (
        Application.query
        .filter_by(job_id=job_id)
        .order_by(Application.match_score.desc())  # AI-ranked
        .all()
    )

    return jsonify({
        "job_id":       job_id,
        "total":        len(apps),
        "applications": [a.to_dict() for a in apps],
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
#  PATCH /api/applications/<id>/status  – employer updates pipeline stage
# ─────────────────────────────────────────────────────────────────────────────
VALID_STATUSES = {"applied", "reviewing", "interview", "offered", "rejected"}

@applications_bp.patch("/<int:app_id>/status")
@jwt_required()
def update_status(app_id: int):
    user = _get_user()
    app  = db.session.get(Application, app_id)

    if not app:
        return jsonify({"error": "Application not found"}), 404

    # Only the employer who posted the job can update status
    if user.role != "employer" or app.job.employer_id != user.id:
        return jsonify({"error": "Not authorised"}), 403

    data   = request.get_json(silent=True) or {}
    status = data.get("status", "").lower()
    if status not in VALID_STATUSES:
        return jsonify({"error": f"Invalid status. Must be one of: {VALID_STATUSES}"}), 400

    app.status = status
    if "notes" in data:
        app.notes = data["notes"]
    db.session.commit()

    return jsonify({
        "message":     "Status updated",
        "application": app.to_dict(),
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
#  DELETE /api/applications/<id>  – candidate withdraws
# ─────────────────────────────────────────────────────────────────────────────
@applications_bp.delete("/<int:app_id>")
@jwt_required()
def withdraw(app_id: int):
    user = _get_user()
    app  = db.session.get(Application, app_id)

    if not app:
        return jsonify({"error": "Application not found"}), 404
    if app.candidate_id != user.id:
        return jsonify({"error": "Not authorised"}), 403
    if app.status in ("offered", "interview"):
        return jsonify({"error": "Cannot withdraw after reaching interview/offer stage"}), 400

    db.session.delete(app)
    db.session.commit()
    return jsonify({"message": "Application withdrawn"}), 200

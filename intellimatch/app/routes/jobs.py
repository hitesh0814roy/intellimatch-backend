"""
IntelliMatch – Jobs Routes
GET    /api/jobs               – list / search jobs
POST   /api/jobs               – employer: create job
GET    /api/jobs/<id>          – single job detail
PATCH  /api/jobs/<id>          – employer: update job
DELETE /api/jobs/<id>          – employer: delete job
GET    /api/jobs/my-postings   – employer: own jobs
"""

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models import User, Job

jobs_bp = Blueprint("jobs", __name__)


def _get_current_user() -> User | None:
    user_id = int(get_jwt_identity())
    return db.session.get(User, user_id)


def _require_employer(user: User):
    if user.role != "employer":
        return jsonify({"error": "Employer access required"}), 403
    return None


# ─────────────────────────────────────────────────────────────────────────────
#  GET /api/jobs  – public job listing with search
# ─────────────────────────────────────────────────────────────────────────────
@jobs_bp.get("/")
def list_jobs():
    q         = request.args.get("q", "").strip()
    location  = request.args.get("location", "").strip()
    job_type  = request.args.get("job_type", "").strip()
    page      = int(request.args.get("page", 1))
    per_page  = min(int(request.args.get("per_page", 20)), 100)

    query = Job.query.filter_by(is_active=True)

    if q:
        like = f"%{q}%"
        query = query.filter(
            db.or_(
                Job.title.ilike(like),
                Job.description.ilike(like),
                Job.company_name.ilike(like),
            )
        )
    if location:
        query = query.filter(
            db.or_(
                Job.location.ilike(f"%{location}%"),
                Job.location.ilike("%remote%"),
            )
        )
    if job_type:
        query = query.filter(Job.job_type.ilike(f"%{job_type}%"))

    pagination = query.order_by(Job.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return jsonify({
        "jobs":        [j.to_dict() for j in pagination.items],
        "total":       pagination.total,
        "page":        page,
        "per_page":    per_page,
        "total_pages": pagination.pages,
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
#  POST /api/jobs  – create job (employer only)
# ─────────────────────────────────────────────────────────────────────────────
@jobs_bp.post("/")
@jwt_required()
def create_job():
    user = _get_current_user()
    err  = _require_employer(user)
    if err:
        return err

    data = request.get_json(silent=True) or {}

    if not data.get("title"):
        return jsonify({"error": "Job title is required"}), 400

    def _parse_skills(raw) -> list[str]:
        """Accept list or comma-separated string."""
        if isinstance(raw, list):
            return [s.strip() for s in raw if s.strip()]
        if isinstance(raw, str):
            return [s.strip() for s in raw.split(",") if s.strip()]
        return []

    job = Job(
        employer_id      = user.id,
        title            = data["title"].strip(),
        company_name     = data.get("company_name", user.full_name).strip(),
        description      = data.get("description", "").strip(),
        location         = data.get("location", "").strip(),
        job_type         = data.get("job_type", "Full-time").strip(),
        salary_min       = data.get("salary_min"),
        salary_max       = data.get("salary_max"),
        experience_min   = float(data.get("experience_min", 0) or 0),
        required_skills  = _parse_skills(data.get("required_skills", [])),
        preferred_skills = _parse_skills(data.get("preferred_skills", [])),
    )
    db.session.add(job)
    db.session.commit()

    return jsonify({
        "message": "Job posted successfully",
        "job":     job.to_dict(),
    }), 201


# ─────────────────────────────────────────────────────────────────────────────
#  GET /api/jobs/my-postings  – employer's own jobs
# ─────────────────────────────────────────────────────────────────────────────
@jobs_bp.get("/my-postings")
@jwt_required()
def my_postings():
    user = _get_current_user()
    err  = _require_employer(user)
    if err:
        return err

    jobs = Job.query.filter_by(employer_id=user.id).order_by(Job.created_at.desc()).all()
    return jsonify({"jobs": [j.to_dict() for j in jobs]}), 200


# ─────────────────────────────────────────────────────────────────────────────
#  GET /api/jobs/<id>
# ─────────────────────────────────────────────────────────────────────────────
@jobs_bp.get("/<int:job_id>")
def get_job(job_id: int):
    job = db.session.get(Job, job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    return jsonify({"job": job.to_dict()}), 200


# ─────────────────────────────────────────────────────────────────────────────
#  PATCH /api/jobs/<id>
# ─────────────────────────────────────────────────────────────────────────────
@jobs_bp.patch("/<int:job_id>")
@jwt_required()
def update_job(job_id: int):
    user = _get_current_user()
    job  = db.session.get(Job, job_id)

    if not job:
        return jsonify({"error": "Job not found"}), 404
    if job.employer_id != user.id:
        return jsonify({"error": "Not authorised"}), 403

    data     = request.get_json(silent=True) or {}
    editable = ("title", "description", "location", "job_type",
                "salary_min", "salary_max", "experience_min",
                "required_skills", "preferred_skills", "is_active",
                "company_name")
    for field in editable:
        if field in data:
            setattr(job, field, data[field])

    db.session.commit()
    return jsonify({"message": "Job updated", "job": job.to_dict()}), 200


# ─────────────────────────────────────────────────────────────────────────────
#  DELETE /api/jobs/<id>
# ─────────────────────────────────────────────────────────────────────────────
@jobs_bp.delete("/<int:job_id>")
@jwt_required()
def delete_job(job_id: int):
    user = _get_current_user()
    job  = db.session.get(Job, job_id)

    if not job:
        return jsonify({"error": "Job not found"}), 404
    if job.employer_id != user.id:
        return jsonify({"error": "Not authorised"}), 403

    db.session.delete(job)
    db.session.commit()
    return jsonify({"message": "Job deleted"}), 200

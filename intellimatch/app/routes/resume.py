"""
IntelliMatch – Resume Routes
POST  /api/resume/upload       – upload + parse resume
GET   /api/resume/             – get current user's parsed resume
PATCH /api/resume/skills       – manually update skills list
DELETE /api/resume/            – delete resume
"""

import os
from datetime import datetime, timezone
from pathlib import Path

from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.utils import secure_filename

from app import db
from app.models import User, Resume
from app.utils.parser import parse_resume
from app.utils.recommender import generate_smart_suggestions


resume_bp = Blueprint("resume", __name__)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt"}


def _allowed(filename: str) -> bool:
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS


def _get_user() -> User | None:
    return db.session.get(User, int(get_jwt_identity()))


# ─────────────────────────────────────────────────────────────────────────────
#  POST /api/resume/upload
# ─────────────────────────────────────────────────────────────────────────────
@resume_bp.post("/upload")
@jwt_required()
def upload_resume():
    user = _get_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    if user.role != "candidate":
        return jsonify({"error": "Only candidates can upload resumes"}), 403

    if "file" not in request.files:
        return jsonify({"error": "No file provided (field name: 'file')"}), 400

    file = request.files["file"]
    if not file.filename:
        return jsonify({"error": "Empty filename"}), 400
    if not _allowed(file.filename):
        return jsonify({"error": f"Unsupported file type. Allowed: {ALLOWED_EXTENSIONS}"}), 415

    # Read bytes before saving (needed for parsing)
    file_bytes = file.read()

    # Save to disk
    safe_name   = secure_filename(file.filename)
    save_name   = f"user_{user.id}_{safe_name}"
    upload_dir  = current_app.config["UPLOAD_FOLDER"]
    save_path   = os.path.join(upload_dir, save_name)
    with open(save_path, "wb") as f:
        f.write(file_bytes)

    # NLP parse
    parsed = parse_resume(file_bytes, file.filename)

    # Upsert resume record
    resume = user.resume or Resume(user_id=user.id)
    resume.filename         = file.filename
    resume.file_path        = save_path
    resume.raw_text         = parsed["raw_text"]
    resume.skills           = parsed["skills"]
    resume.experience_years = parsed["experience_years"]
    resume.job_titles       = parsed["job_titles"]
    resume.education        = parsed["education"]
    resume.certifications   = parsed["certifications"]
    resume.summary          = parsed["summary"]
    resume.parsed_at        = datetime.now(timezone.utc)

    if not resume.id:
        db.session.add(resume)

    db.session.commit()

    # Generate Smart Suggestions (Role/Company Recommender)
    suggestions = generate_smart_suggestions(parsed)

    return jsonify({
        "message":         "Resume uploaded and parsed successfully",
        "resume":          resume.to_dict(),
        "skills_extracted": len(resume.skills),
        "smart_suggestions": suggestions,
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
#  GET /api/resume/
# ─────────────────────────────────────────────────────────────────────────────
@resume_bp.get("/")
@jwt_required()
def get_resume():
    user = _get_user()
    if not user or not user.resume:
        return jsonify({"error": "No resume found — please upload one"}), 404

    # Re-generate suggestions based on stored resume data
    suggestions = generate_smart_suggestions(user.resume.to_dict())

    return jsonify({
        "resume":            user.resume.to_dict(),
        "smart_suggestions": suggestions,
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
#  PATCH /api/resume/skills  – let candidate manually adjust extracted skills
# ─────────────────────────────────────────────────────────────────────────────
@resume_bp.patch("/skills")
@jwt_required()
def update_skills():
    user = _get_user()
    if not user or not user.resume:
        return jsonify({"error": "Upload a resume first"}), 404

    data = request.get_json(silent=True) or {}
    skills = data.get("skills")
    if not isinstance(skills, list):
        return jsonify({"error": "'skills' must be a JSON array of strings"}), 400

    user.resume.skills = [str(s).strip() for s in skills if str(s).strip()]
    db.session.commit()
    return jsonify({
        "message": "Skills updated",
        "skills":  user.resume.skills,
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
#  DELETE /api/resume/
# ─────────────────────────────────────────────────────────────────────────────
@resume_bp.delete("/")
@jwt_required()
def delete_resume():
    user = _get_user()
    if not user or not user.resume:
        return jsonify({"error": "No resume to delete"}), 404

    # Remove file from disk
    try:
        if user.resume.file_path and os.path.exists(user.resume.file_path):
            os.remove(user.resume.file_path)
    except OSError:
        pass

    db.session.delete(user.resume)
    db.session.commit()
    return jsonify({"message": "Resume deleted"}), 200

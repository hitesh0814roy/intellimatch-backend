"""
IntelliMatch – Auth Routes
POST /api/auth/register
POST /api/auth/login
GET  /api/auth/me
POST /api/auth/logout
"""

from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    create_access_token,
    jwt_required,
    get_jwt_identity,
)
from app import db, bcrypt
from app.models import User

auth_bp = Blueprint("auth", __name__)


def _validate_required(data: dict, fields: list[str]):
    missing = [f for f in fields if not data.get(f)]
    if missing:
        return f"Missing required fields: {', '.join(missing)}"
    return None


# ─────────────────────────────────────────────────────────────────────────────
#  POST /api/auth/register
# ─────────────────────────────────────────────────────────────────────────────
@auth_bp.post("/register")
def register():
    data = request.get_json(silent=True) or {}

    err = _validate_required(data, ["email", "password", "full_name", "role"])
    if err:
        return jsonify({"error": err}), 400

    if data["role"] not in ("candidate", "employer"):
        return jsonify({"error": "role must be 'candidate' or 'employer'"}), 400

    if len(data["password"]) < 8:
        return jsonify({"error": "Password must be at least 8 characters"}), 400

    if User.query.filter_by(email=data["email"].lower()).first():
        return jsonify({"error": "Email already registered"}), 409

    hashed = bcrypt.generate_password_hash(data["password"]).decode("utf-8")
    user = User(
        email=data["email"].lower().strip(),
        password=hashed,
        full_name=data["full_name"].strip(),
        role=data["role"],
        location=data.get("location", "").strip(),
    )
    db.session.add(user)
    db.session.commit()

    token = create_access_token(identity=str(user.id))
    return jsonify({
        "message": "Account created successfully",
        "access_token": token,
        "user": user.to_dict(),
    }), 201


# ─────────────────────────────────────────────────────────────────────────────
#  POST /api/auth/login
# ─────────────────────────────────────────────────────────────────────────────
@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}

    err = _validate_required(data, ["email", "password"])
    if err:
        return jsonify({"error": err}), 400

    user = User.query.filter_by(email=data["email"].lower()).first()
    if not user or not bcrypt.check_password_hash(user.password, data["password"]):
        return jsonify({"error": "Invalid email or password"}), 401

    token = create_access_token(identity=str(user.id))
    return jsonify({
        "message": "Login successful",
        "access_token": token,
        "user": user.to_dict(),
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
#  GET /api/auth/me
# ─────────────────────────────────────────────────────────────────────────────
@auth_bp.get("/me")
@jwt_required()
def me():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify({"user": user.to_dict()}), 200


# ─────────────────────────────────────────────────────────────────────────────
#  PATCH /api/auth/me  – update profile
# ─────────────────────────────────────────────────────────────────────────────
@auth_bp.patch("/me")
@jwt_required()
def update_profile():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    data = request.get_json(silent=True) or {}
    allowed = ("full_name", "location")
    for field in allowed:
        if field in data:
            setattr(user, field, data[field])

    db.session.commit()
    return jsonify({"message": "Profile updated", "user": user.to_dict()}), 200

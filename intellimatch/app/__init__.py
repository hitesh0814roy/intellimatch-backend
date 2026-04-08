"""
IntelliMatch Flask Application Factory
"""

import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_cors import CORS
from flask_bcrypt import Bcrypt
from dotenv import load_dotenv

load_dotenv()

# ── Extensions (created here, initialised in create_app) ─────────────────────
db       = SQLAlchemy()
migrate  = Migrate()
jwt      = JWTManager()
bcrypt   = Bcrypt()


def create_app(config_name: str = "development") -> Flask:
    """Application factory."""
    app = Flask(__name__, instance_relative_config=True)

    # ── Configuration ─────────────────────────────────────────────────────────
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY", "dev-secret-key"),
        SQLALCHEMY_DATABASE_URI=os.getenv(
            "DATABASE_URL",
            "sqlite:///intellimatch.db",
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        JWT_SECRET_KEY=os.getenv("JWT_SECRET_KEY", "jwt-dev-secret"),
        JWT_ACCESS_TOKEN_EXPIRES=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES", 86400)),
        MAX_CONTENT_LENGTH=int(os.getenv("MAX_CONTENT_LENGTH", 10 * 1024 * 1024)),
        UPLOAD_FOLDER=os.getenv("UPLOAD_FOLDER", "uploads"),
    )

    # ── Ensure upload folder exists ───────────────────────────────────────────
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # ── Initialise extensions ─────────────────────────────────────────────────
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    bcrypt.init_app(app)
    CORS(
        app,
        resources={r"/api/*": {"origins": os.getenv("CORS_ORIGINS", "*").split(",")}},
        supports_credentials=True,
    )

    # ── Register blueprints ───────────────────────────────────────────────────
    from app.routes.auth      import auth_bp
    from app.routes.jobs      import jobs_bp
    from app.routes.resume    import resume_bp
    from app.routes.matching  import matching_bp
    from app.routes.applications import applications_bp
    from app.routes.analytics import analytics_bp

    app.register_blueprint(auth_bp,          url_prefix="/api/auth")
    app.register_blueprint(jobs_bp,          url_prefix="/api/jobs")
    app.register_blueprint(resume_bp,        url_prefix="/api/resume")
    app.register_blueprint(matching_bp,      url_prefix="/api/matching")
    app.register_blueprint(applications_bp,  url_prefix="/api/applications")
    app.register_blueprint(analytics_bp,     url_prefix="/api/analytics")

    # ── Health check ──────────────────────────────────────────────────────────
    @app.get("/api/health")
    def health():
        return {"status": "ok", "service": "IntelliMatch API", "version": "1.0.0"}

    return app
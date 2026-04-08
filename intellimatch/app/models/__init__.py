"""
IntelliMatch – Database Models
Tables: users, resumes, jobs, applications
"""

from datetime import datetime, timezone
from app import db


# ─────────────────────────────────────────────────────────────────────────────
#  User
# ─────────────────────────────────────────────────────────────────────────────
class User(db.Model):
    __tablename__ = "users"

    id         = db.Column(db.Integer, primary_key=True)
    email      = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password   = db.Column(db.String(255), nullable=False)
    full_name  = db.Column(db.String(150), nullable=False)
    role       = db.Column(db.Enum("candidate", "employer", name="user_role"), nullable=False)
    location   = db.Column(db.String(150))
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc),
                           onupdate=lambda: datetime.now(timezone.utc))

    # Relationships
    resume       = db.relationship("Resume",      back_populates="user",  uselist=False, cascade="all, delete-orphan")
    jobs_posted  = db.relationship("Job",         back_populates="employer", cascade="all, delete-orphan")
    applications = db.relationship("Application", back_populates="candidate", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id":         self.id,
            "email":      self.email,
            "full_name":  self.full_name,
            "role":       self.role,
            "location":   self.location,
            "created_at": self.created_at.isoformat(),
        }


# ─────────────────────────────────────────────────────────────────────────────
#  Resume
# ─────────────────────────────────────────────────────────────────────────────
class Resume(db.Model):
    __tablename__ = "resumes"

    id              = db.Column(db.Integer, primary_key=True)
    user_id         = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True)
    filename        = db.Column(db.String(255))
    file_path       = db.Column(db.String(500))
    raw_text        = db.Column(db.Text)

    # NLP-extracted fields (stored as JSON arrays / strings)
    skills          = db.Column(db.JSON, default=list)        # ["Python", "SQL", ...]
    experience_years = db.Column(db.Float, default=0)
    job_titles      = db.Column(db.JSON, default=list)        # ["Data Analyst", ...]
    education       = db.Column(db.JSON, default=list)        # ["BSc Computer Science"]
    certifications  = db.Column(db.JSON, default=list)
    summary         = db.Column(db.Text)

    parsed_at       = db.Column(db.DateTime)
    created_at      = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at      = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc),
                                onupdate=lambda: datetime.now(timezone.utc))

    user = db.relationship("User", back_populates="resume")

    def to_dict(self):
        return {
            "id":               self.id,
            "user_id":          self.user_id,
            "filename":         self.filename,
            "skills":           self.skills or [],
            "experience_years": self.experience_years,
            "job_titles":       self.job_titles or [],
            "education":        self.education or [],
            "certifications":   self.certifications or [],
            "summary":          self.summary,
            "parsed_at":        self.parsed_at.isoformat() if self.parsed_at else None,
        }


# ─────────────────────────────────────────────────────────────────────────────
#  Job
# ─────────────────────────────────────────────────────────────────────────────
class Job(db.Model):
    __tablename__ = "jobs"

    id                = db.Column(db.Integer, primary_key=True)
    employer_id       = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title             = db.Column(db.String(200), nullable=False)
    company_name      = db.Column(db.String(200))
    description       = db.Column(db.Text)
    location          = db.Column(db.String(150))
    job_type          = db.Column(db.String(50))          # full-time / part-time / contract
    salary_min        = db.Column(db.Integer)
    salary_max        = db.Column(db.Integer)
    experience_min    = db.Column(db.Float, default=0)    # years
    required_skills   = db.Column(db.JSON, default=list)  # ["Python", "SQL"]
    preferred_skills  = db.Column(db.JSON, default=list)  # ["AWS", "Docker"]
    is_active         = db.Column(db.Boolean, default=True)
    created_at        = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at        = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc),
                                  onupdate=lambda: datetime.now(timezone.utc))

    employer     = db.relationship("User",        back_populates="jobs_posted")
    applications = db.relationship("Application", back_populates="job", cascade="all, delete-orphan")

    def to_dict(self, include_score=None):
        data = {
            "id":               self.id,
            "employer_id":      self.employer_id,
            "title":            self.title,
            "company_name":     self.company_name,
            "description":      self.description,
            "location":         self.location,
            "job_type":         self.job_type,
            "salary_min":       self.salary_min,
            "salary_max":       self.salary_max,
            "experience_min":   self.experience_min,
            "required_skills":  self.required_skills or [],
            "preferred_skills": self.preferred_skills or [],
            "is_active":        self.is_active,
            "created_at":       self.created_at.isoformat(),
            "application_count": len(self.applications),
        }
        if include_score is not None:
            data["match_score"] = include_score
        return data


# ─────────────────────────────────────────────────────────────────────────────
#  Application
# ─────────────────────────────────────────────────────────────────────────────
class Application(db.Model):
    __tablename__ = "applications"

    id           = db.Column(db.Integer, primary_key=True)
    candidate_id = db.Column(db.Integer, db.ForeignKey("users.id"),  nullable=False)
    job_id       = db.Column(db.Integer, db.ForeignKey("jobs.id"),   nullable=False)
    match_score  = db.Column(db.Float,   default=0)
    score_breakdown = db.Column(db.JSON, default=dict)   # {skills, experience, title, location}
    status       = db.Column(
        db.Enum("applied", "reviewing", "interview", "offered", "rejected", name="app_status"),
        default="applied",
        nullable=False,
    )
    cover_letter = db.Column(db.Text)
    notes        = db.Column(db.Text)     # employer notes
    applied_at   = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at   = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc),
                             onupdate=lambda: datetime.now(timezone.utc))

    # Unique: one application per candidate per job
    __table_args__ = (
        db.UniqueConstraint("candidate_id", "job_id", name="uq_candidate_job"),
    )

    candidate = db.relationship("User", back_populates="applications")
    job       = db.relationship("Job",  back_populates="applications")

    def to_dict(self):
        return {
            "id":              self.id,
            "candidate_id":    self.candidate_id,
            "job_id":          self.job_id,
            "job_title":       self.job.title if self.job else None,
            "company_name":    self.job.company_name if self.job else None,
            "candidate_name":  self.candidate.full_name if self.candidate else None,
            "match_score":     self.match_score,
            "score_breakdown": self.score_breakdown or {},
            "status":          self.status,
            "cover_letter":    self.cover_letter,
            "notes":           self.notes,
            "applied_at":      self.applied_at.isoformat(),
            "updated_at":      self.updated_at.isoformat(),
        }

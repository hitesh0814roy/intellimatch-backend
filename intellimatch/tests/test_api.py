"""
IntelliMatch – Test Suite
Run with: pytest tests/ -v
"""

import json
import pytest
from app import create_app, db
from app.models import User, Job, Resume, Application
from app import bcrypt


# ─────────────────────────────────────────────────────────────────────────────
#  Fixtures
# ─────────────────────────────────────────────────────────────────────────────
@pytest.fixture(scope="session")
def app():
    application = create_app()
    application.config.update({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "JWT_SECRET_KEY": "test-secret",
    })
    with application.app_context():
        db.create_all()
        yield application
        db.drop_all()


@pytest.fixture(scope="session")
def client(app):
    return app.test_client()


@pytest.fixture(scope="session")
def tokens(client):
    """Register and log in both a candidate and employer, return tokens."""
    # Register candidate
    r = client.post("/api/auth/register", json={
        "email": "test_candidate@example.com",
        "password": "password123",
        "full_name": "Test Candidate",
        "role": "candidate",
        "location": "Austin, TX",
    })
    cand_token = r.get_json()["access_token"]

    # Register employer
    r = client.post("/api/auth/register", json={
        "email": "test_employer@example.com",
        "password": "password123",
        "full_name": "Test Employer",
        "role": "employer",
        "location": "Austin, TX",
    })
    emp_token = r.get_json()["access_token"]

    return {"candidate": cand_token, "employer": emp_token}


def auth(token):
    return {"Authorization": f"Bearer {token}"}


# ─────────────────────────────────────────────────────────────────────────────
#  Health check
# ─────────────────────────────────────────────────────────────────────────────
def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.get_json()
    assert data["status"] == "ok"
    assert "IntelliMatch" in data["service"]


# ─────────────────────────────────────────────────────────────────────────────
#  Auth tests
# ─────────────────────────────────────────────────────────────────────────────
class TestAuth:
    def test_register_missing_field(self, client):
        r = client.post("/api/auth/register", json={"email": "x@x.com"})
        assert r.status_code == 400

    def test_register_bad_role(self, client):
        r = client.post("/api/auth/register", json={
            "email": "x@x.com", "password": "12345678",
            "full_name": "X", "role": "admin",
        })
        assert r.status_code == 400

    def test_login_wrong_password(self, client):
        r = client.post("/api/auth/login", json={
            "email": "test_candidate@example.com",
            "password": "wrongpassword",
        })
        assert r.status_code == 401

    def test_me_requires_auth(self, client):
        r = client.get("/api/auth/me")
        assert r.status_code == 401

    def test_me_returns_user(self, client, tokens):
        r = client.get("/api/auth/me", headers=auth(tokens["candidate"]))
        assert r.status_code == 200
        assert r.get_json()["user"]["role"] == "candidate"

    def test_duplicate_email(self, client):
        r = client.post("/api/auth/register", json={
            "email": "test_candidate@example.com",
            "password": "password123",
            "full_name": "Dup", "role": "candidate",
        })
        assert r.status_code == 409


# ─────────────────────────────────────────────────────────────────────────────
#  Job tests
# ─────────────────────────────────────────────────────────────────────────────
class TestJobs:
    job_id = None

    def test_list_jobs_public(self, client):
        r = client.get("/api/jobs/")
        assert r.status_code == 200

    def test_create_job_as_candidate_fails(self, client, tokens):
        r = client.post("/api/jobs/", json={"title": "Test"}, headers=auth(tokens["candidate"]))
        assert r.status_code == 403

    def test_create_job_as_employer(self, client, tokens):
        r = client.post("/api/jobs/", json={
            "title": "Senior Python Developer",
            "location": "Austin, TX",
            "job_type": "Full-time",
            "experience_min": 3,
            "required_skills": ["Python", "SQL"],
            "preferred_skills": ["AWS"],
            "description": "Build cool stuff.",
        }, headers=auth(tokens["employer"]))
        assert r.status_code == 201
        data = r.get_json()
        assert data["job"]["title"] == "Senior Python Developer"
        TestJobs.job_id = data["job"]["id"]

    def test_get_single_job(self, client):
        r = client.get(f"/api/jobs/{TestJobs.job_id}")
        assert r.status_code == 200
        assert r.get_json()["job"]["id"] == TestJobs.job_id

    def test_my_postings(self, client, tokens):
        r = client.get("/api/jobs/my-postings", headers=auth(tokens["employer"]))
        assert r.status_code == 200
        assert len(r.get_json()["jobs"]) >= 1

    def test_search_jobs(self, client):
        r = client.get("/api/jobs/?q=Python")
        assert r.status_code == 200
        jobs = r.get_json()["jobs"]
        assert all("python" in j["title"].lower() or "python" in str(j.get("required_skills", "")).lower()
                   for j in jobs)

    def test_update_job(self, client, tokens):
        r = client.patch(f"/api/jobs/{TestJobs.job_id}",
                         json={"title": "Lead Python Developer"},
                         headers=auth(tokens["employer"]))
        assert r.status_code == 200
        assert r.get_json()["job"]["title"] == "Lead Python Developer"


# ─────────────────────────────────────────────────────────────────────────────
#  Matching tests
# ─────────────────────────────────────────────────────────────────────────────
class TestMatching:
    def test_ad_hoc_score(self, client, tokens):
        r = client.post("/api/matching/score", json={
            "resume": {
                "skills": ["Python", "SQL", "pandas"],
                "experience_years": 3,
                "job_titles": ["Data Analyst"],
            },
            "job": {
                "title": "Senior Python Developer",
                "required_skills": ["Python", "SQL"],
                "preferred_skills": ["AWS"],
                "experience_min": 2,
                "location": "Austin, TX",
            },
            "location": "Austin, TX",
        }, headers=auth(tokens["candidate"]))
        assert r.status_code == 200
        data = r.get_json()
        assert 0 <= data["total_score"] <= 100
        assert data["grade"] in ("Excellent", "Good", "Fair", "Poor")
        assert "breakdown" in data

    def test_matched_jobs_no_resume(self, client, tokens):
        r = client.get("/api/matching/jobs", headers=auth(tokens["candidate"]))
        # 200 with warning (no resume uploaded yet in test)
        assert r.status_code == 200


# ─────────────────────────────────────────────────────────────────────────────
#  Application tests
# ─────────────────────────────────────────────────────────────────────────────
class TestApplications:
    def test_apply_to_job(self, client, tokens):
        r = client.post("/api/applications/", json={
            "job_id": TestJobs.job_id,
            "cover_letter": "I am very interested!",
        }, headers=auth(tokens["candidate"]))
        assert r.status_code == 201
        data = r.get_json()
        assert data["application"]["status"] == "applied"

    def test_duplicate_apply(self, client, tokens):
        r = client.post("/api/applications/", json={"job_id": TestJobs.job_id},
                        headers=auth(tokens["candidate"]))
        assert r.status_code == 409

    def test_my_applications(self, client, tokens):
        r = client.get("/api/applications/mine", headers=auth(tokens["candidate"]))
        assert r.status_code == 200
        assert len(r.get_json()["applications"]) >= 1

    def test_job_applications_employer(self, client, tokens):
        r = client.get(f"/api/applications/job/{TestJobs.job_id}",
                       headers=auth(tokens["employer"]))
        assert r.status_code == 200

    def test_update_status(self, client, tokens, app):
        with app.app_context():
            application = Application.query.first()
            app_id = application.id

        r = client.patch(f"/api/applications/{app_id}/status",
                         json={"status": "reviewing"},
                         headers=auth(tokens["employer"]))
        assert r.status_code == 200
        assert r.get_json()["application"]["status"] == "reviewing"


# ─────────────────────────────────────────────────────────────────────────────
#  Matcher unit tests (no HTTP)
# ─────────────────────────────────────────────────────────────────────────────
class TestMatcherUnit:
    def test_perfect_match(self):
        from app.utils.matcher import compute_match_score
        result = compute_match_score(
            resume={"skills": ["Python", "SQL", "Django"],
                    "experience_years": 5, "job_titles": ["Senior Python Developer"]},
            job={"title": "Senior Python Developer",
                 "required_skills": ["Python", "SQL"],
                 "preferred_skills": ["Django"],
                 "experience_min": 3, "location": "Austin, TX"},
            candidate_location="Austin, TX",
        )
        assert result["total_score"] >= 90
        assert result["grade"] == "Excellent"

    def test_poor_match(self):
        from app.utils.matcher import compute_match_score
        result = compute_match_score(
            resume={"skills": ["Java", "Spring"],
                    "experience_years": 1, "job_titles": ["Junior Java Dev"]},
            job={"title": "Senior ML Engineer",
                 "required_skills": ["Python", "TensorFlow", "Spark"],
                 "preferred_skills": ["AWS"],
                 "experience_min": 6, "location": "Remote"},
            candidate_location="London, UK",
        )
        assert result["total_score"] < 50
        assert result["details"]["missing_skills"] == ["Python", "TensorFlow", "Spark"]

    def test_skill_aliases(self):
        from app.utils.matcher import compute_match_score
        # "k8s" should match "Kubernetes"
        result = compute_match_score(
            resume={"skills": ["k8s", "Docker", "Python"],
                    "experience_years": 3, "job_titles": ["DevOps Engineer"]},
            job={"title": "DevOps Engineer",
                 "required_skills": ["Kubernetes", "Docker"],
                 "preferred_skills": [],
                 "experience_min": 2, "location": "Remote"},
        )
        # Kubernetes should be matched via alias
        assert "Kubernetes" in result["details"]["required_matched"] or \
               result["breakdown"]["skills_score"] > 40

    def test_remote_location_always_matches(self):
        from app.utils.matcher import _location_match
        score = _location_match("Tokyo, Japan", "Remote")
        assert score == 10.0

    def test_rank_candidates(self):
        from app.utils.matcher import rank_candidates
        candidates = [
            {"user_id": 1, "full_name": "Alice", "email": "a@a.com", "location": "Austin, TX",
             "resume": {"skills": ["Python"], "experience_years": 2, "job_titles": ["Dev"]}},
            {"user_id": 2, "full_name": "Bob", "email": "b@b.com", "location": "Austin, TX",
             "resume": {"skills": ["Python", "SQL", "Django"], "experience_years": 5, "job_titles": ["Senior Python Dev"]}},
        ]
        job = {"title": "Senior Python Dev", "required_skills": ["Python", "SQL"],
               "preferred_skills": ["Django"], "experience_min": 3, "location": "Austin, TX"}
        ranked = rank_candidates(candidates, job)
        assert ranked[0]["user_id"] == 2  # Bob has better profile
        assert ranked[0]["match_score"] > ranked[1]["match_score"]

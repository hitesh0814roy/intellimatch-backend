"""
IntelliMatch – Application Entry Point
Run with:  flask run  or  gunicorn run:app
"""

from app import create_app, db

app = create_app()


@app.cli.command("init-db")
def init_db():
    """Create all database tables."""
    with app.app_context():
        db.create_all()
        print("✅ Database tables created.")


@app.cli.command("seed-db")
def seed_db():
    """Seed the database with sample data."""
    from app.models import User, Job
    from app import bcrypt

    with app.app_context():
        db.create_all()

        # Sample employer
        if not User.query.filter_by(email="techcorp@example.com").first():
            employer = User(
                email="techcorp@example.com",
                password=bcrypt.generate_password_hash("password123").decode(),
                full_name="TechCorp HR",
                role="employer",
                location="Austin, TX",
            )
            db.session.add(employer)
            db.session.flush()

            # Sample jobs
            jobs_data = [
                {
                    "title": "Senior Python Developer",
                    "description": "Build scalable backend services using Python and Django.",
                    "location": "Austin, TX",
                    "job_type": "Full-time",
                    "salary_min": 110000,
                    "salary_max": 140000,
                    "experience_min": 4,
                    "required_skills": ["Python", "Django", "SQL"],
                    "preferred_skills": ["AWS", "Docker"],
                },
                {
                    "title": "ML Engineer",
                    "description": "Train and deploy machine learning models at scale.",
                    "location": "Remote",
                    "job_type": "Full-time",
                    "salary_min": 130000,
                    "salary_max": 170000,
                    "experience_min": 5,
                    "required_skills": ["Python", "TensorFlow", "SQL"],
                    "preferred_skills": ["AWS", "Spark"],
                },
                {
                    "title": "Frontend React Developer",
                    "description": "Build beautiful, accessible UIs in React.",
                    "location": "Remote",
                    "job_type": "Full-time",
                    "salary_min": 90000,
                    "salary_max": 120000,
                    "experience_min": 2,
                    "required_skills": ["React", "JavaScript", "CSS"],
                    "preferred_skills": ["TypeScript", "Next.js"],
                },
            ]
            for jd in jobs_data:
                db.session.add(Job(employer_id=employer.id, company_name="TechCorp", **jd))

        # Sample candidate
        if not User.query.filter_by(email="sarah@example.com").first():
            from app.models import Resume
            from datetime import datetime, timezone
            candidate = User(
                email="sarah@example.com",
                password=bcrypt.generate_password_hash("password123").decode(),
                full_name="Sarah Chen",
                role="candidate",
                location="Austin, TX",
            )
            db.session.add(candidate)
            db.session.flush()
            resume = Resume(
                user_id=candidate.id,
                skills=["Python", "SQL", "Excel", "pandas", "Git", "Communication"],
                experience_years=3,
                job_titles=["Data Analyst", "Junior Python Developer"],
                summary="Python developer with 3 years in data analysis.",
                parsed_at=datetime.now(timezone.utc),
            )
            db.session.add(resume)

        db.session.commit()
        print("✅ Sample data seeded.")
        print("   Employer: techcorp@example.com / password123")
        print("   Candidate: sarah@example.com / password123")


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)

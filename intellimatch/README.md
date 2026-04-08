# IntelliMatch — Backend API

> AI-Powered Job Portal · Python Flask · PostgreSQL · spaCy NLP

---

## Stack

| Layer         | Technology                        |
|---------------|-----------------------------------|
| Framework     | Python Flask 3.0                  |
| Database      | PostgreSQL + SQLAlchemy ORM       |
| Auth          | JWT (Flask-JWT-Extended)          |
| NLP / Parsing | spaCy `en_core_web_sm`            |
| File Parsing  | PyPDF2 · python-docx              |
| Migrations    | Flask-Migrate (Alembic)           |
| Password Hash | Flask-Bcrypt (bcrypt)             |
| CORS          | Flask-CORS                        |
| Testing       | pytest                            |
| Production    | Gunicorn + Docker                 |

---

## Project Structure

```
intellimatch/
├── app/
│   ├── __init__.py          # App factory, extension setup
│   ├── models/
│   │   └── __init__.py      # User, Resume, Job, Application models
│   ├── routes/
│   │   ├── auth.py          # /api/auth/*
│   │   ├── jobs.py          # /api/jobs/*
│   │   ├── resume.py        # /api/resume/*
│   │   ├── matching.py      # /api/matching/*
│   │   ├── applications.py  # /api/applications/*
│   │   └── analytics.py     # /api/analytics/*
│   └── utils/
│       ├── parser.py        # NLP resume parser
│       └── matcher.py       # AI matching algorithm
├── migrations/
│   └── schema.sql           # PostgreSQL schema reference
├── tests/
│   └── test_api.py          # Full pytest suite
├── run.py                   # Flask entry point + CLI commands
├── requirements.txt
├── .env.example
└── Dockerfile
```

---

## Quick Start

### 1. Clone & Set Up Python Environment

```bash
git clone https://github.com/yourorg/intellimatch-backend
cd intellimatch
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Download spaCy Language Model

```bash
python -m spacy download en_core_web_sm
```

### 3. Configure Environment

```bash
cp .env.example .env
# Edit .env with your actual database credentials and secret keys
```

### 4. Set Up PostgreSQL

```bash
# Connect to postgres as superuser
psql -U postgres

# Run the setup SQL
\i migrations/schema.sql
\q
``` 

### 5. Initialize Database & Seed Data

```bash
export FLASK_APP=run.py
flask init-db      # creates all tables
flask seed-db      # adds sample employer, jobs, and candidate
```

### 6. Run the Development Server

```bash
flask run
# → http://localhost:5000
```

---

## API Reference

### Authentication

| Method | Endpoint              | Body / Notes                          |
|--------|-----------------------|---------------------------------------|
| POST   | `/api/auth/register`  | `email, password, full_name, role`    |
| POST   | `/api/auth/login`     | `email, password`                     |
| GET    | `/api/auth/me`        | Bearer token required                 |
| PATCH  | `/api/auth/me`        | Update `full_name`, `location`        |

**Register Request**
```json
{
  "email": "sarah@example.com",
  "password": "securepass123",
  "full_name": "Sarah Chen",
  "role": "candidate",
  "location": "Austin, TX"
}
```

**Login Response**
```json
{
  "access_token": "eyJ...",
  "user": {
    "id": 1,
    "email": "sarah@example.com",
    "full_name": "Sarah Chen",
    "role": "candidate"
  }
}
```

---

### Resume

| Method | Endpoint                  | Notes                                |
|--------|---------------------------|--------------------------------------|
| POST   | `/api/resume/upload`      | Multipart: `file` field (PDF/DOCX)   |
| GET    | `/api/resume/`            | Get parsed resume                    |
| PATCH  | `/api/resume/skills`      | Body: `{"skills": ["Python", ...]}`  |
| DELETE | `/api/resume/`            | Delete resume and file               |

**Upload Response**
```json
{
  "message": "Resume uploaded and parsed successfully",
  "skills_extracted": 8,
  "resume": {
    "skills": ["Python", "SQL", "pandas", "Git"],
    "experience_years": 3.0,
    "job_titles": ["Data Analyst"],
    "education": ["BSc Computer Science, UT Austin"],
    "certifications": []
  }
}
```

---

### Jobs

| Method | Endpoint                  | Notes                          |
|--------|---------------------------|--------------------------------|
| GET    | `/api/jobs/`              | `?q=python&location=austin`    |
| POST   | `/api/jobs/`              | Employer only                  |
| GET    | `/api/jobs/<id>`          | Public                         |
| PATCH  | `/api/jobs/<id>`          | Employer only                  |
| DELETE | `/api/jobs/<id>`          | Employer only                  |
| GET    | `/api/jobs/my-postings`   | Employer: own jobs             |

**Create Job Request**
```json
{
  "title": "Senior Python Developer",
  "description": "Build scalable backend services.",
  "location": "Austin, TX",
  "job_type": "Full-time",
  "salary_min": 110000,
  "salary_max": 140000,
  "experience_min": 4,
  "required_skills": ["Python", "Django", "SQL"],
  "preferred_skills": ["AWS", "Docker"]
}
```

---

### AI Matching

| Method | Endpoint                             | Notes                           |
|--------|--------------------------------------|---------------------------------|
| GET    | `/api/matching/jobs`                 | Candidate: ranked job list      |
| GET    | `/api/matching/candidates/<job_id>`  | Employer: ranked applicants     |
| POST   | `/api/matching/score`                | Ad-hoc score calculation        |

**Matched Jobs Response**
```json
{
  "total": 15,
  "matches": [
    {
      "id": 1,
      "title": "Senior Python Developer",
      "match_score": 97.0,
      "grade": "Excellent",
      "breakdown": {
        "skills_score": 52.0,
        "experience_score": 25.0,
        "title_score": 10.8,
        "location_score": 10.0
      },
      "details": {
        "required_matched": ["Python", "SQL"],
        "preferred_matched": ["Django"],
        "missing_skills": []
      },
      "already_applied": false
    }
  ]
}
```

---

### Applications

| Method | Endpoint                           | Notes                    |
|--------|------------------------------------|--------------------------|
| POST   | `/api/applications/`               | Candidate: apply         |
| GET    | `/api/applications/mine`           | Candidate: my apps       |
| GET    | `/api/applications/job/<id>`       | Employer: job applicants |
| PATCH  | `/api/applications/<id>/status`    | Employer: update status  |
| DELETE | `/api/applications/<id>`           | Candidate: withdraw      |

**Status values**: `applied` → `reviewing` → `interview` → `offered` / `rejected`

---

### Analytics

| Method | Endpoint                   | Notes                    |
|--------|----------------------------|--------------------------|
| GET    | `/api/analytics/employer`  | Employer dashboard data  |
| GET    | `/api/analytics/candidate` | Candidate dashboard data |
| GET    | `/api/analytics/platform`  | Public platform stats    |

---

## Matching Algorithm

```
Score = (Skills Match × 0.50)
      + (Experience Match × 0.25)
      + (Title Relevance × 0.15)
      + (Location Match × 0.10)
      + Preferred Skills Bonus (up to +5 pts)

Grades:
  90–100 → Excellent
  75–89  → Good
  60–74  → Fair
  0–59   → Poor
```

---

## Running Tests

```bash
pytest tests/ -v
# or with coverage:
pip install pytest-cov
pytest tests/ -v --cov=app --cov-report=term-missing
```

---

## Docker

```bash
# Build image
docker build -t intellimatch-api .

# Run with env vars
docker run -p 5000:5000 \
  -e DATABASE_URL="postgresql://user:pass@host:5432/intellimatch_db" \
  -e SECRET_KEY="your-secret" \
  -e JWT_SECRET_KEY="your-jwt-secret" \
  intellimatch-api
```

---

## Production Deployment

```bash
# Use gunicorn with multiple workers
gunicorn run:app --workers 4 --bind 0.0.0.0:5000 --timeout 120

# With SSL (recommended via nginx reverse proxy)
gunicorn run:app --workers 4 --bind 127.0.0.1:5000
```

---

## Seeded Test Accounts

After running `flask seed-db`:

| Role      | Email                       | Password      |
|-----------|-----------------------------|---------------|
| Employer  | techcorp@example.com        | password123   |
| Candidate | sarah@example.com           | password123   |

---

## Roadmap

- ✅ Phase 1: Core API, Resume Parsing, Matching Algorithm
- 🟡 Phase 2: BERT/GPT skill embeddings, Skill ontology, Feedback learning
- 🔲 Phase 3: Salary prediction, Interview scheduling, Mobile push notifications

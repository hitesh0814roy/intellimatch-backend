-- ─────────────────────────────────────────────────────────────────────────────
--  IntelliMatch – PostgreSQL Database Setup Script
--  Run this ONCE to create the database and user before starting Flask.
-- ─────────────────────────────────────────────────────────────────────────────

-- Create the database user
CREATE USER intellimatch_user WITH PASSWORD 'intellimatch_pass';

-- Create the database
CREATE DATABASE intellimatch_db OWNER intellimatch_user;

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE intellimatch_db TO intellimatch_user;

-- Connect to the new database and set search path
\c intellimatch_db;
GRANT ALL ON SCHEMA public TO intellimatch_user;

-- ─────────────────────────────────────────────────────────────────────────────
--  Tables are created automatically by Flask-SQLAlchemy (db.create_all())
--  or via Flask-Migrate (flask db upgrade).
--  The schema below is for reference only.
-- ─────────────────────────────────────────────────────────────────────────────

-- USERS
CREATE TYPE user_role AS ENUM ('candidate', 'employer');

CREATE TABLE IF NOT EXISTS users (
    id          SERIAL PRIMARY KEY,
    email       VARCHAR(255) UNIQUE NOT NULL,
    password    VARCHAR(255) NOT NULL,
    full_name   VARCHAR(150) NOT NULL,
    role        user_role    NOT NULL,
    location    VARCHAR(150),
    created_at  TIMESTAMPTZ  DEFAULT NOW(),
    updated_at  TIMESTAMPTZ  DEFAULT NOW()
);
CREATE INDEX idx_users_email ON users(email);

-- RESUMES
CREATE TABLE IF NOT EXISTS resumes (
    id               SERIAL PRIMARY KEY,
    user_id          INT UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    filename         VARCHAR(255),
    file_path        VARCHAR(500),
    raw_text         TEXT,
    skills           JSONB DEFAULT '[]',
    experience_years NUMERIC(4,1) DEFAULT 0,
    job_titles       JSONB DEFAULT '[]',
    education        JSONB DEFAULT '[]',
    certifications   JSONB DEFAULT '[]',
    summary          TEXT,
    parsed_at        TIMESTAMPTZ,
    created_at       TIMESTAMPTZ DEFAULT NOW(),
    updated_at       TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_resumes_user ON resumes(user_id);
CREATE INDEX idx_resumes_skills ON resumes USING GIN (skills);

-- JOBS
CREATE TABLE IF NOT EXISTS jobs (
    id               SERIAL PRIMARY KEY,
    employer_id      INT REFERENCES users(id) ON DELETE CASCADE,
    title            VARCHAR(200) NOT NULL,
    company_name     VARCHAR(200),
    description      TEXT,
    location         VARCHAR(150),
    job_type         VARCHAR(50),
    salary_min       INT,
    salary_max       INT,
    experience_min   NUMERIC(4,1) DEFAULT 0,
    required_skills  JSONB DEFAULT '[]',
    preferred_skills JSONB DEFAULT '[]',
    is_active        BOOLEAN DEFAULT TRUE,
    created_at       TIMESTAMPTZ DEFAULT NOW(),
    updated_at       TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_jobs_employer   ON jobs(employer_id);
CREATE INDEX idx_jobs_active     ON jobs(is_active);
CREATE INDEX idx_jobs_req_skills ON jobs USING GIN (required_skills);
CREATE INDEX idx_jobs_title      ON jobs USING GIN (to_tsvector('english', title));

-- APPLICATIONS
CREATE TYPE app_status AS ENUM ('applied', 'reviewing', 'interview', 'offered', 'rejected');

CREATE TABLE IF NOT EXISTS applications (
    id               SERIAL PRIMARY KEY,
    candidate_id     INT REFERENCES users(id) ON DELETE CASCADE,
    job_id           INT REFERENCES jobs(id)  ON DELETE CASCADE,
    match_score      NUMERIC(5,2) DEFAULT 0,
    score_breakdown  JSONB DEFAULT '{}',
    status           app_status DEFAULT 'applied',
    cover_letter     TEXT,
    notes            TEXT,
    applied_at       TIMESTAMPTZ DEFAULT NOW(),
    updated_at       TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT uq_candidate_job UNIQUE (candidate_id, job_id)
);
CREATE INDEX idx_apps_candidate ON applications(candidate_id);
CREATE INDEX idx_apps_job       ON applications(job_id);
CREATE INDEX idx_apps_score     ON applications(match_score DESC);
CREATE INDEX idx_apps_status    ON applications(status);

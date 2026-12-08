"""SQLite 3FN database schema, connection helpers, and analytical views."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_DB_PATH = DATA_DIR / "career_tracker.db"


def get_db_path() -> Path:
    """Return configured SQLite database path, ensuring parent folder exists."""
    env_path = os.environ.get("CAREER_TRACKER_DB")
    db_path = Path(env_path) if env_path else DEFAULT_DB_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return db_path


@contextmanager
def get_connection(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with foreign keys enabled and Row factory."""
    path = db_path or get_db_path()
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS candidate_profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    full_name TEXT NOT NULL DEFAULT 'Mi Perfil Profesional',
    headline TEXT NOT NULL,
    summary TEXT NOT NULL,
    location TEXT NOT NULL,
    modality_preference TEXT NOT NULL,
    english_level TEXT NOT NULL,
    linkedin_url TEXT DEFAULT '',
    github_url TEXT DEFAULT '',
    portfolio_url TEXT DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS target_roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    priority_rank INTEGER NOT NULL,
    title TEXT NOT NULL UNIQUE,
    alt_titles TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL,
    why_fit TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS skills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL,
    proficiency_level TEXT NOT NULL DEFAULT 'Intermedio-Avanzado',
    weight INTEGER NOT NULL DEFAULT 2,
    keywords_csv TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS anchor_projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    organization TEXT NOT NULL DEFAULT '',
    role_focus TEXT NOT NULL,
    stack_tags TEXT NOT NULL,
    summary TEXT NOT NULL,
    impact_highlights TEXT NOT NULL DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS cv_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    target_role_id INTEGER REFERENCES target_roles(id) ON DELETE SET NULL,
    file_path TEXT DEFAULT '',
    summary_notes TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS job_offers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    source_portal TEXT NOT NULL DEFAULT 'LinkedIn',
    url TEXT DEFAULT '',
    location TEXT DEFAULT '',
    modality TEXT NOT NULL DEFAULT 'Remoto',
    salary_text TEXT DEFAULT '',
    english_required TEXT DEFAULT 'No especificado',
    raw_description TEXT NOT NULL,
    detected_role_id INTEGER REFERENCES target_roles(id) ON DELETE SET NULL,
    match_score REAL NOT NULL DEFAULT 0.0,
    matched_skills_json TEXT NOT NULL DEFAULT '[]',
    missing_skills_json TEXT NOT NULL DEFAULT '[]',
    recommended_project_id INTEGER REFERENCES anchor_projects(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    offer_id INTEGER NOT NULL UNIQUE REFERENCES job_offers(id) ON DELETE CASCADE,
    cv_version_id INTEGER REFERENCES cv_versions(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'Guardada' CHECK (
        status IN (
            'Guardada',
            'Aplicada',
            'En revisión',
            'Entrevista RRHH',
            'Prueba técnica',
            'Entrevista técnica',
            'Oferta',
            'Rechazada',
            'Descartada'
        )
    ),
    applied_date TEXT DEFAULT '',
    last_update_date TEXT NOT NULL DEFAULT (date('now', 'localtime')),
    screening_passed INTEGER CHECK (screening_passed IN (0, 1) OR screening_passed IS NULL),
    rejection_stage TEXT DEFAULT '',
    rejection_reason TEXT DEFAULT '',
    follow_up_date TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    ai_prep_notes TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS application_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    event_date TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    status_from TEXT DEFAULT '',
    status_to TEXT NOT NULL,
    notes TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS interviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    interview_date TEXT NOT NULL DEFAULT (date('now', 'localtime')),
    round_type TEXT NOT NULL DEFAULT 'RRHH / Screening',
    interviewer TEXT DEFAULT '',
    platform TEXT DEFAULT 'Google Meet',
    language TEXT NOT NULL DEFAULT 'Español',
    raw_transcript TEXT NOT NULL DEFAULT '',
    notes TEXT DEFAULT '',
    ai_summary TEXT DEFAULT '',
    overall_score REAL,
    strengths_json TEXT NOT NULL DEFAULT '[]',
    weaknesses_json TEXT NOT NULL DEFAULT '[]',
    star_feedback TEXT DEFAULT '',
    improvement_plan TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS weakness_tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    interview_id INTEGER NOT NULL REFERENCES interviews(id) ON DELETE CASCADE,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'Media' CHECK (severity IN ('Baja', 'Media', 'Alta')),
    resolved INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS radar_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_portal TEXT NOT NULL,
    external_id TEXT NOT NULL,
    url TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL,
    company TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL DEFAULT '',
    modality TEXT NOT NULL DEFAULT 'Remoto',
    salary_text TEXT NOT NULL DEFAULT '',
    english_required TEXT NOT NULL DEFAULT 'No especificado',
    seniority_label TEXT NOT NULL DEFAULT 'No especificado',
    published_at TEXT NOT NULL DEFAULT '',
    raw_description TEXT NOT NULL DEFAULT '',
    detected_role_id INTEGER REFERENCES target_roles(id) ON DELETE SET NULL,
    match_score REAL NOT NULL DEFAULT 0.0,
    matched_skills_json TEXT NOT NULL DEFAULT '[]',
    missing_skills_json TEXT NOT NULL DEFAULT '[]',
    recommended_project_id INTEGER REFERENCES anchor_projects(id) ON DELETE SET NULL,
    radar_status TEXT NOT NULL DEFAULT 'Nueva' CHECK (radar_status IN ('Nueva', 'Importada', 'Descartada')),
    imported_application_id INTEGER REFERENCES applications(id) ON DELETE SET NULL,
    fetched_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE(source_portal, external_id)
);

CREATE INDEX IF NOT EXISTS idx_job_offers_portal ON job_offers(source_portal);
CREATE INDEX IF NOT EXISTS idx_applications_status ON applications(status);
CREATE INDEX IF NOT EXISTS idx_interviews_app ON interviews(application_id);
CREATE INDEX IF NOT EXISTS idx_weakness_category ON weakness_tags(category);
CREATE INDEX IF NOT EXISTS idx_radar_status_score ON radar_jobs(radar_status, match_score DESC);

DROP VIEW IF EXISTS v_applications_summary;
CREATE VIEW v_applications_summary AS
SELECT
    a.id AS application_id,
    o.id AS offer_id,
    o.title AS offer_title,
    o.company,
    o.source_portal,
    o.modality,
    o.location,
    o.salary_text,
    o.english_required,
    o.match_score,
    o.url,
    tr.title AS target_role,
    tr.priority_rank,
    ap.name AS recommended_project,
    cv.name AS cv_version,
    a.status,
    a.applied_date,
    a.last_update_date,
    a.screening_passed,
    a.rejection_stage,
    a.rejection_reason,
    a.follow_up_date,
    a.notes
FROM applications a
JOIN job_offers o ON o.id = a.offer_id
LEFT JOIN target_roles tr ON tr.id = o.detected_role_id
LEFT JOIN anchor_projects ap ON ap.id = o.recommended_project_id
LEFT JOIN cv_versions cv ON cv.id = a.cv_version_id;

DROP VIEW IF EXISTS v_portal_metrics;
CREATE VIEW v_portal_metrics AS
SELECT
    o.source_portal,
    COUNT(a.id) AS total_applications,
    SUM(CASE WHEN a.status != 'Guardada' THEN 1 ELSE 0 END) AS submitted_count,
    SUM(CASE WHEN a.screening_passed = 1 THEN 1 ELSE 0 END) AS passed_screening_count,
    SUM(CASE WHEN a.status IN ('Entrevista RRHH', 'Prueba técnica', 'Entrevista técnica', 'Oferta') THEN 1 ELSE 0 END) AS interview_stage_count,
    ROUND(AVG(o.match_score), 1) AS avg_match_score
FROM applications a
JOIN job_offers o ON o.id = a.offer_id
GROUP BY o.source_portal;

DROP VIEW IF EXISTS v_recurring_weaknesses;
CREATE VIEW v_recurring_weaknesses AS
SELECT
    category,
    COUNT(*) AS occurrences,
    SUM(CASE WHEN severity = 'Alta' THEN 1 ELSE 0 END) AS high_severity_count,
    SUM(CASE WHEN resolved = 1 THEN 1 ELSE 0 END) AS resolved_count
FROM weakness_tags
GROUP BY category
ORDER BY occurrences DESC, high_severity_count DESC;
"""


def init_db(db_path: Path | None = None) -> None:
    """Create tables, indexes, and SQL views if they do not exist."""
    with get_connection(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(radar_jobs)").fetchall()}
        if "seniority_label" not in cols:
            conn.execute(
                "ALTER TABLE radar_jobs ADD COLUMN seniority_label TEXT NOT NULL DEFAULT 'No especificado'"
            )

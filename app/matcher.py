"""Local zero-token offer analyzer, keyword matcher, and best-effort URL extractor."""

from __future__ import annotations

import re
import sqlite3
import unicodedata
from dataclasses import dataclass
from typing import Any

import httpx
from bs4 import BeautifulSoup

COMMON_GAP_KEYWORDS = [
    ("Tableau", ["tableau"]),
    ("Looker / Looker Studio", ["looker", "looker studio", "data studio"]),
    ("dbt", ["dbt"]),
    ("Apache Airflow", ["airflow"]),
    ("Apache Spark / PySpark", ["spark", "pyspark"]),
    ("Snowflake", ["snowflake"]),
    ("BigQuery", ["bigquery"]),
    ("AWS / Azure / GCP", ["aws", "azure", "gcp", "google cloud"]),
    ("Docker", ["docker", "kubernetes"]),
    ("FastAPI / Django / Flask", ["fastapi", "django", "flask"]),
    ("R", ["r studio", "rstudio", "lenguaje r"]),
]


def normalize_text(text: str) -> str:
    """Lowercase and strip accents for resilient keyword matching."""
    nfkd = unicodedata.normalize("NFKD", text or "")
    no_accents = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", no_accents.lower()).strip()


def _contains_keyword(norm_text: str, keyword: str) -> bool:
    kw = normalize_text(keyword)
    if not kw:
        return False
    if len(kw) <= 3 or kw.isalpha():
        pattern = r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])"
        return bool(re.search(pattern, norm_text))
    return kw in norm_text


def detect_english_requirement(text: str) -> str:
    """Infer English level requested in the job offer."""
    norm = normalize_text(text)
    if any(k in norm for k in ["c1", "c2", "fluent english", "ingles avanzado", "native english", "bilingual", "bilingue"]):
        return "Avanzado / B2-C1+"
    if any(k in norm for k in ["b2", "upper intermediate", "ingles intermedio-avanzado", "conversational english"]):
        return "Intermedio-Alto (B2)"
    if any(k in norm for k in ["b1", "ingles intermedio", "intermediate english", "english"]):
        return "Intermedio / Técnico (B1)"
    if "ingles" in norm:
        return "Mencionado (revisar nivel)"
    return "No especificado"


def detect_modality(text: str) -> str:
    """Infer work modality from offer title or description."""
    norm = normalize_text(text)
    if any(k in norm for k in ["remoto", "remote", "teletrabajo", "work from home", "wfh"]):
        return "Remoto"
    if any(k in norm for k in ["hibrido", "hybrid"]):
        return "Híbrido"
    if any(k in norm for k in ["presencial", "on-site", "onsite"]):
        return "Presencial"
    return "No especificado"


@dataclass
class AnalysisResult:
    match_score: float
    matched_skills: list[str]
    missing_skills: list[str]
    detected_role_id: int | None
    detected_role_title: str | None
    recommended_project_id: int | None
    recommended_project_name: str | None
    english_required: str
    suggested_modality: str


def analyze_offer(
    conn: sqlite3.Connection,
    title: str,
    raw_description: str,
) -> AnalysisResult:
    """Match an offer locally against candidate skills, roles, and anchor projects."""
    combined = f"{title}\n{raw_description}"
    norm = normalize_text(combined)

    skills = conn.execute("SELECT id, name, category, weight, keywords_csv FROM skills").fetchall()
    matched_skills: list[str] = []
    matched_weight = 0

    for sk in skills:
        kws = [k.strip() for k in sk["keywords_csv"].split(",") if k.strip()]
        kws.append(sk["name"])
        if any(_contains_keyword(norm, kw) for kw in kws):
            matched_skills.append(sk["name"])
            matched_weight += int(sk["weight"])

    missing_skills: list[str] = []
    for label, kws in COMMON_GAP_KEYWORDS:
        if any(_contains_keyword(norm, kw) for kw in kws):
            missing_skills.append(label)

    # Detect best target role based on title + description keyword affinity
    roles = conn.execute("SELECT id, priority_rank, title, alt_titles, category FROM target_roles ORDER BY priority_rank").fetchall()
    role_keywords = {
        "Data / BI": ["data analyst", "analista de datos", "bi ", "business intelligence", "power bi", "dax", "reporting", "dashboard", "excel", "sql"],
        "Data Engineering": ["data engineer", "analytics engineer", "etl", "pipeline", "data warehouse", "3fn", "modelado", "sql", "pandas"],
        "Automatización": ["automatiz", "automation", "rpa", "python", "scripting", "ocr", "vba", "macros", "operations analyst"],
        "Desarrollo / TI": ["laravel", "php", "backend", "full stack", "fullstack", "soporte", "infraestructura", "redes", "analista de sistemas"],
    }

    best_role = roles[0] if roles else None
    best_role_score = -1
    norm_title = normalize_text(title)
    for role in roles:
        score = 0
        for kw in role_keywords.get(role["category"], []):
            if kw in norm_title:
                score += 4
            elif kw in norm:
                score += 1
        # Break ties using priority rank (lower rank = higher priority)
        effective = score * 10 - int(role["priority_rank"])
        if score > 0 and effective > best_role_score:
            best_role_score = effective
            best_role = role

    # Pick most relevant anchor project
    projects = conn.execute("SELECT id, name, role_focus, stack_tags FROM anchor_projects WHERE active = 1").fetchall()
    best_project = projects[0] if projects else None
    best_proj_score = -1
    for proj in projects:
        pscore = 0
        if best_role and proj["role_focus"] == best_role["title"]:
            pscore += 5
        for tag in [t.strip() for t in proj["stack_tags"].split(",") if t.strip()]:
            if _contains_keyword(norm, tag):
                pscore += 2
        if pscore > best_proj_score:
            best_proj_score = pscore
            best_project = proj

    # Compute normalized match score (0 - 100)
    # Reward matched skills weight, penalize missing specialized stack slightly
    raw_score = 22.0 + min(matched_weight * 5.8, 72.0) - min(len(missing_skills) * 4.5, 22.0)
    if best_role_score > 0:
        raw_score += 6.0
    match_score = round(max(10.0, min(98.0, raw_score)), 1)

    return AnalysisResult(
        match_score=match_score,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        detected_role_id=best_role["id"] if best_role else None,
        detected_role_title=best_role["title"] if best_role else None,
        recommended_project_id=best_project["id"] if best_project else None,
        recommended_project_name=best_project["name"] if best_project else None,
        english_required=detect_english_requirement(combined),
        suggested_modality=detect_modality(combined),
    )


def fetch_offer_from_url(url: str) -> dict[str, Any]:
    """Best-effort fetch of job offer page title and text without bypassing anti-bot walls."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
    }
    try:
        with httpx.Client(timeout=10.0, follow_redirects=True, headers=headers) as client:
            resp = client.get(url)
        if resp.status_code >= 400:
            return {
                "ok": False,
                "error": f"El portal devolvió HTTP {resp.status_code}. Pega la descripción manualmente.",
            }
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "noscript", "svg", "nav", "footer"]):
            tag.decompose()
        page_title = soup.title.get_text(strip=True) if soup.title else ""
        lines = [line.strip() for line in soup.get_text("\n").splitlines() if line.strip()]
        text = "\n".join(lines)
        if len(text) < 120:
            return {
                "ok": False,
                "error": "La página requiere JavaScript o bloqueo de sesión. Copia y pega el texto de la oferta.",
            }
        return {
            "ok": True,
            "page_title": page_title[:160],
            "text": text[:12000],
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": f"No se pudo leer la URL ({type(exc).__name__}). Pega la descripción manualmente.",
        }

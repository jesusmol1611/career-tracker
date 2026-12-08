"""FastAPI application for Career Tracker & Interview Evaluator."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.database import get_connection, init_db
from app.excel_export import build_excel_workbook
from app.matcher import analyze_offer, fetch_offer_from_url
from app.prompts import (
    build_interview_eval_prompt,
    build_offer_prep_prompt,
    parse_interview_feedback_payload,
)
from app.radar import list_radar_jobs, scan_radar_sources
from app.seed import seed_initial_data

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    with get_connection() as conn:
        seed_initial_data(conn)
    yield


app = FastAPI(
    title="Career Tracker & Interview Evaluator",
    version="1.0.0",
    lifespan=lifespan,
)
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# ---------- Pydantic Schemas ----------


class FetchUrlRequest(BaseModel):
    url: str = Field(min_length=5)


class OfferCreateRequest(BaseModel):
    title: str = Field(min_length=2)
    company: str = Field(min_length=1)
    source_portal: str = "LinkedIn"
    url: str = ""
    location: str = ""
    modality: str = ""
    salary_text: str = ""
    raw_description: str = Field(min_length=10)
    initial_status: str = "Guardada"
    cv_version_id: int | None = None
    notes: str = ""


class ApplicationUpdateRequest(BaseModel):
    status: str | None = None
    cv_version_id: int | None = None
    applied_date: str | None = None
    screening_passed: int | None = None
    rejection_stage: str | None = None
    rejection_reason: str | None = None
    follow_up_date: str | None = None
    notes: str | None = None
    ai_prep_notes: str | None = None


class InterviewCreateRequest(BaseModel):
    application_id: int
    interview_date: str = ""
    round_type: str = "RRHH / Screening"
    interviewer: str = ""
    platform: str = "Google Meet"
    language: str = "Español"
    raw_transcript: str = ""
    notes: str = ""


class ImportFeedbackRequest(BaseModel):
    raw_feedback: str = Field(min_length=5)


class WeaknessToggleRequest(BaseModel):
    resolved: int = Field(ge=0, le=1)


class ProfileUpdateRequest(BaseModel):
    full_name: str
    headline: str
    summary: str
    location: str
    modality_preference: str
    english_level: str
    linkedin_url: str = ""
    github_url: str = ""
    portfolio_url: str = ""


class ProjectUpsertRequest(BaseModel):
    name: str = Field(min_length=2)
    organization: str = ""
    role_focus: str
    stack_tags: str
    summary: str
    impact_highlights: str = ""


class RadarScanRequest(BaseModel):
    sources: list[str] | None = None
    exclude_senior: bool = True
    latam_or_worldwide_only: bool = True
    min_score: float = 0.0


class RadarPromoteRequest(BaseModel):
    initial_status: str = "Guardada"
    cv_version_id: int | None = None
    notes: str = ""


class RadarStatusRequest(BaseModel):
    radar_status: str = Field(pattern="^(Nueva|Importada|Descartada)$")


# ---------- Helpers ----------


def _row_to_dict(row: Any) -> dict[str, Any]:
    return dict(row) if row is not None else {}


VALID_APPLICATION_STATUSES = {
    "Guardada",
    "Aplicada",
    "En revisión",
    "Entrevista RRHH",
    "Prueba técnica",
    "Entrevista técnica",
    "Oferta",
    "Rechazada",
    "Descartada",
}


def _insert_offer_and_application(
    conn: Any,
    *,
    title: str,
    company: str,
    source_portal: str,
    url: str,
    location: str,
    modality: str,
    salary_text: str,
    raw_description: str,
    initial_status: str,
    cv_version_id: int | None,
    notes: str,
) -> dict[str, Any]:
    """Analyze offer text locally and insert job_offer, application, and initial event."""
    status = initial_status if initial_status in VALID_APPLICATION_STATUSES else "Guardada"
    analysis = analyze_offer(conn, title, raw_description)
    resolved_modality = modality.strip() or (
        analysis.suggested_modality if analysis.suggested_modality != "No especificado" else "Remoto"
    )

    cur_offer = conn.execute(
        """
        INSERT INTO job_offers (
            title, company, source_portal, url, location, modality, salary_text,
            english_required, raw_description, detected_role_id, match_score,
            matched_skills_json, missing_skills_json, recommended_project_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            title.strip(),
            company.strip() or "No especificada",
            source_portal.strip() or "Otro",
            url.strip(),
            location.strip(),
            resolved_modality,
            salary_text.strip(),
            analysis.english_required,
            raw_description.strip(),
            analysis.detected_role_id,
            analysis.match_score,
            json.dumps(analysis.matched_skills, ensure_ascii=False),
            json.dumps(analysis.missing_skills, ensure_ascii=False),
            analysis.recommended_project_id,
        ),
    )
    offer_id = cur_offer.lastrowid

    cv_id = cv_version_id
    if cv_id is None and analysis.detected_role_id is not None:
        cv_row = conn.execute(
            "SELECT id FROM cv_versions WHERE target_role_id = ? LIMIT 1",
            (analysis.detected_role_id,),
        ).fetchone()
        if cv_row:
            cv_id = cv_row["id"]

    today_iso = date.today().isoformat()
    applied_date = today_iso if status != "Guardada" else ""

    cur_app = conn.execute(
        """
        INSERT INTO applications (
            offer_id, cv_version_id, status, applied_date, last_update_date, notes
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        (offer_id, cv_id, status, applied_date, today_iso, notes.strip()),
    )
    app_id = cur_app.lastrowid

    conn.execute(
        """
        INSERT INTO application_events (application_id, status_from, status_to, notes)
        VALUES (?, '', ?, 'Oferta registrada y analizada')
        """,
        (app_id, status),
    )

    return {
        "application_id": app_id,
        "offer_id": offer_id,
        "match_score": analysis.match_score,
        "matched_skills": analysis.matched_skills,
        "missing_skills": analysis.missing_skills,
        "detected_role": analysis.detected_role_title,
        "recommended_project": analysis.recommended_project_name,
        "english_required": analysis.english_required,
    }


# ---------- Routes ----------


@app.get("/")
def serve_home() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/dashboard")
def get_dashboard() -> dict[str, Any]:
    with get_connection() as conn:
        profile = _row_to_dict(conn.execute("SELECT * FROM candidate_profile WHERE id = 1").fetchone())
        roles = [dict(r) for r in conn.execute("SELECT * FROM target_roles ORDER BY priority_rank").fetchall()]
        skills = [dict(r) for r in conn.execute("SELECT * FROM skills ORDER BY weight DESC, name").fetchall()]
        projects = [dict(r) for r in conn.execute("SELECT * FROM anchor_projects ORDER BY id").fetchall()]
        cv_versions = [dict(r) for r in conn.execute("SELECT * FROM cv_versions ORDER BY id").fetchall()]

        apps_rows = conn.execute(
            """
            SELECT
                v.*,
                o.raw_description,
                o.matched_skills_json,
                o.missing_skills_json,
                o.detected_role_id,
                o.recommended_project_id,
                a.cv_version_id,
                a.ai_prep_notes
            FROM v_applications_summary v
            JOIN job_offers o ON o.id = v.offer_id
            JOIN applications a ON a.id = v.application_id
            ORDER BY v.last_update_date DESC, v.application_id DESC
            """
        ).fetchall()

        applications = []
        for r in apps_rows:
            d = dict(r)
            d["matched_skills"] = json.loads(d.pop("matched_skills_json", "[]") or "[]")
            d["missing_skills"] = json.loads(d.pop("missing_skills_json", "[]") or "[]")
            applications.append(d)

        kpis = _row_to_dict(
            conn.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN status != 'Guardada' THEN 1 ELSE 0 END) AS submitted,
                    SUM(CASE WHEN screening_passed = 1 THEN 1 ELSE 0 END) AS screening_passed,
                    SUM(CASE WHEN screening_passed = 0 THEN 1 ELSE 0 END) AS screening_failed,
                    SUM(CASE WHEN status IN ('Entrevista RRHH','Prueba técnica','Entrevista técnica','Oferta') THEN 1 ELSE 0 END) AS in_interviews,
                    SUM(CASE WHEN status = 'Oferta' THEN 1 ELSE 0 END) AS offers_won,
                    ROUND(AVG(match_score), 1) AS avg_match
                FROM v_applications_summary
                """
            ).fetchone()
        )

        portal_metrics = [dict(r) for r in conn.execute("SELECT * FROM v_portal_metrics").fetchall()]
        weakness_summary = [dict(r) for r in conn.execute("SELECT * FROM v_recurring_weaknesses").fetchall()]

        interviews_rows = conn.execute(
            """
            SELECT i.*, o.title AS offer_title, o.company
            FROM interviews i
            JOIN applications a ON a.id = i.application_id
            JOIN job_offers o ON o.id = a.offer_id
            ORDER BY i.interview_date DESC, i.id DESC
            """
        ).fetchall()
        interviews = []
        for it in interviews_rows:
            d = dict(it)
            d["strengths"] = json.loads(d.pop("strengths_json", "[]") or "[]")
            d["weaknesses"] = json.loads(d.pop("weaknesses_json", "[]") or "[]")
            d["weakness_tags"] = [
                dict(w)
                for w in conn.execute(
                    "SELECT * FROM weakness_tags WHERE interview_id = ? ORDER BY id", (d["id"],)
                ).fetchall()
            ]
            interviews.append(d)

        radar_new_count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM radar_jobs WHERE radar_status = 'Nueva'"
        ).fetchone()["cnt"]

    return {
        "profile": profile,
        "target_roles": roles,
        "skills": skills,
        "anchor_projects": projects,
        "cv_versions": cv_versions,
        "applications": applications,
        "kpis": kpis,
        "portal_metrics": portal_metrics,
        "weakness_summary": weakness_summary,
        "interviews": interviews,
        "radar_new_count": radar_new_count,
    }


@app.post("/api/offers/fetch-url")
def api_fetch_url(payload: FetchUrlRequest) -> dict[str, Any]:
    return fetch_offer_from_url(payload.url.strip())


@app.post("/api/offers")
def create_offer_and_application(payload: OfferCreateRequest) -> dict[str, Any]:
    with get_connection() as conn:
        return _insert_offer_and_application(
            conn,
            title=payload.title,
            company=payload.company,
            source_portal=payload.source_portal,
            url=payload.url,
            location=payload.location,
            modality=payload.modality,
            salary_text=payload.salary_text,
            raw_description=payload.raw_description,
            initial_status=payload.initial_status,
            cv_version_id=payload.cv_version_id,
            notes=payload.notes,
        )


@app.patch("/api/applications/{app_id}")
def update_application(app_id: int, payload: ApplicationUpdateRequest) -> dict[str, Any]:
    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Postulación no encontrada")

        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return {"ok": True}

        today_iso = date.today().isoformat()
        new_status = updates.get("status", existing["status"])

        if "status" in updates and updates["status"] != existing["status"]:
            conn.execute(
                """
                INSERT INTO application_events (application_id, status_from, status_to, notes)
                VALUES (?, ?, ?, ?)
                """,
                (app_id, existing["status"], new_status, updates.get("notes") or "Cambio de estado"),
            )
            if new_status != "Guardada" and not existing["applied_date"] and not updates.get("applied_date"):
                updates["applied_date"] = today_iso

        updates["last_update_date"] = today_iso

        columns = ", ".join(f"{col} = ?" for col in updates.keys())
        values = list(updates.values()) + [app_id]
        conn.execute(f"UPDATE applications SET {columns} WHERE id = ?", values)

    return {"ok": True}


@app.delete("/api/applications/{app_id}")
def delete_application(app_id: int) -> dict[str, Any]:
    with get_connection() as conn:
        row = conn.execute("SELECT offer_id FROM applications WHERE id = ?", (app_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Postulación no encontrada")
        conn.execute("DELETE FROM job_offers WHERE id = ?", (row["offer_id"],))
    return {"ok": True}


@app.get("/api/applications/{app_id}/prep-prompt")
def get_offer_prep_prompt(app_id: int) -> dict[str, str]:
    with get_connection() as conn:
        profile = _row_to_dict(conn.execute("SELECT * FROM candidate_profile WHERE id = 1").fetchone())
        row = conn.execute(
            """
            SELECT o.*
            FROM applications a
            JOIN job_offers o ON o.id = a.offer_id
            WHERE a.id = ?
            """,
            (app_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Postulación no encontrada")
        offer = dict(row)
        project = None
        if offer.get("recommended_project_id"):
            proj_row = conn.execute(
                "SELECT * FROM anchor_projects WHERE id = ?", (offer["recommended_project_id"],)
            ).fetchone()
            if proj_row:
                project = dict(proj_row)

        prompt = build_offer_prep_prompt(
            profile=profile,
            offer=offer,
            project=project,
            matched_skills=json.loads(offer.get("matched_skills_json") or "[]"),
            missing_skills=json.loads(offer.get("missing_skills_json") or "[]"),
        )
    return {"prompt": prompt}


@app.post("/api/interviews")
def create_interview(payload: InterviewCreateRequest) -> dict[str, Any]:
    with get_connection() as conn:
        exists = conn.execute("SELECT id FROM applications WHERE id = ?", (payload.application_id,)).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="Postulación no encontrada")
        interview_date = payload.interview_date.strip() or date.today().isoformat()
        cur = conn.execute(
            """
            INSERT INTO interviews (
                application_id, interview_date, round_type, interviewer,
                platform, language, raw_transcript, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.application_id,
                interview_date,
                payload.round_type,
                payload.interviewer.strip(),
                payload.platform.strip(),
                payload.language.strip(),
                payload.raw_transcript.strip(),
                payload.notes.strip(),
            ),
        )
    return {"interview_id": cur.lastrowid}


@app.get("/api/interviews/{interview_id}/eval-prompt")
def get_interview_eval_prompt(interview_id: int) -> dict[str, str]:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT i.*, o.title AS offer_title, o.company
            FROM interviews i
            JOIN applications a ON a.id = i.application_id
            JOIN job_offers o ON o.id = a.offer_id
            WHERE i.id = ?
            """,
            (interview_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Entrevista no encontrada")
        content = row["raw_transcript"] or row["notes"] or "(Sin transcripción registrada)"
        prompt = build_interview_eval_prompt(
            offer_title=row["offer_title"],
            company=row["company"],
            round_type=row["round_type"],
            language=row["language"],
            transcript_or_notes=content,
        )
    return {"prompt": prompt}


@app.post("/api/interviews/{interview_id}/import-feedback")
def import_interview_feedback(interview_id: int, payload: ImportFeedbackRequest) -> dict[str, Any]:
    try:
        parsed = parse_interview_feedback_payload(payload.raw_feedback)
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"No se pudo interpretar el JSON pegado: {exc}",
        ) from exc

    with get_connection() as conn:
        exists = conn.execute("SELECT id FROM interviews WHERE id = ?", (interview_id,)).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="Entrevista no encontrada")

        conn.execute(
            """
            UPDATE interviews
            SET overall_score = ?, ai_summary = ?, strengths_json = ?,
                weaknesses_json = ?, star_feedback = ?, improvement_plan = ?
            WHERE id = ?
            """,
            (
                parsed["overall_score"],
                parsed["ai_summary"],
                json.dumps(parsed["strengths"], ensure_ascii=False),
                json.dumps(parsed["weaknesses"], ensure_ascii=False),
                parsed["star_feedback"],
                parsed["improvement_plan"],
                interview_id,
            ),
        )

        conn.execute("DELETE FROM weakness_tags WHERE interview_id = ?", (interview_id,))
        for w in parsed["weaknesses"]:
            conn.execute(
                """
                INSERT INTO weakness_tags (interview_id, category, description, severity)
                VALUES (?, ?, ?, ?)
                """,
                (interview_id, w["category"], w["description"], w["severity"]),
            )

    return {"ok": True, "parsed": parsed}


@app.patch("/api/weaknesses/{weakness_id}")
def toggle_weakness(weakness_id: int, payload: WeaknessToggleRequest) -> dict[str, Any]:
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE weakness_tags SET resolved = ? WHERE id = ?",
            (payload.resolved, weakness_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Punto débil no encontrado")
    return {"ok": True}


@app.put("/api/profile")
def update_profile(payload: ProfileUpdateRequest) -> dict[str, Any]:
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE candidate_profile
            SET full_name = ?, headline = ?, summary = ?, location = ?,
                modality_preference = ?, english_level = ?,
                linkedin_url = ?, github_url = ?, portfolio_url = ?,
                updated_at = datetime('now', 'localtime')
            WHERE id = 1
            """,
            (
                payload.full_name,
                payload.headline,
                payload.summary,
                payload.location,
                payload.modality_preference,
                payload.english_level,
                payload.linkedin_url,
                payload.github_url,
                payload.portfolio_url,
            ),
        )
    return {"ok": True}


@app.post("/api/projects")
def create_project(payload: ProjectUpsertRequest) -> dict[str, Any]:
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO anchor_projects (name, organization, role_focus, stack_tags, summary, impact_highlights)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                payload.name,
                payload.organization,
                payload.role_focus,
                payload.stack_tags,
                payload.summary,
                payload.impact_highlights,
            ),
        )
    return {"id": cur.lastrowid}


@app.put("/api/projects/{project_id}")
def update_project(project_id: int, payload: ProjectUpsertRequest) -> dict[str, Any]:
    with get_connection() as conn:
        cur = conn.execute(
            """
            UPDATE anchor_projects
            SET name = ?, organization = ?, role_focus = ?, stack_tags = ?,
                summary = ?, impact_highlights = ?
            WHERE id = ?
            """,
            (
                payload.name,
                payload.organization,
                payload.role_focus,
                payload.stack_tags,
                payload.summary,
                payload.impact_highlights,
                project_id,
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    return {"ok": True}


@app.get("/api/radar")
def api_list_radar(
    status: str = "",
    portal: str = "",
    min_score: float = 0.0,
    search: str = "",
) -> dict[str, Any]:
    with get_connection() as conn:
        items = list_radar_jobs(conn, status=status, portal=portal, min_score=min_score, search=search)
        counts_rows = conn.execute(
            "SELECT radar_status, COUNT(*) AS cnt FROM radar_jobs GROUP BY radar_status"
        ).fetchall()
        counts = {r["radar_status"]: r["cnt"] for r in counts_rows}
    return {"items": items, "counts": counts}


@app.post("/api/radar/scan")
def api_scan_radar(payload: RadarScanRequest) -> dict[str, Any]:
    with get_connection() as conn:
        summary = scan_radar_sources(
            conn,
            sources=payload.sources,
            exclude_senior=payload.exclude_senior,
            latam_or_worldwide_only=payload.latam_or_worldwide_only,
            min_score=payload.min_score,
        )
        items = list_radar_jobs(conn)
    return {**summary, "items": items}


@app.post("/api/radar/{radar_id}/promote")
def api_promote_radar_job(radar_id: int, payload: RadarPromoteRequest) -> dict[str, Any]:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM radar_jobs WHERE id = ?", (radar_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Vacante de radar no encontrada")
        if row["imported_application_id"]:
            return {"ok": True, "already_imported": True, "application_id": row["imported_application_id"]}

        created = _insert_offer_and_application(
            conn,
            title=row["title"],
            company=row["company"] or "No especificada",
            source_portal=row["source_portal"],
            url=row["url"],
            location=row["location"],
            modality=row["modality"],
            salary_text=row["salary_text"],
            raw_description=row["raw_description"] or row["title"],
            initial_status=payload.initial_status,
            cv_version_id=payload.cv_version_id,
            notes=payload.notes or f"Importada desde Radar ({row['source_portal']})",
        )
        conn.execute(
            "UPDATE radar_jobs SET radar_status = 'Importada', imported_application_id = ? WHERE id = ?",
            (created["application_id"], radar_id),
        )
    return {"ok": True, **created}


@app.patch("/api/radar/{radar_id}")
def api_update_radar_status(radar_id: int, payload: RadarStatusRequest) -> dict[str, Any]:
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE radar_jobs SET radar_status = ? WHERE id = ?",
            (payload.radar_status, radar_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Vacante de radar no encontrada")
    return {"ok": True}


@app.delete("/api/radar/clear")
def api_clear_radar(scope: str = "discarded") -> dict[str, Any]:
    with get_connection() as conn:
        if scope == "new":
            cur = conn.execute("DELETE FROM radar_jobs WHERE radar_status = 'Nueva'")
        else:
            cur = conn.execute("DELETE FROM radar_jobs WHERE radar_status = 'Descartada'")
    return {"ok": True, "deleted": cur.rowcount}


@app.get("/api/export/excel")
def export_excel() -> Response:
    with get_connection() as conn:
        content = build_excel_workbook(conn)
    filename = f"career_tracker_{date.today().isoformat()}.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

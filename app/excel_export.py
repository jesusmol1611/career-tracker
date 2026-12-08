"""Multi-sheet formatted Excel (.xlsx) exporter for CRM data and Power BI readiness."""

from __future__ import annotations

import json
import sqlite3
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

HEADER_FILL = PatternFill("solid", fgColor="1E293B")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=10)
SUBHEADER_FILL = PatternFill("solid", fgColor="E2E8F0")
BOLD_FONT = Font(bold=True, size=10)
THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)

STATUS_FILLS = {
    "Oferta": PatternFill("solid", fgColor="DCFCE7"),
    "Entrevista técnica": PatternFill("solid", fgColor="DBEAFE"),
    "Prueba técnica": PatternFill("solid", fgColor="E0E7FF"),
    "Entrevista RRHH": PatternFill("solid", fgColor="FEF9C3"),
    "En revisión": PatternFill("solid", fgColor="F1F5F9"),
    "Aplicada": PatternFill("solid", fgColor="F8FAFC"),
    "Rechazada": PatternFill("solid", fgColor="FEE2E2"),
    "Descartada": PatternFill("solid", fgColor="FEE2E2"),
}


def _style_table(ws: Any, headers: list[str], rows: list[list[Any]], status_col: int | None = None) -> None:
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[1].height = 24

    for r_idx, row_vals in enumerate(rows, start=2):
        ws.append(row_vals)
        for c_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=r_idx, column=c_idx)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if status_col and c_idx == status_col and str(cell.value) in STATUS_FILLS:
                cell.fill = STATUS_FILLS[str(cell.value)]

    if rows:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(rows) + 1}"
    ws.freeze_panes = "A2"

    for col_idx in range(1, len(headers) + 1):
        max_len = len(str(headers[col_idx - 1]))
        for row_vals in rows[:200]:
            val = str(row_vals[col_idx - 1] if col_idx - 1 < len(row_vals) and row_vals[col_idx - 1] is not None else "")
            first_line = val.splitlines()[0] if val else ""
            max_len = max(max_len, len(first_line))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 4, 14), 48)


def build_excel_workbook(conn: sqlite3.Connection) -> bytes:
    """Build a styled multi-sheet Excel workbook from the SQLite database."""
    wb = Workbook()

    # 1. Sheet: Resumen_KPIs
    ws_kpi = wb.active
    ws_kpi.title = "Resumen_KPIs"
    totals = conn.execute(
        """
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN status != 'Guardada' THEN 1 ELSE 0 END) AS aplicadas,
            SUM(CASE WHEN screening_passed = 1 THEN 1 ELSE 0 END) AS paso_revision,
            SUM(CASE WHEN screening_passed = 0 THEN 1 ELSE 0 END) AS no_paso_revision,
            SUM(CASE WHEN status IN ('Entrevista RRHH','Prueba técnica','Entrevista técnica','Oferta') THEN 1 ELSE 0 END) AS entrevistas,
            SUM(CASE WHEN status = 'Oferta' THEN 1 ELSE 0 END) AS ofertas,
            ROUND(AVG(match_score), 1) AS promedio_match
        FROM v_applications_summary
        """
    ).fetchone()

    ws_kpi.append(["Métrica de Búsqueda Laboral", "Valor"])
    for c in (1, 2):
        cell = ws_kpi.cell(row=1, column=c)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.border = THIN_BORDER

    kpi_rows = [
        ("Total de oportunidades registradas", totals["total"] or 0),
        ("Postulaciones enviadas", totals["aplicadas"] or 0),
        ("Pasaron revisión inicial (Screening)", totals["paso_revision"] or 0),
        ("No pasaron revisión inicial", totals["no_paso_revision"] or 0),
        ("En etapa de entrevista / prueba técnica", totals["entrevistas"] or 0),
        ("Ofertas recibidas", totals["ofertas"] or 0),
        ("Score promedio de afinidad (%)", totals["promedio_match"] or 0.0),
    ]
    for idx, (label, val) in enumerate(kpi_rows, start=2):
        ws_kpi.append([label, val])
        ws_kpi.cell(row=idx, column=1).border = THIN_BORDER
        ws_kpi.cell(row=idx, column=2).border = THIN_BORDER
        ws_kpi.cell(row=idx, column=2).font = BOLD_FONT

    ws_kpi.append([])
    start_portal = ws_kpi.max_row + 1
    ws_kpi.append(["Portal", "Total", "Enviadas", "Pasó Revisión", "En Entrevista", "Match Promedio %"])
    for c in range(1, 7):
        cell = ws_kpi.cell(row=start_portal, column=c)
        cell.fill = SUBHEADER_FILL
        cell.font = BOLD_FONT
        cell.border = THIN_BORDER

    portal_rows = conn.execute("SELECT * FROM v_portal_metrics").fetchall()
    for pr in portal_rows:
        ws_kpi.append([
            pr["source_portal"],
            pr["total_applications"],
            pr["submitted_count"],
            pr["passed_screening_count"],
            pr["interview_stage_count"],
            pr["avg_match_score"],
        ])

    ws_kpi.column_dimensions["A"].width = 40
    ws_kpi.column_dimensions["B"].width = 16
    for col in ("C", "D", "E", "F"):
        ws_kpi.column_dimensions[col].width = 18

    # 2. Sheet: Postulaciones
    ws_apps = wb.create_sheet("Postulaciones")
    apps = conn.execute(
        "SELECT * FROM v_applications_summary ORDER BY last_update_date DESC, application_id DESC"
    ).fetchall()
    app_headers = [
        "ID", "Puesto", "Empresa", "Portal", "Modalidad", "Ubicación", "Salario",
        "Inglés", "Match %", "Rol Objetivo", "Proyecto Sugerido", "CV Usado",
        "Estado", "Pasó Revisión", "Fecha Postulación", "Última Actualización",
        "Etapa Descarte", "Motivo Descarte", "Seguimiento", "URL", "Notas",
    ]
    app_rows = [
        [
            r["application_id"], r["offer_title"], r["company"], r["source_portal"],
            r["modality"], r["location"], r["salary_text"], r["english_required"],
            r["match_score"], r["target_role"], r["recommended_project"], r["cv_version"],
            r["status"],
            "Sí" if r["screening_passed"] == 1 else ("No" if r["screening_passed"] == 0 else "Pendiente"),
            r["applied_date"], r["last_update_date"], r["rejection_stage"],
            r["rejection_reason"], r["follow_up_date"], r["url"], r["notes"],
        ]
        for r in apps
    ]
    _style_table(ws_apps, app_headers, app_rows, status_col=13)

    # 3. Sheet: Ofertas_Analizadas
    ws_offers = wb.create_sheet("Ofertas_Analizadas")
    offers = conn.execute(
        """
        SELECT o.*, tr.title AS role_title, ap.name AS project_name
        FROM job_offers o
        LEFT JOIN target_roles tr ON tr.id = o.detected_role_id
        LEFT JOIN anchor_projects ap ON ap.id = o.recommended_project_id
        ORDER BY o.id DESC
        """
    ).fetchall()
    offer_headers = [
        "Offer ID", "Puesto", "Empresa", "Portal", "Match %", "Rol Detectado",
        "Skills Coincidentes", "Gaps Detectados", "Proyecto Recomendado", "Inglés", "Fecha Registro",
    ]
    offer_rows = [
        [
            o["id"], o["title"], o["company"], o["source_portal"], o["match_score"],
            o["role_title"],
            ", ".join(json.loads(o["matched_skills_json"] or "[]")),
            ", ".join(json.loads(o["missing_skills_json"] or "[]")),
            o["project_name"], o["english_required"], o["created_at"],
        ]
        for o in offers
    ]
    _style_table(ws_offers, offer_headers, offer_rows)

    # 4. Sheet: Entrevistas_y_Debilidades
    ws_int = wb.create_sheet("Entrevistas_y_Debilidades")
    interviews = conn.execute(
        """
        SELECT i.*, o.title AS offer_title, o.company
        FROM interviews i
        JOIN applications a ON a.id = i.application_id
        JOIN job_offers o ON o.id = a.offer_id
        ORDER BY i.interview_date DESC, i.id DESC
        """
    ).fetchall()
    int_headers = [
        "ID", "Fecha", "Empresa", "Puesto", "Ronda", "Idioma", "Puntaje (0-10)",
        "Resumen", "Fortalezas", "Puntos Débiles", "Feedback STAR", "Plan de Mejora",
    ]
    int_rows = []
    for it in interviews:
        strengths = ", ".join(json.loads(it["strengths_json"] or "[]"))
        weak_list = json.loads(it["weaknesses_json"] or "[]")
        weak_str = " | ".join(
            f"[{w.get('severity', 'Media')}] {w.get('category', 'General')}: {w.get('description', '')}"
            if isinstance(w, dict) else str(w)
            for w in weak_list
        )
        int_rows.append([
            it["id"], it["interview_date"], it["company"], it["offer_title"],
            it["round_type"], it["language"], it["overall_score"],
            it["ai_summary"], strengths, weak_str, it["star_feedback"], it["improvement_plan"],
        ])
    _style_table(ws_int, int_headers, int_rows)

    # 5. Sheet: Proyectos_Ancla
    ws_proj = wb.create_sheet("Proyectos_Ancla")
    projs = conn.execute("SELECT * FROM anchor_projects ORDER BY id").fetchall()
    proj_headers = ["ID", "Proyecto", "Organización", "Rol Principal", "Stack", "Resumen", "Impacto"]
    proj_rows = [
        [p["id"], p["name"], p["organization"], p["role_focus"], p["stack_tags"], p["summary"], p["impact_highlights"]]
        for p in projs
    ]
    _style_table(ws_proj, proj_headers, proj_rows)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()

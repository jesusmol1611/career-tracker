"""End-to-end verification tests for Career Tracker API, DB, and Excel export."""

from __future__ import annotations

import os
import tempfile
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import load_workbook


def run_verification() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        os.environ["CAREER_TRACKER_DB"] = str(Path(tmpdir) / "test_career.db")

        from app.main import app

        with TestClient(app) as client:
            # 1. Dashboard & seed check
            r = client.get("/api/dashboard")
            assert r.status_code == 200, r.text
            dash = r.json()
            assert len(dash["target_roles"]) == 4
            assert any("Ganadero" in p["name"] for p in dash["anchor_projects"])
            assert len(dash["cv_versions"]) == 3

            # 2. Offer creation & local matching
            offer_resp = client.post(
                "/api/offers",
                json={
                    "title": "Junior Data Analyst",
                    "company": "Fintech Demo",
                    "source_portal": "LinkedIn",
                    "raw_description": (
                        "Buscamos Data Analyst Junior con dominio de SQL, Power BI, DAX, "
                        "Power Query, Python Pandas y Excel avanzado. Trabajo remoto. Inglés B1."
                    ),
                    "initial_status": "Aplicada",
                },
            )
            assert offer_resp.status_code == 200, offer_resp.text
            odata = offer_resp.json()
            app_id = odata["application_id"]
            assert odata["match_score"] >= 70.0
            assert "SQL" in odata["matched_skills"]
            assert "Power BI" in odata["matched_skills"]

            # 3. Update status & screening result
            upd = client.patch(
                f"/api/applications/{app_id}",
                json={"status": "Entrevista RRHH", "screening_passed": 1},
            )
            assert upd.status_code == 200

            # 4. Prep prompt
            prep = client.get(f"/api/applications/{app_id}/prep-prompt")
            assert prep.status_code == 200
            assert "Fintech Demo" in prep.json()["prompt"]

            # 5. Interview creation, eval prompt, and JSON feedback import
            int_resp = client.post(
                "/api/interviews",
                json={
                    "application_id": app_id,
                    "round_type": "Entrevista Técnica",
                    "raw_transcript": "Me preguntaron por esquema estrella y DAX CALCULATE.",
                },
            )
            assert int_resp.status_code == 200
            int_id = int_resp.json()["interview_id"]

            ep = client.get(f"/api/interviews/{int_id}/eval-prompt")
            assert ep.status_code == 200
            assert "overall_score" in ep.json()["prompt"]

            fb = client.post(
                f"/api/interviews/{int_id}/import-feedback",
                json={
                    "raw_feedback": """```json
                    {
                      "overall_score": 8.0,
                      "ai_summary": "Buen dominio práctico de SQL y modelado.",
                      "strengths": ["Esquema estrella claro", "Experiencia real con 3FN"],
                      "weaknesses": [
                        {"category": "Técnico", "description": "Duda al explicar contexto de filtro en DAX", "severity": "Media"}
                      ],
                      "star_feedback": "Usó ejemplos reales, faltó cuantificar tiempo ahorrado.",
                      "improvement_plan": "1. Repasar CALCULATE. 2. Preparar métricas de impacto."
                    }
                    ```"""
                },
            )
            assert fb.status_code == 200, fb.text

            # 6. Excel export check
            xls = client.get("/api/export/excel")
            assert xls.status_code == 200
            wb = load_workbook(BytesIO(xls.content))
            assert set(wb.sheetnames) == {
                "Resumen_KPIs",
                "Postulaciones",
                "Ofertas_Analizadas",
                "Entrevistas_y_Debilidades",
                "Proyectos_Ancla",
            }
            assert wb["Postulaciones"].max_row == 2
            assert wb["Entrevistas_y_Debilidades"].max_row == 2

            # 7. Radar scan (mocked HTTP), promote & discard flow
            from app.database import get_connection
            from app.radar import scan_radar_sources

            def fake_http_get(url: str):
                if "getonbrd.com" in url:
                    return {
                        "data": [
                            {
                                "id": "jr-data-analyst-1",
                                "attributes": {
                                    "title": "Junior Data Analyst",
                                    "company": {"data": {"attributes": {"name": "Fintech LATAM"}}},
                                    "seniority": {"data": {"id": "2", "attributes": {"name": "Junior"}}},
                                    "description": "<p>Buscamos analista con SQL, Power BI, DAX y Python Pandas.</p>",
                                    "remote": True,
                                    "remote_zone": "LATAM",
                                    "min_salary": 900,
                                    "max_salary": 1300,
                                    "published_at": "2026-12-05T10:00:00Z",
                                    "category_name": "Data Science",
                                },
                                "links": {"public_url": "https://www.getonbrd.com/jobs/jr-data-analyst-1"},
                            },
                            {
                                "id": "sr-architect-2",
                                "attributes": {
                                    "title": "Data Engineer",
                                    "company": {"data": {"attributes": {"name": "MegaCorp"}}},
                                    "seniority": {"data": {"id": "4", "attributes": {"name": "Senior"}}},
                                    "description": "<p>ETL and SQL pipelines.</p>",
                                    "remote": True,
                                    "remote_zone": "Worldwide",
                                },
                                "links": {"public_url": "https://www.getonbrd.com/jobs/sr-architect-2"},
                            },
                            {
                                "id": "exp-data-3",
                                "attributes": {
                                    "title": "Data Engineer",
                                    "company": {"data": {"attributes": {"name": "HighExpCo"}}},
                                    "seniority": {"data": {"id": "3", "attributes": {"name": "Semi Senior"}}},
                                    "description": "<p>Mínimo 4 años de experiencia en ingeniería de datos.</p>",
                                    "remote": True,
                                    "remote_zone": "LATAM",
                                },
                                "links": {"public_url": "https://www.getonbrd.com/jobs/exp-data-3"},
                            },
                        ]
                    }
                if "remotive.com" in url:
                    return {
                        "jobs": [
                            {
                                "id": 9001,
                                "title": "Data Automation Developer (Python)",
                                "company_name": "RemoteOps",
                                "candidate_required_location": "Worldwide",
                                "category": "Data",
                                "tags": ["python", "sql", "etl"],
                                "publication_date": "2026-12-05",
                                "description": "<p>Python, SQL, ETL and Excel automation.</p>",
                                "url": "https://remotive.com/remote-jobs/9001",
                            },
                            {
                                "id": 9002,
                                "title": "Python Data Analyst",
                                "company_name": "USOnlyCorp",
                                "candidate_required_location": "USA",
                                "category": "Data",
                                "tags": ["python", "sql"],
                                "description": "<p>Python and SQL.</p>",
                                "url": "https://remotive.com/remote-jobs/9002",
                            },
                            {
                                "id": 9003,
                                "title": "Freelance Copywriter",
                                "company_name": "Agency",
                                "candidate_required_location": "Worldwide",
                                "category": "Software Dev",
                                "tags": ["software"],
                                "description": "<p>Writing SEO copy.</p>",
                                "url": "https://remotive.com/remote-jobs/9003",
                            },
                            {
                                "id": 9004,
                                "title": "Software Engineer",
                                "company_name": "FloridaCo",
                                "candidate_required_location": "Remote, Florida",
                                "category": "Software Dev",
                                "tags": ["python", "sql"],
                                "description": "<p>Python and SQL.</p>",
                                "url": "https://remotive.com/remote-jobs/9004",
                            },
                        ]
                    }
                if "jobicy.com" in url:
                    return {
                        "jobs": [
                            {
                                "id": 7001,
                                "jobTitle": "Python Software Engineer",
                                "companyName": "SeniorLevelCo",
                                "jobGeo": "Worldwide",
                                "jobLevel": "Senior",
                                "jobDescription": "<p>Python and SQL.</p>",
                                "url": "https://jobicy.com/jobs/7001",
                            },
                            {
                                "id": 7002,
                                "jobTitle": "Board Certified Behavior Analyst (BCBA)",
                                "companyName": "Clinic",
                                "jobGeo": "Worldwide",
                                "jobLevel": "Any",
                                "jobDescription": "<p>Clinical therapy.</p>",
                                "url": "https://jobicy.com/jobs/7002",
                            },
                        ]
                    }
                return {"jobs": []}

            with get_connection() as conn:
                scan_res = scan_radar_sources(
                    conn,
                    sources=["GetOnBrd", "Remotive", "Jobicy"],
                    exclude_senior=True,
                    latam_or_worldwide_only=True,
                    http_get=fake_http_get,
                )
                assert scan_res["new_saved"] == 2, scan_res
                # Deduplication check on re-scan
                rescan_res = scan_radar_sources(
                    conn,
                    sources=["GetOnBrd", "Remotive", "Jobicy"],
                    exclude_senior=True,
                    latam_or_worldwide_only=True,
                    http_get=fake_http_get,
                )
                assert rescan_res["new_saved"] == 0

            radar_list = client.get("/api/radar").json()["items"]
            assert len(radar_list) == 2
            top_radar = radar_list[0]
            promo = client.post(f"/api/radar/{top_radar['id']}/promote", json={"initial_status": "Guardada"})
            assert promo.status_code == 200 and promo.json()["ok"] is True

            second_radar = radar_list[1]
            disc = client.patch(f"/api/radar/{second_radar['id']}", json={"radar_status": "Descartada"})
            assert disc.status_code == 200
            clr = client.delete("/api/radar/clear?scope=discarded")
            assert clr.status_code == 200 and clr.json()["deleted"] == 1

            # 8. Root HTML check
            home = client.get("/")
            assert home.status_code == 200
            assert "Career Tracker" in home.text
            assert "Radar Automático" in home.text

    print("ALL_VERIFICATION_CHECKS_PASSED")


if __name__ == "__main__":
    run_verification()

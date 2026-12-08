"""Idempotent initial profile, target roles, skills, anchor projects, and CV versions."""

from __future__ import annotations

import sqlite3

PROFILE_DATA = {
    "full_name": "Jesús Abraham Molina Pérez",
    "headline": "Ingeniero en Informática | Data Analyst / BI | Data Engineer Jr. & Automatización",
    "summary": (
        "Ingeniero en Informática enfocado en Análisis de Datos, Business Intelligence, "
        "Modelado de Bases de Datos y Automatización de Procesos. Experiencia en PDVSA Intevep "
        "desarrollando sistemas de control de inventarios (SQLite, 3FN, triggers) y flujos "
        "automatizados en Excel/VBA. Competente en SQL, Python (Pandas) y Power BI para "
        "transformar datos crudos en reportes ejecutivos automatizados."
    ),
    "location": "Los Teques / Caracas, Venezuela",
    "modality_preference": "Remoto (global/LATAM) o Híbrido/Presencial (Los Teques / Caracas)",
    "english_level": "B1 (lectura técnica fluida, comunicación intermedia)",
    "linkedin_url": "https://www.linkedin.com/in/jesus-molina-a905b932b/",
    "github_url": "https://github.com/jesusmol1611",
    "portfolio_url": "",
}

TARGET_ROLES = [
    (
        1,
        "Data Analyst (Junior / Entry-Level)",
        "Analista de Datos, BI Analyst, Reporting Analyst, Analista de Inteligencia de Negocios",
        "Data / BI",
        "Dominio del ciclo completo: extracción/limpieza (SQL, Python/Pandas, Power Query), modelado (esquema estrella) y visualización (Power BI, DAX, Excel avanzado).",
    ),
    (
        2,
        "Data Engineer (Junior) / Analytics Engineer",
        "ETL Developer Jr., Junior BI Developer, Data Operations",
        "Data Engineering",
        "Diseño de bases de datos relacionales desde cero (3FN, triggers en SQLite/PostgreSQL/MySQL) y pipelines de automatización en Python.",
    ),
    (
        3,
        "Process Automation Specialist / RPA Jr.",
        "Analista de Automatización, Python Developer Jr. (Scripting), Operations Analyst",
        "Automatización",
        "Experiencia probada eliminando trabajo manual con Python, VBA y desarrollo web a medida para instituciones y empresas reales.",
    ),
    (
        4,
        "Backend / Full-Stack Developer Jr. o Soporte TI",
        "PHP/Laravel Developer Jr., Analista de Sistemas, Especialista de Infraestructura/Redes",
        "Desarrollo / TI",
        "Título de Ingeniero en Informática y experiencia desplegando sistemas web (Laravel/MySQL) e infraestructura física/redes.",
    ),
]

SKILLS = [
    ("SQL", "Data / BI", "Avanzado", 3, "sql,dql,dml,ddl,queries,consultas"),
    ("PostgreSQL", "Data / BI", "Intermedio-Avanzado", 2, "postgresql,postgres,psql"),
    ("MySQL", "Data / BI", "Intermedio-Avanzado", 2, "mysql,mariadb"),
    ("SQLite", "Data / BI", "Avanzado", 2, "sqlite,sqlite3"),
    ("Python", "Desarrollo & Datos", "Intermedio-Avanzado", 3, "python,scripting,python3"),
    ("Pandas", "Data / BI", "Intermedio-Avanzado", 3, "pandas,dataframe,data cleaning,limpieza de datos"),
    ("Power BI", "Data / BI", "Avanzado", 3, "power bi,powerbi,pbi"),
    ("Power Query / M", "Data / BI", "Avanzado", 2, "power query,powerquery,lenguaje m,m language"),
    ("DAX", "Data / BI", "Intermedio-Avanzado", 3, "dax,medidas calculadas,calculated measures"),
    ("Modelado Dimensional", "Data / BI", "Intermedio-Avanzado", 3, "esquema estrella,star schema,modelado dimensional,data modeling,3fn,normalizacion,triggers"),
    ("Excel Avanzado", "Data / BI", "Avanzado", 2, "excel,tablas dinamicas,pivot tables,formulas matriciales"),
    ("VBA / Macros", "Automatización", "Intermedio-Avanzado", 2, "vba,macros,visual basic"),
    ("Estadística", "Data / BI", "Fundamentos", 2, "estadistica,statistics,kpi,metricas,metrics"),
    ("ETL / Automatización", "Automatización", "Intermedio-Avanzado", 3, "etl,pipeline,automatizacion,automation,rpa,pypdf,watchdog,scraping"),
    ("React / TypeScript", "Desarrollo Web", "Intermedio", 2, "react,typescript,vite,tailwind,recharts"),
    ("Node.js / Express", "Desarrollo Web", "Intermedio", 2, "node,nodejs,node.js,express,prisma,zod,exceljs,multer,archiver"),
    ("PHP / Laravel", "Desarrollo Web", "Intermedio", 2, "php,laravel"),
    ("HTML / CSS", "Desarrollo Web", "Intermedio", 1, "html,css,frontend"),
    ("Git", "Ingeniería", "Intermedio", 2, "git,github,control de versiones"),
    ("Tkinter / Desktop", "Desarrollo", "Intermedio", 1, "tkinter,escritorio,desktop,pdf"),
    ("Redes / Infraestructura", "Soporte TI", "Intermedio", 1, "redes,infraestructura,soporte,networking,hardware"),
]

ANCHOR_PROJECTS = [
    (
        "Plantillas Automatizadas de Asistencia y Seguimiento",
        "PDVSA INTEVEP",
        "Data Analyst (Junior / Entry-Level)",
        "Excel Avanzado, VBA, Macros, Reportes, Limpieza de Datos",
        "Plantillas automatizadas en Excel/VBA para control de asistencia, seguimiento de actividades y generación ágil de reportes operativos.",
        "Reducción de carga manual operativa y estandarización de datos para seguimiento.",
    ),
    (
        "Sistema de Gestión de Inventario de Escritorio (3FN + PDF)",
        "PDVSA INTEVEP",
        "Data Engineer (Junior) / Analytics Engineer",
        "Python, Tkinter, SQLite, 3FN, Triggers, Matriz de Stock, PDF",
        "Aplicación de escritorio con base de datos relacional normalizada en 3FN, triggers de integridad, matriz de stock y generación automática de comprobantes PDF.",
        "Control transaccional trazable sin hojas dispersas ni inconsistencias de inventario.",
    ),
    (
        "Automatización de Clasificación Contable de Comprobantes Bancarios",
        "Proyecto Independiente",
        "Process Automation Specialist / RPA Jr.",
        "Python, pypdf, watchdog, openpyxl, SQLite, SHA-256, ETL",
        "Sistema local en segundo plano (watchdog + pypdf) para lectura multi-banco de comprobantes PDF, deduplicación SHA-256, clasificación jerárquica sobre SQLite y generación automática de reportes mensuales en Excel (openpyxl).",
        "Reducción de cierre contable manual de días a segundos con 165+ entidades y trazabilidad completa.",
    ),
    (
        "Sistema Web de Automatización e Impresión Documental",
        'UTIP Hospital "Dr. Victorino Santaella"',
        "Backend / Full-Stack Developer Jr. o Soporte TI",
        "PHP, Laravel, MySQL, HTML/CSS, Automatización Documental",
        "Sistema web a medida en PHP/Laravel + MySQL para agilizar flujos operativos e impresión documental en unidad clínica.",
        "Estandarización documental y ahorro de tiempo en procesos internos de salud.",
    ),
    (
        "Sistema Web de Citas Médicas y Récipes Automatizados",
        "Centro Clínico Popular El Rincón",
        "Backend / Full-Stack Developer Jr. o Soporte TI",
        "PHP, Laravel, PostgreSQL, PDF, Backups, Automatización",
        "Sistema web desarrollado en PHP/Laravel y PostgreSQL para registro automatizado de citas médicas, emisión de récipes en PDF y políticas continuas de respaldo.",
        "Estandarización de atención clínica y resguardo confiable de registros médicos.",
    ),
    (
        "Sistema de Control Ganadero + Automatización",
        "Proyecto en desarrollo",
        "Data Engineer (Junior) / Analytics Engineer",
        "React, TypeScript, Node.js, Express, Prisma ORM, SQLite, Tailwind CSS, Recharts, Zod, ExcelJS",
        "Aplicación web monolito offline en Windows (React/TypeScript/Vite + Node.js/Express/Prisma/SQLite) para control ganadero integral, gráficas con Recharts, validación con Zod, exportación multi-hoja .xlsx/.csv con ExcelJS y respaldos automáticos en .zip.",
        "Digitalización operativa 100% offline con analítica visual, reportes Excel/CSV y respaldos automatizados.",
    ),
]

CV_VERSIONS = [
    ("CV - Data Analyst / BI", "Data Analyst (Junior / Entry-Level)", "Enfocado en SQL, Power BI (DAX, Power Query), Python/Pandas y Excel/VBA."),
    ("CV - Data Engineer / Automatización", "Data Engineer (Junior) / Analytics Engineer", "Enfocado en modelado 3FN, triggers, pipelines Python (pypdf/watchdog/openpyxl) y sistema ganadero."),
    ("CV - Desarrollo Web / Sistemas", "Backend / Full-Stack Developer Jr. o Soporte TI", "Enfocado en PHP/Laravel, MySQL, sistemas administrativos y redes."),
]


def seed_initial_data(conn: sqlite3.Connection) -> None:
    """Populate reference tables if empty without overwriting user edits."""
    existing_profile = conn.execute("SELECT id FROM candidate_profile WHERE id = 1").fetchone()
    if not existing_profile:
        conn.execute(
            """
            INSERT INTO candidate_profile (
                id, full_name, headline, summary, location, modality_preference,
                english_level, linkedin_url, github_url, portfolio_url
            ) VALUES (
                1, :full_name, :headline, :summary, :location, :modality_preference,
                :english_level, :linkedin_url, :github_url, :portfolio_url
            )
            """,
            PROFILE_DATA,
        )

    for rank, title, alt, category, why_fit in TARGET_ROLES:
        conn.execute(
            """
            INSERT OR IGNORE INTO target_roles (priority_rank, title, alt_titles, category, why_fit)
            VALUES (?, ?, ?, ?, ?)
            """,
            (rank, title, alt, category, why_fit),
        )

    for name, category, level, weight, keywords_csv in SKILLS:
        conn.execute(
            """
            INSERT OR IGNORE INTO skills (name, category, proficiency_level, weight, keywords_csv)
            VALUES (?, ?, ?, ?, ?)
            """,
            (name, category, level, weight, keywords_csv),
        )

    for name, org, role_focus, stack_tags, summary, impact in ANCHOR_PROJECTS:
        conn.execute(
            """
            INSERT OR IGNORE INTO anchor_projects (
                name, organization, role_focus, stack_tags, summary, impact_highlights
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (name, org, role_focus, stack_tags, summary, impact),
        )

    role_map = {
        row["title"]: row["id"]
        for row in conn.execute("SELECT id, title FROM target_roles").fetchall()
    }
    for cv_name, role_title, notes in CV_VERSIONS:
        conn.execute(
            """
            INSERT OR IGNORE INTO cv_versions (name, target_role_id, summary_notes)
            VALUES (?, ?, ?)
            """,
            (cv_name, role_map.get(role_title), notes),
        )

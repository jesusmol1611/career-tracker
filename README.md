# Career Tracker & Job Radar

Aplicación web local desarrollada en **Python (FastAPI) + SQLite (3FN) + OpenPyXL** para gestionar de punta a punta la búsqueda laboral en Datos, Business Intelligence, Automatización y Desarrollo de Software, sin depender de llamadas pagas a APIs de LLM (*modo manual híbrido*).

---

## Características principales

### 1. Base de datos relacional en 3FN + vistas analíticas para Power BI
- Esquema SQLite normalizado (`app/database.py`) con integridad referencial (`PRAGMA foreign_keys = ON`):
  - `candidate_profile`, `target_roles`, `skills`, `anchor_projects`, `cv_versions`
  - `job_offers`, `applications`, `application_events` (bitácora de transiciones de estado)
  - `interviews`, `weakness_tags`, `radar_jobs`
- Vistas SQL preparadas para analítica y conexión directa desde **Power BI**:
  - `v_applications_summary`
  - `v_portal_metrics`
  - `v_recurring_weaknesses`

### 2. Radar Automático de Vacantes (`app/radar.py`)
- Consulta fuentes abiertas con API pública sin requerir API Keys ni evadir barreras anti-bot:
  - **GetOnBrd** (categorías `data-science-analytics` y `programming`, expandiendo empresa y seniority)
  - **Remotive**, **Jobicy** y **RemoteOK**
- Filtrado configurable en 3 capas:
  - Relevancia técnica contra roles objetivo y exclusión de títulos fuera de perfil.
  - Exclusión de cargos *Senior / Lead / Manager / Expert* por título, metadato de API (`seniority` / `jobLevel`) y años mínimos de experiencia en la descripción.
  - Priorización de vacantes remotas (LATAM / Mundial) o ubicadas en Venezuela.
- Deduplicación automática por `(source_portal, external_id)` y promoción con 1 clic al CRM (`POST /api/radar/{id}/promote`).

### 3. Analizador Local de Ofertas (`app/matcher.py`)
- Calcula el porcentaje de afinidad (`match_score`) ponderado frente al stack configurado.
- Detecta nivel de inglés requerido, modalidad, skills coincidentes, posibles *gaps* técnicos, rol objetivo y proyecto ancla recomendado.
- Incluye lectura asistida de URLs (`POST /api/offers/fetch-url`) con respaldo manual para portales que requieren sesión o renderizado en cliente.

### 4. Modo Manual Híbrido y Evaluación de Entrevistas (`app/prompts.py`)
- Genera prompts estructurados listos para copiar y usar en cualquier asistente externo (para adaptar bullets del CV o evaluar transcripciones/notas de entrevistas bajo rúbrica STAR).
- Importa la respuesta JSON resultante (`POST /api/interviews/{id}/import-feedback`) para registrar puntaje, fortalezas, plan de mejora y puntos débiles rastreables.

### 5. Exportación Multi-hoja a Excel (`app/excel_export.py`)
- Genera un libro `.xlsx` formateado con 5 hojas (`Resumen_KPIs`, `Postulaciones`, `Ofertas_Analizadas`, `Entrevistas_y_Debilidades`, `Proyectos_Ancla`).

---

## Stack tecnológico

- **Backend:** Python 3.12+, FastAPI, Uvicorn, Pydantic v2
- **Base de datos:** SQLite (3FN, vistas analíticas)
- **Ingesta y exportación:** `httpx`, `beautifulsoup4`, `openpyxl`
- **Frontend:** HTML5, CSS3, JavaScript vanilla (SPA sin dependencias externas)
- **Pruebas:** `fastapi.testclient` (`tests/test_app.py`)

---

## Estructura del proyecto

```text
career-tracker/
├── app/
│   ├── __init__.py
│   ├── database.py       # Esquema SQLite 3FN, vistas analíticas y migraciones
│   ├── excel_export.py   # Exportación multi-hoja .xlsx con estilos
│   ├── main.py           # API REST FastAPI y servicio de estáticos
│   ├── matcher.py        # Scoring local de compatibilidad y extractor URL
│   ├── prompts.py        # Generadores de prompts y parser JSON de entrevistas
│   ├── radar.py          # Radar automático en APIs abiertas y filtros de nivel/región
│   └── seed.py           # Carga inicial idempotente de perfil, roles, skills y proyectos
├── static/
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── tests/
│   └── test_app.py       # Pruebas end-to-end (DB temporal, API, Excel y Radar)
├── requirements.txt
└── run_app.bat
```

---

## Instalación y ejecución local

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

En Windows también puedes iniciar la aplicación directamente con `run_app.bat` y abrir `http://127.0.0.1:8000`.

### Ejecutar pruebas

```powershell
.\.venv\Scripts\python.exe -m tests.test_app
```

---

## Autor

**Jesús Abraham Molina Pérez**  
Ingeniero en Informática · Data Analytics / BI / Automatización  
[LinkedIn](https://www.linkedin.com/in/jesus-molina-a905b932b/) · [GitHub](https://github.com/jesusmol1611)

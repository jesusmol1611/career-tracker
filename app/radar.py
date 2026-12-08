"""Automatic zero-token job radar fetching open public APIs and scoring against the user's profile."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from typing import Any, Callable

import httpx
from bs4 import BeautifulSoup

from app.matcher import analyze_offer, normalize_text

DEFAULT_SOURCES = ["GetOnBrd", "Remotive", "Jobicy", "RemoteOK"]

RELEVANT_KEYWORDS = [
    "data analyst",
    "bi analyst",
    "reporting analyst",
    "business analyst",
    "operations analyst",
    "data engineer",
    "analytics engineer",
    "data scientist",
    "analytics",
    "analista de datos",
    "analista bi",
    "business intelligence",
    "power bi",
    "powerbi",
    "sql",
    "etl",
    "python",
    "pandas",
    "excel",
    "vba",
    "automatiz",
    "automation",
    "rpa",
    "laravel",
    "php",
    "react",
    "typescript",
    "node",
    "express",
    "prisma",
    "sqlite",
    "postgresql",
    "mysql",
    "database",
    "base de datos",
    "reporting",
    "backend",
    "full stack",
    "full-stack",
    "fullstack",
    "software engineer",
    "software developer",
    "solutions developer",
    "desarrollador",
    "systems analyst",
    "analista de sistemas",
    "soporte ti",
    "it support",
]

OFF_TARGET_TITLE_KEYWORDS = [
    "copywriter",
    "behavior analyst",
    "bcba",
    "marketer",
    "marketing",
    "office assistant",
    "recruiter",
    "account executive",
    "threat intelligence",
    "osint",
    "evangelist",
    "developer relations",
    "devrel",
    "actuario",
    "actuary",
    "sales representative",
]

SENIOR_BLOCK_KEYWORDS = [
    "senior",
    "sr.",
    "sr ",
    "staff ",
    "principal ",
    "lead ",
    "tech lead",
    "team lead",
    "head of",
    "director",
    "vp ",
    "manager",
    "architect",
    "arquitecto",
    "expert",
    "executive",
]

SENIOR_TITLE_LEVEL_RE = re.compile(r"(?:^|\s)(?:iii|iv|v|p[3-9]|l[4-9]|[3-9])(?:\s|$)")
HIGH_EXPERIENCE_RE = re.compile(
    r"(?:"
    r"(?:minimum|minimo|at least|al menos)\s*(?:[3-9]|1[0-9])\s*(?:\+\s*)?(?:years?|anos|yrs?)"
    r"|(?:[3-9]|1[0-9])\s*\+\s*(?:years?|anos|yrs?)"
    r"|(?:[4-9]|1[0-9])\s*(?:to|a|-)\s*(?:[5-9]|1[0-9])\s*(?:years?|anos|yrs?)"
    r"|(?:[4-9]|1[0-9])\s+(?:years?|anos)\s+(?:of\s+)?(?:experience|experiencia)"
    r")"
)

EXPLICIT_NON_LATAM_PATTERNS = [
    r"\busa\b",
    r"\bu\.s\.a?\b",
    r"\bunited states\b",
    r"\bus only\b",
    r"\bus-only\b",
    r"\bflorida\b",
    r"\btexas\b",
    r"\bcalifornia\b",
    r"\bnew york\b",
    r"\bcanada\b",
    r"\btoronto\b",
    r"\buk\b",
    r"\bunited kingdom\b",
    r"\blondon\b",
    r"\beurope\b",
    r"\beu only\b",
    r"\bemea\b",
    r"\bdublin\b",
    r"\bireland\b",
    r"\bgermany\b",
    r"\bberlin\b",
    r"\bmunich\b",
    r"\bspain\b",
    r"\bmadrid\b",
    r"\bbarcelona\b",
    r"\bfrance\b",
    r"\bpoland\b",
    r"\bnetherlands\b",
    r"\baustralia\b",
    r"\bsydney\b",
    r"\bmelbourne\b",
    r"\bapac\b",
    r"\basia\b",
    r"\bindia\b",
    r"\bsingapore\b",
    r"\bjapan\b",
    r"\bchile\b",
    r"\bperu\b",
    r"\bcolombia\b",
    r"\bmexico\b",
    r"\bargentina\b",
    r"\bbrazil\b",
]

GLOBAL_OR_LATAM_ALLOW = [
    "worldwide",
    "anywhere",
    "global",
    "latam",
    "latin america",
    "latinoamerica",
    "south america",
    "americas",
    "venezuela",
    "all countries",
]


def _clean_html(raw_html: str) -> str:
    """Convert HTML job descriptions to clean plain text."""
    if not raw_html:
        return ""
    soup = BeautifulSoup(raw_html, "html.parser")
    lines = [line.strip() for line in soup.get_text("\n").splitlines() if line.strip()]
    return "\n".join(lines)[:12000]


def _format_epoch_or_iso(val: Any) -> str:
    if not val:
        return ""
    if isinstance(val, (int, float)):
        try:
            return datetime.fromtimestamp(float(val), tz=timezone.utc).date().isoformat()
        except Exception:
            return str(val)
    text = str(val).strip()
    return text[:10] if len(text) >= 10 else text


def is_relevant_job(title: str, tags_text: str = "") -> bool:
    """Keep roles aligned with Data/BI, ETL, Automation, or Web/Software Engineering."""
    norm_title = f" {normalize_text(title)} "
    if any(bad in norm_title for bad in OFF_TARGET_TITLE_KEYWORDS):
        return False
    hay = f"{norm_title} {normalize_text(tags_text)} "
    return any(kw in hay for kw in RELEVANT_KEYWORDS)


def detect_seniority(title: str, api_seniority: str = "", raw_description: str = "") -> tuple[bool, str]:
    """Return (is_senior_or_above, display_label) checking title, API metadata, and years required."""
    norm_title = f" {normalize_text(title)} "
    norm_api = normalize_text(api_seniority)
    norm_desc = normalize_text(raw_description)

    if any(kw in norm_title for kw in SENIOR_BLOCK_KEYWORDS) or SENIOR_TITLE_LEVEL_RE.search(norm_title):
        return True, api_seniority.strip() or "Senior / Alto"

    if norm_api and any(kw in norm_api for kw in ["senior", "expert", "director", "lead", "staff", "principal", "manager"]):
        return True, api_seniority.strip()

    if HIGH_EXPERIENCE_RE.search(norm_desc):
        return True, api_seniority.strip() or "3+ años exp."

    if api_seniority.strip() and norm_api not in {"any", "none"}:
        return False, api_seniority.strip()
    if any(k in norm_title for k in [" jr", "junior", "entry", "intern", "trainee", "pasante", " i "]):
        return False, "Junior / Entry"
    return False, "No especificado"


def is_senior_title(title: str) -> bool:
    """Backward-compatible wrapper checking only title seniority."""
    is_sr, _ = detect_seniority(title)
    return is_sr


def is_latam_or_worldwide(location: str, remote_zone: str = "", modality: str = "Remoto") -> bool:
    """Reject non-remote jobs outside Venezuela and listings restricted to non-LATAM regions."""
    loc_norm = normalize_text(f"{location} {remote_zone}")
    mod_norm = normalize_text(modality)
    if "remoto" not in mod_norm and "remote" not in mod_norm:
        if not any(v in loc_norm for v in ["venezuela", "caracas", "los teques", "miranda"]):
            return False
    if not loc_norm:
        return True
    if any(w in loc_norm for w in GLOBAL_OR_LATAM_ALLOW):
        return True
    if any(re.search(pat, loc_norm) for pat in EXPLICIT_NON_LATAM_PATTERNS):
        return False
    return True


def _default_http_get(url: str) -> Any:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json",
    }
    with httpx.Client(timeout=15.0, follow_redirects=True, headers=headers) as client:
        resp = client.get(url)
        resp.raise_for_status()
        return resp.json()


def _fetch_getonbrd(http_get: Callable[[str], Any]) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    for cat in ("data-science-analytics", "programming"):
        url = f"https://www.getonbrd.com/api/v0/categories/{cat}/jobs?per_page=30&expand=%5B%22company%22,%22seniority%22%5D"
        payload = http_get(url)
        for job in payload.get("data", []) or []:
            jid = str(job.get("id") or "")
            if not jid or jid in seen_ids:
                continue
            seen_ids.add(jid)
            attrs = job.get("attributes") or {}
            links = job.get("links") or {}
            title = str(attrs.get("title") or "").strip()
            if not title:
                continue

            # Extract company name from slug fallback if company object only has id/type
            comp_raw = attrs.get("company") or {}
            comp_data = comp_raw.get("data") if isinstance(comp_raw, dict) else None
            company = ""
            if isinstance(comp_data, dict):
                comp_attrs = comp_data.get("attributes") or {}
                company = str(comp_attrs.get("name") or comp_data.get("id") or "").strip()
            if not company:
                company = "GetOnBrd"
            company = company.replace("-", " ").title() if "-" in company and " " not in company else company

            desc_parts = [
                attrs.get("description_headline") or "",
                _clean_html(attrs.get("description") or ""),
                attrs.get("functions_headline") or "",
                _clean_html(attrs.get("functions") or ""),
                attrs.get("desirable_headline") or "",
                _clean_html(attrs.get("desirable") or ""),
            ]
            raw_desc = "\n".join(p for p in desc_parts if p).strip() or title

            min_sal = attrs.get("min_salary")
            max_sal = attrs.get("max_salary")
            salary_text = ""
            if min_sal and max_sal:
                salary_text = f"${min_sal} - ${max_sal} USD"
            elif min_sal:
                salary_text = f"Desde ${min_sal} USD"
            elif max_sal:
                salary_text = f"Hasta ${max_sal} USD"

            remote = bool(attrs.get("remote"))
            remote_zone = str(attrs.get("remote_zone") or "").strip()
            countries = attrs.get("countries") or []
            if isinstance(countries, list):
                countries_str = ", ".join(str(c) for c in countries if c)
            else:
                countries_str = str(countries)
            location = remote_zone or countries_str or ("Remoto" if remote else "LATAM")
            modality = "Remoto" if remote else "Híbrido / Presencial"

            sen_raw = attrs.get("seniority") or {}
            sen_data = sen_raw.get("data") if isinstance(sen_raw, dict) else None
            sen_label = ""
            if isinstance(sen_data, dict):
                sen_attrs = sen_data.get("attributes") or {}
                sen_label = str(sen_attrs.get("name") or "").strip()

            items.append(
                {
                    "source_portal": "GetOnBrd",
                    "external_id": jid,
                    "url": str(links.get("public_url") or ""),
                    "title": title,
                    "company": company,
                    "location": location,
                    "modality": modality,
                    "salary_text": salary_text,
                    "seniority_label": sen_label,
                    "published_at": _format_epoch_or_iso(attrs.get("published_at")),
                    "raw_description": raw_desc,
                    "tags_text": f"{attrs.get('category_name') or ''} {cat}",
                }
            )
    return items


def _fetch_remotive(http_get: Callable[[str], Any]) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    for cat in ("data", "software-dev"):
        url = f"https://remotive.com/api/remote-jobs?category={cat}&limit=40"
        payload = http_get(url)
        for job in payload.get("jobs", []) or []:
            jid = str(job.get("id") or "")
            if not jid or jid in seen_ids:
                continue
            seen_ids.add(jid)
            tags = job.get("tags") or []
            tags_str = " ".join(str(t) for t in tags) if isinstance(tags, list) else str(tags)
            items.append(
                {
                    "source_portal": "Remotive",
                    "external_id": jid,
                    "url": str(job.get("url") or ""),
                    "title": str(job.get("title") or "").strip(),
                    "company": str(job.get("company_name") or "").strip(),
                    "location": str(job.get("candidate_required_location") or "Worldwide").strip(),
                    "modality": "Remoto",
                    "salary_text": str(job.get("salary") or "").strip(),
                    "published_at": _format_epoch_or_iso(job.get("publication_date")),
                    "raw_description": _clean_html(job.get("description") or "") or str(job.get("title") or ""),
                    "tags_text": f"{job.get('category') or ''} {tags_str}",
                }
            )
    return items


def _fetch_jobicy(http_get: Callable[[str], Any]) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    payload = http_get("https://jobicy.com/api/v2/remote-jobs?count=50")
    for job in payload.get("jobs", []) or []:
        jid = str(job.get("id") or "")
        if not jid:
            continue
        smin = job.get("salaryMin")
        smax = job.get("salaryMax")
        curr = job.get("salaryCurrency") or "USD"
        salary_text = f"{smin}-{smax} {curr}" if smin and smax else ""
        ind = job.get("jobIndustry") or []
        ind_str = " ".join(str(i) for i in ind) if isinstance(ind, list) else str(ind)
        items.append(
            {
                "source_portal": "Jobicy",
                "external_id": jid,
                "url": str(job.get("url") or ""),
                "title": str(job.get("jobTitle") or "").strip(),
                "company": str(job.get("companyName") or "").strip(),
                "location": str(job.get("jobGeo") or "Worldwide").strip(),
                "modality": "Remoto",
                "salary_text": salary_text,
                "seniority_label": str(job.get("jobLevel") or "").strip(),
                "published_at": _format_epoch_or_iso(job.get("pubDate")),
                "raw_description": _clean_html(job.get("jobDescription") or "") or str(job.get("jobExcerpt") or ""),
                "tags_text": f"{ind_str} {job.get('jobLevel') or ''}",
            }
        )
    return items


def _fetch_remoteok(http_get: Callable[[str], Any]) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    payload = http_get("https://remoteok.com/api")
    if not isinstance(payload, list):
        return items
    for job in payload[1:65]:
        if not isinstance(job, dict):
            continue
        jid = str(job.get("id") or "")
        title = str(job.get("position") or "").strip()
        if not jid or not title:
            continue
        tags = job.get("tags") or []
        tags_str = " ".join(str(t) for t in tags) if isinstance(tags, list) else str(tags)
        smin = job.get("salary_min") or 0
        smax = job.get("salary_max") or 0
        salary_text = f"${smin} - ${smax} USD" if smin and smax else ""
        items.append(
            {
                "source_portal": "RemoteOK",
                "external_id": jid,
                "url": str(job.get("url") or ""),
                "title": title,
                "company": str(job.get("company") or "").strip(),
                "location": str(job.get("location") or "Worldwide").strip(),
                "modality": "Remoto",
                "salary_text": salary_text,
                "published_at": _format_epoch_or_iso(job.get("date")),
                "raw_description": _clean_html(job.get("description") or "") or f"{title}\nTags: {tags_str}",
                "tags_text": tags_str,
            }
        )
    return items


SOURCE_FETCHERS: dict[str, Callable[[Callable[[str], Any]], list[dict[str, str]]]] = {
    "GetOnBrd": _fetch_getonbrd,
    "Remotive": _fetch_remotive,
    "Jobicy": _fetch_jobicy,
    "RemoteOK": _fetch_remoteok,
}


def scan_radar_sources(
    conn: sqlite3.Connection,
    sources: list[str] | None = None,
    exclude_senior: bool = True,
    latam_or_worldwide_only: bool = True,
    min_score: float = 0.0,
    http_get: Callable[[str], Any] | None = None,
) -> dict[str, Any]:
    """Fetch open job boards, filter for profile fit, score locally, and upsert into radar_jobs."""
    selected = [s for s in (sources or DEFAULT_SOURCES) if s in SOURCE_FETCHERS]
    if not selected:
        selected = list(DEFAULT_SOURCES)

    fetcher_fn = http_get or _default_http_get
    source_stats: list[dict[str, Any]] = []
    total_fetched = 0
    total_kept = 0
    new_saved = 0
    updated_count = 0

    for source_name in selected:
        try:
            raw_items = SOURCE_FETCHERS[source_name](fetcher_fn)
            fetched_cnt = len(raw_items)
            total_fetched += fetched_cnt
            kept_cnt = 0
            src_new = 0

            for item in raw_items:
                title = item["title"]
                if not title:
                    continue
                if not is_relevant_job(title, item.get("tags_text", "")):
                    continue
                is_sr, seniority_label = detect_seniority(
                    title,
                    api_seniority=item.get("seniority_label", ""),
                    raw_description=item["raw_description"],
                )
                if exclude_senior and is_sr:
                    continue
                if latam_or_worldwide_only and not is_latam_or_worldwide(
                    item["location"], modality=item.get("modality", "Remoto")
                ):
                    continue

                analysis = analyze_offer(conn, title, item["raw_description"])
                if analysis.match_score < min_score:
                    continue

                kept_cnt += 1
                total_kept += 1

                existing = conn.execute(
                    "SELECT id, radar_status FROM radar_jobs WHERE source_portal = ? AND external_id = ?",
                    (item["source_portal"], item["external_id"]),
                ).fetchone()

                if existing:
                    conn.execute(
                        """
                        UPDATE radar_jobs
                        SET url = ?, title = ?, company = ?, location = ?, modality = ?,
                            salary_text = ?, english_required = ?, seniority_label = ?, published_at = ?,
                            raw_description = ?, detected_role_id = ?, match_score = ?,
                            matched_skills_json = ?, missing_skills_json = ?,
                            recommended_project_id = ?, fetched_at = datetime('now', 'localtime')
                        WHERE id = ?
                        """,
                        (
                            item["url"],
                            title,
                            item["company"],
                            item["location"],
                            item["modality"],
                            item["salary_text"],
                            analysis.english_required,
                            seniority_label,
                            item["published_at"],
                            item["raw_description"],
                            analysis.detected_role_id,
                            analysis.match_score,
                            json.dumps(analysis.matched_skills, ensure_ascii=False),
                            json.dumps(analysis.missing_skills, ensure_ascii=False),
                            analysis.recommended_project_id,
                            existing["id"],
                        ),
                    )
                    updated_count += 1
                else:
                    conn.execute(
                        """
                        INSERT INTO radar_jobs (
                            source_portal, external_id, url, title, company, location, modality,
                            salary_text, english_required, seniority_label, published_at, raw_description,
                            detected_role_id, match_score, matched_skills_json, missing_skills_json,
                            recommended_project_id
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            item["source_portal"],
                            item["external_id"],
                            item["url"],
                            title,
                            item["company"],
                            item["location"],
                            item["modality"],
                            item["salary_text"],
                            analysis.english_required,
                            seniority_label,
                            item["published_at"],
                            item["raw_description"],
                            analysis.detected_role_id,
                            analysis.match_score,
                            json.dumps(analysis.matched_skills, ensure_ascii=False),
                            json.dumps(analysis.missing_skills, ensure_ascii=False),
                            analysis.recommended_project_id,
                        ),
                    )
                    new_saved += 1
                    src_new += 1

            source_stats.append(
                {
                    "source": source_name,
                    "ok": True,
                    "fetched": fetched_cnt,
                    "matched": kept_cnt,
                    "new_saved": src_new,
                }
            )
        except Exception as exc:
            source_stats.append(
                {
                    "source": source_name,
                    "ok": False,
                    "fetched": 0,
                    "matched": 0,
                    "new_saved": 0,
                    "error": f"{type(exc).__name__}: {str(exc)[:120]}",
                }
            )

    return {
        "total_fetched": total_fetched,
        "total_matched": total_kept,
        "new_saved": new_saved,
        "updated": updated_count,
        "source_stats": source_stats,
    }


def list_radar_jobs(
    conn: sqlite3.Connection,
    status: str = "",
    portal: str = "",
    min_score: float = 0.0,
    search: str = "",
) -> list[dict[str, Any]]:
    """Return discovered radar jobs enriched with role and recommended project names."""
    clauses = ["r.match_score >= ?"]
    params: list[Any] = [min_score]

    if status:
        clauses.append("r.radar_status = ?")
        params.append(status)
    if portal:
        clauses.append("r.source_portal = ?")
        params.append(portal)
    if search.strip():
        like = f"%{search.strip()}%"
        clauses.append("(r.title LIKE ? OR r.company LIKE ? OR r.raw_description LIKE ?)")
        params.extend([like, like, like])

    where_sql = " AND ".join(clauses)
    rows = conn.execute(
        f"""
        SELECT
            r.*,
            tr.title AS detected_role,
            ap.name AS recommended_project
        FROM radar_jobs r
        LEFT JOIN target_roles tr ON tr.id = r.detected_role_id
        LEFT JOIN anchor_projects ap ON ap.id = r.recommended_project_id
        WHERE {where_sql}
        ORDER BY
            CASE r.radar_status WHEN 'Nueva' THEN 0 WHEN 'Importada' THEN 1 ELSE 2 END,
            r.match_score DESC,
            r.id DESC
        LIMIT 250
        """,
        params,
    ).fetchall()

    results: list[dict[str, Any]] = []
    for row in rows:
        d = dict(row)
        d["matched_skills"] = json.loads(d.pop("matched_skills_json", "[]") or "[]")
        d["missing_skills"] = json.loads(d.pop("missing_skills_json", "[]") or "[]")
        results.append(d)
    return results

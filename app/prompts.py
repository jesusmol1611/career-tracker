"""Hybrid-manual prompt builders and structured feedback parser (zero API tokens)."""

from __future__ import annotations

import json
import re
from typing import Any


def build_offer_prep_prompt(
    profile: dict[str, Any],
    offer: dict[str, Any],
    project: dict[str, Any] | None,
    matched_skills: list[str],
    missing_skills: list[str],
) -> str:
    """Create a ready-to-copy prompt to tailor CV bullets and cover message in an external AI chat."""
    project_block = (
        f"- Proyecto ancla sugerido: {project['name']} ({project['organization']})\n"
        f"  Stack: {project['stack_tags']}\n"
        f"  Resumen: {project['summary']}\n"
        f"  Impacto: {project['impact_highlights']}"
        if project
        else "- Sin proyecto ancla asignado aún."
    )
    return (
        "Actúa como reclutador técnico y career coach especializado en Datos, BI y Automatización.\n"
        "Ayúdame a preparar mi postulación para esta vacante sin inventar experiencia.\n\n"
        "=== MI PERFIL ===\n"
        f"- Titular: {profile.get('headline', '')}\n"
        f"- Resumen: {profile.get('summary', '')}\n"
        f"- Inglés: {profile.get('english_level', '')}\n"
        f"- Skills coincidentes detectadas: {', '.join(matched_skills) or 'Ninguna detectada'}\n"
        f"- Posibles gaps frente a la oferta: {', '.join(missing_skills) or 'Ninguno crítico'}\n"
        f"{project_block}\n\n"
        "=== VACANTE ===\n"
        f"- Puesto: {offer.get('title', '')}\n"
        f"- Empresa: {offer.get('company', '')}\n"
        f"- Portal: {offer.get('source_portal', '')} | Modalidad: {offer.get('modality', '')}\n"
        f"- Descripción:\n{offer.get('raw_description', '')[:4500]}\n\n"
        "=== ENTREGABLES QUE NECESITO ===\n"
        "1. Ajuste sugerido de 3 a 4 bullets de mi CV orientados a ATS para esta vacante.\n"
        "2. Mensaje corto (máximo 120 palabras) para enviar por LinkedIn o formulario de postulación.\n"
        "3. Cómo explicar el proyecto ancla sugerido en 60 segundos.\n"
        "4. 5 preguntas técnicas probables basadas en la descripción y cómo responder las de mis gaps con honestidad."
    )


def build_interview_eval_prompt(
    offer_title: str,
    company: str,
    round_type: str,
    language: str,
    transcript_or_notes: str,
) -> str:
    """Create a prompt that asks any external AI chat to return importable JSON feedback."""
    return (
        "Analiza la siguiente transcripción o notas de entrevista laboral y evalúa mi desempeño de forma objetiva.\n"
        "Devuelve ÚNICAMENTE un bloque JSON válido con la siguiente estructura exacta (sin texto fuera del JSON):\n\n"
        "```json\n"
        "{\n"
        '  "overall_score": 7.5,\n'
        '  "ai_summary": "Resumen ejecutivo en 3-4 líneas de cómo fue la entrevista y qué buscaba el entrevistador.",\n'
        '  "strengths": [\n'
        '    "Fortaleza concreta 1",\n'
        '    "Fortaleza concreta 2"\n'
        "  ],\n"
        '  "weaknesses": [\n'
        "    {\n"
        '      "category": "Técnico | Comunicación | STAR | Inglés | Dominio de Negocio",\n'
        '      "description": "Punto débil específico detectado y momento donde ocurrió",\n'
        '      "severity": "Alta | Media | Baja"\n'
        "    }\n"
        "  ],\n"
        '  "star_feedback": "Evaluación de claridad, estructura Situación-Tarea-Acción-Resultado y cuantificación de logros.",\n'
        '  "improvement_plan": "Plan accionable de 3 puntos para mejorar antes de la próxima entrevista."\n'
        "}\n"
        "```\n\n"
        "=== CONTEXTO DE LA ENTREVISTA ===\n"
        f"- Puesto: {offer_title}\n"
        f"- Empresa: {company}\n"
        f"- Ronda: {round_type}\n"
        f"- Idioma: {language}\n\n"
        "=== TRANSCRIPCIÓN / NOTAS ===\n"
        f"{transcript_or_notes[:9000]}"
    )


def parse_interview_feedback_payload(raw_text: str) -> dict[str, Any]:
    """Extract structured interview evaluation from pasted JSON (with optional markdown fences)."""
    cleaned = (raw_text or "").strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"(\{.*\})", cleaned, flags=re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(1)

    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError("El contenido pegado debe ser un objeto JSON.")

    score = data.get("overall_score")
    if score is not None:
        score = max(0.0, min(10.0, float(score)))

    strengths = [str(item).strip() for item in (data.get("strengths") or []) if str(item).strip()]

    raw_weaknesses = data.get("weaknesses") or []
    weaknesses: list[dict[str, str]] = []
    for item in raw_weaknesses:
        if isinstance(item, dict):
            severity = str(item.get("severity") or "Media").strip().capitalize()
            if severity not in {"Alta", "Media", "Baja"}:
                severity = "Media"
            desc = str(item.get("description") or "").strip()
            if desc:
                weaknesses.append(
                    {
                        "category": str(item.get("category") or "General").strip(),
                        "description": desc,
                        "severity": severity,
                    }
                )
        elif str(item).strip():
            weaknesses.append({"category": "General", "description": str(item).strip(), "severity": "Media"})

    return {
        "overall_score": score,
        "ai_summary": str(data.get("ai_summary") or "").strip(),
        "strengths": strengths,
        "weaknesses": weaknesses,
        "star_feedback": str(data.get("star_feedback") or "").strip(),
        "improvement_plan": str(data.get("improvement_plan") or "").strip(),
    }

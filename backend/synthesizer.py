import json
import os
import re
from pathlib import Path

import httpx
from dotenv import load_dotenv

from chunker import NoteBlock
from models import ComparisonRow, GlossaryEntry, QuizQuestion, StudySection

ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(ENV_PATH)


def get_ai_status() -> dict:
    load_dotenv(ENV_PATH, override=True)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    return {
        "ai_configured": bool(api_key),
        "model": model,
        "mode_label": "IA en la nube activa" if api_key else "Modo local fiel al texto",
    }


def set_gemini_api_key(api_key: str | None, model: str | None = None) -> dict:
    clean_key = (api_key or "").strip()
    clean_model = (model or os.getenv("GEMINI_MODEL") or "gemini-2.5-flash").strip() or "gemini-2.5-flash"

    existing_lines: list[str] = []
    if ENV_PATH.exists():
        existing_lines = ENV_PATH.read_text(encoding="utf-8").splitlines()

    filtered: list[str] = []
    for line in existing_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            filtered.append(line)
            continue
        if stripped.startswith("GEMINI_API_KEY=") or stripped.startswith("GEMINI_MODEL="):
            continue
        filtered.append(line)

    if clean_key:
        filtered.append(f"GEMINI_API_KEY={clean_key}")
    filtered.append(f"GEMINI_MODEL={clean_model}")

    ENV_PATH.write_text("\n".join(filtered).strip() + "\n", encoding="utf-8")

    if clean_key:
        os.environ["GEMINI_API_KEY"] = clean_key
    else:
        os.environ.pop("GEMINI_API_KEY", None)
    os.environ["GEMINI_MODEL"] = clean_model

    return get_ai_status()


SYSTEM_STUDY_INSTRUCTION = """Eres un tutor y redactor de guías de estudio en español.
Tu tarea es transformar apuntes y temarios en una guía de repaso clara, humana, bien estructurada y fiel al texto original.

Reglas estrictas de fiabilidad:
1. Usa ÚNICAMENTE la información que aparece en los apuntes proporcionados. No inventes datos, cifras, fechas, autores ni ejemplos que no estén respaldados por el texto. Si un ejemplo no se deduce claramente de los apuntes, deja "example" en null.
2. No omitas apartados relevantes ni aplastes matices importantes del temario.
3. Escribe en lenguaje natural de estudio, sin mencionar bloques internos, prompts, JSON ni procesos técnicos.
4. En "comparison", rellena "left_label" y "right_label" con los nombres reales de los dos elementos, apartados o conceptos comparados.
5. En "review_points", incluye lo esencial para fijar antes de un examen o repaso y señala confusiones habituales o matices delicados que surjan del propio texto.
6. En "quiz", redacta entre 3 y 5 preguntas de autoevaluación respondibles exclusivamente con la información de los apuntes, acompañadas de una respuesta clara y fiel al texto (y una pista breve si ayuda, o null).
"""

RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "title": {"type": "STRING"},
        "overview": {"type": "STRING"},
        "sections": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "heading": {"type": "STRING"},
                    "body": {"type": "STRING"},
                },
                "required": ["heading", "body"],
            },
        },
        "glossary": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "term": {"type": "STRING"},
                    "definition": {"type": "STRING"},
                    "example": {"type": "STRING", "nullable": True},
                },
                "required": ["term", "definition"],
            },
        },
        "flow": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
        },
        "comparison": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "dimension": {"type": "STRING"},
                    "left_label": {"type": "STRING"},
                    "right_label": {"type": "STRING"},
                    "left": {"type": "STRING"},
                    "right": {"type": "STRING"},
                },
                "required": ["dimension", "left_label", "right_label", "left", "right"],
            },
        },
        "review_points": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
        },
        "quiz": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "question": {"type": "STRING"},
                    "hint": {"type": "STRING", "nullable": True},
                    "answer": {"type": "STRING"},
                },
                "required": ["question", "answer"],
            },
        },
    },
    "required": [
        "title",
        "overview",
        "sections",
        "glossary",
        "flow",
        "comparison",
        "review_points",
        "quiz",
    ],
}


def _first_sentence(text: str) -> str:
    cleaned = " ".join(text.split()).strip()
    if not cleaned:
        return ""
    match = re.search(r"^(.+?[.!?])(\s|\$)", cleaned)
    return match.group(1).strip() if match else cleaned[:220].strip()


def _strip_code_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _extract_glossary_fallback(blocks: list[NoteBlock]) -> list[GlossaryEntry]:
    entries: list[GlossaryEntry] = []
    seen_terms: set[str] = set()

    pattern = re.compile(
        r"\b([A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9\-/ ]{1,36}?)\s+(?:es|son|consiste en|se define como|representa)\s+([^.;\n]{12,180})",
    )

    for block in blocks:
        for match in pattern.finditer(block.content):
            term = match.group(1).strip()
            definition = match.group(2).strip()
            key = term.lower()
            if key in seen_terms or len(term.split()) > 5:
                continue
            seen_terms.add(key)
            entries.append(
                GlossaryEntry(
                    term=term,
                    definition=definition,
                    example=None,
                )
            )
            if len(entries) >= 8:
                return entries

    if not entries and blocks:
        entries.append(
            GlossaryEntry(
                term=blocks[0].heading,
                definition=_first_sentence(blocks[0].content)
                or "Concepto presente en el bloque inicial del temario.",
                example=None,
            )
        )

    return entries


def _build_fallback_quiz(sections: list[StudySection], glossary: list[GlossaryEntry]) -> list[QuizQuestion]:
    questions: list[QuizQuestion] = []
    for sec in sections[:3]:
        questions.append(
            QuizQuestion(
                question=f"¿Qué idea central recoge el apartado «{sec.heading}»?",
                hint=f"Revisa la lectura de «{sec.heading}».",
                answer=sec.body,
            )
        )
    for item in glossary[:2]:
        if len(questions) >= 4:
            break
        questions.append(
            QuizQuestion(
                question=f"Según los apuntes, ¿qué es «{item.term}»?",
                hint="Consulta el glosario de conceptos clave.",
                answer=item.definition,
            )
        )
    return questions


def _synthesize_fallback(title: str | None, blocks: list[NoteBlock]) -> dict:
    resolved_title = (title or "").strip() or (
        blocks[0].heading if blocks else "Guía de estudio"
    )

    sections: list[StudySection] = []
    for block in blocks:
        lead = _first_sentence(block.content)
        body = lead if lead else block.content[:280].strip()
        if block.previous_context and block.index > 0:
            body = f"{body} (En continuidad con el apartado anterior.)"
        sections.append(StudySection(heading=block.heading, body=body))

    first_leads = [_first_sentence(b.content) for b in blocks[:2] if _first_sentence(b.content)]
    overview = (
        " ".join(first_leads)
        if first_leads
        else "Guía organizada a partir del contenido introducido, respetando el orden y los términos del material original."
    )

    glossary = _extract_glossary_fallback(blocks)
    flow = [b.heading[:28] for b in blocks[:5]] if blocks else ["Lectura", "Repaso"]

    comparison: list[ComparisonRow] = []
    if len(blocks) >= 2:
        left_h = blocks[0].heading[:36]
        right_h = blocks[1].heading[:36]
        comparison.append(
            ComparisonRow(
                dimension="Idea principal",
                left_label=left_h,
                right_label=right_h,
                left=_first_sentence(blocks[0].content)[:140],
                right=_first_sentence(blocks[1].content)[:140],
            )
        )
        comparison.append(
            ComparisonRow(
                dimension="Extensión del bloque",
                left_label=left_h,
                right_label=right_h,
                left=f"{len(blocks[0].content.split())} palabras",
                right=f"{len(blocks[1].content.split())} palabras",
            )
        )
    elif len(blocks) == 1:
        only_h = blocks[0].heading[:36]
        comparison.append(
            ComparisonRow(
                dimension="Síntesis inicial",
                left_label=only_h,
                right_label="Punto de repaso",
                left=_first_sentence(blocks[0].content)[:140],
                right="Revisa este apartado antes de avanzar.",
            )
        )

    review_points: list[str] = [
        f"Repasa los {len(blocks)} {'bloque' if len(blocks) == 1 else 'bloques'} extraídos y comprueba cómo enlazan entre sí.",
    ]
    for sec in sections[:3]:
        review_points.append(f"{sec.heading}: {sec.body}")

    quiz = _build_fallback_quiz(sections, glossary)

    return {
        "title": resolved_title,
        "source_label": f"Guía fiel al texto · {len(blocks)} {'bloque' if len(blocks) == 1 else 'bloques'}",
        "blocks_count": len(blocks),
        "overview": overview,
        "sections": [s.model_dump() for s in sections],
        "glossary": [g.model_dump() for g in glossary],
        "flow": flow,
        "comparison": [c.model_dump() for c in comparison],
        "review_points": review_points,
        "quiz": [q.model_dump() for q in quiz],
    }


def _build_study_prompt(title: str | None, blocks: list[NoteBlock]) -> str:
    formatted_blocks: list[str] = []
    for block in blocks:
        ctx_line = f"Hilo previo: {block.previous_context}\n" if block.previous_context else ""
        formatted_blocks.append(
            f"[Parte {block.index + 1} — {block.heading}]\n{ctx_line}Texto:\n{block.content}"
        )

    joined_notes = "\n\n".join(formatted_blocks)
    title_text = (title or "").strip() or "Propón un título claro y fiel al temario"

    return f"""Título indicado: {title_text}

Elabora una guía de estudio completa a partir de este material:

{joined_notes}
"""


def _sanitize_ai_guide(parsed: dict, title: str | None, blocks: list[NoteBlock]) -> dict | None:
    if not isinstance(parsed, dict):
        return None

    overview = str(parsed.get("overview") or "").strip()
    raw_sections = parsed.get("sections") or []

    sections: list[StudySection] = []
    for s in raw_sections:
        if not isinstance(s, dict):
            continue
        heading = str(s.get("heading") or "").strip()
        body = str(s.get("body") or "").strip()
        if heading and body:
            sections.append(StudySection(heading=heading, body=body))

    if not overview or not sections:
        return None

    glossary: list[GlossaryEntry] = []
    for g in (parsed.get("glossary") or []):
        if not isinstance(g, dict):
            continue
        term = str(g.get("term") or "").strip()
        definition = str(g.get("definition") or "").strip()
        raw_example = g.get("example")
        example = str(raw_example).strip() if isinstance(raw_example, str) and raw_example.strip() else None
        if term and definition:
            glossary.append(GlossaryEntry(term=term, definition=definition, example=example))

    fallback_left = blocks[0].heading[:36] if blocks else "Elemento A"
    fallback_right = blocks[1].heading[:36] if len(blocks) >= 2 else "Elemento B"

    comparison: list[ComparisonRow] = []
    for c in (parsed.get("comparison") or []):
        if not isinstance(c, dict):
            continue
        dimension = str(c.get("dimension") or "").strip()
        left = str(c.get("left") or "").strip()
        right = str(c.get("right") or "").strip()
        left_label = str(c.get("left_label") or fallback_left).strip() or fallback_left
        right_label = str(c.get("right_label") or fallback_right).strip() or fallback_right
        if dimension and left and right:
            comparison.append(
                ComparisonRow(
                    dimension=dimension,
                    left_label=left_label,
                    right_label=right_label,
                    left=left,
                    right=right,
                )
            )

    flow = [
        str(item).strip()
        for item in (parsed.get("flow") or [])
        if isinstance(item, str) and item.strip()
    ]
    review_points = [
        str(pt).strip()
        for pt in (parsed.get("review_points") or [])
        if isinstance(pt, str) and pt.strip()
    ]

    quiz: list[QuizQuestion] = []
    for item in (parsed.get("quiz") or []):
        if not isinstance(item, dict):
            continue
        question = str(item.get("question") or "").strip()
        answer = str(item.get("answer") or "").strip()
        raw_hint = item.get("hint")
        hint = str(raw_hint).strip() if isinstance(raw_hint, str) and raw_hint.strip() else None
        if question and answer:
            quiz.append(QuizQuestion(question=question, hint=hint, answer=answer))

    resolved_title = (
        (title or "").strip()
        or str(parsed.get("title") or "").strip()
        or (blocks[0].heading if blocks else "Guía de estudio")
    )

    return {
        "title": resolved_title,
        "source_label": f"Guía redactada con IA · {len(blocks)} {'bloque' if len(blocks) == 1 else 'bloques'}",
        "blocks_count": len(blocks),
        "overview": overview,
        "sections": [sec.model_dump() for sec in sections],
        "glossary": [item.model_dump() for item in glossary],
        "flow": flow or [b.heading[:28] for b in blocks[:5]],
        "comparison": [row.model_dump() for row in comparison],
        "review_points": review_points or [f"Repasa: {sec.heading}" for sec in sections[:3]],
        "quiz": quiz or _build_fallback_quiz(sections, glossary),
    }


def _call_gemini(title: str | None, blocks: list[NoteBlock]) -> dict | None:
    load_dotenv(ENV_PATH, override=True)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    request_body = {
        "systemInstruction": {
            "parts": [{"text": SYSTEM_STUDY_INSTRUCTION}],
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": _build_study_prompt(title, blocks)}],
            }
        ],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
            "responseSchema": RESPONSE_SCHEMA,
        },
    }

    try:
        with httpx.Client(timeout=60.0) as client:
            response = client.post(endpoint, params={"key": api_key}, json=request_body)
            response.raise_for_status()
            payload = response.json()

        candidates = payload.get("candidates") or []
        parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
        raw_text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
        if not raw_text:
            return None

        cleaned_json = _strip_code_fences(raw_text)
        parsed = json.loads(cleaned_json)
        return _sanitize_ai_guide(parsed, title, blocks)
    except Exception:
        return None


def synthesize_study_guide(title: str | None, blocks: list[NoteBlock]) -> dict:
    """Genera la guía de estudio con IA si hay clave configurada; si no, usa el respaldo fiel al texto."""
    ai_guide = _call_gemini(title, blocks)
    if ai_guide is not None:
        return ai_guide
    return _synthesize_fallback(title, blocks)


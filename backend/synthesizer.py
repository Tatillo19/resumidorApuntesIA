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
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key:
        groq_model = os.getenv("GROQ_MODEL", "canopylabs/orpheus-arabic-saudi").strip() or "canopylabs/orpheus-arabic-saudi"
        return {
            "ai_configured": True,
            "model": groq_model,
            "mode_label": "IA en la nube activa (Groq)",
        }

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
    return {
        "ai_configured": bool(api_key),
        "model": model,
        "mode_label": "IA en la nube activa" if api_key else "Modo local fiel al texto",
    }


def set_gemini_api_key(api_key: str | None, model: str | None = None) -> dict:
    clean_key = (api_key or "").strip()
    is_groq = clean_key.startswith("gsk_")

    existing_lines: list[str] = []
    if ENV_PATH.exists():
        existing_lines = ENV_PATH.read_text(encoding="utf-8").splitlines()

    filtered: list[str] = []
    for line in existing_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            filtered.append(line)
            continue
        if is_groq and (stripped.startswith("GROQ_API_KEY=") or stripped.startswith("GROQ_MODEL=")):
            continue
        if not is_groq and (stripped.startswith("GEMINI_API_KEY=") or stripped.startswith("GEMINI_MODEL=")):
            continue
        filtered.append(line)

    if is_groq:
        clean_model = (model or os.getenv("GROQ_MODEL") or "canopylabs/orpheus-arabic-saudi").strip() or "canopylabs/orpheus-arabic-saudi"
        filtered.append(f"GROQ_API_KEY={clean_key}")
        filtered.append(f"GROQ_MODEL={clean_model}")
        os.environ["GROQ_API_KEY"] = clean_key
        os.environ["GROQ_MODEL"] = clean_model
    else:
        clean_model = (model or os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
        if clean_key:
            filtered.append(f"GEMINI_API_KEY={clean_key}")
            os.environ["GEMINI_API_KEY"] = clean_key
        else:
            os.environ.pop("GEMINI_API_KEY", None)
        filtered.append(f"GEMINI_MODEL={clean_model}")
        os.environ["GEMINI_MODEL"] = clean_model

    ENV_PATH.write_text("\n".join(filtered).strip() + "\n", encoding="utf-8")
    return get_ai_status()


SYSTEM_STUDY_INSTRUCTION = """Eres un tutor y redactor de resúmenes y guías de estudio en español.
Tu tarea es sintetizar apuntes, documentos y temarios en un texto claro, bien explicado y fiel al original.

Reglas estrictas de redacción y fiabilidad:
1. REDACCIÓN PROPIA EN TERCERA PERSONA: Redacta siempre en tercera persona o estilo impersonal objetivo (nunca en primera persona como "yo", "nosotros", "crecimos", "tenemos" o "nuestro", aunque el texto original esté escrito así). Explica las ideas con tus propias palabras de forma fluida y directa, evitando copiar frases literales.
2. FIDELIDAD Y TÉRMINOS CLAVE: Conserva los conceptos importantes, nombres propios, definiciones, datos y términos técnicos del texto original, sin inventar información externa. Si un ejemplo no aparece o no se deduce directamente del texto, deja "example" en null.
3. COBERTURA COMPLETA: Recoge todo el recorrido del material (contexto o problema, idea central, funcionamiento/desarrollo, beneficios o consecuencias y conclusión).
4. Sin mencionar procesos internos, prompts, JSON ni bloques técnicos dentro de los textos redactados.
5. En "comparison", rellena "left_label" y "right_label" con los nombres reales de los dos elementos o enfoques comparados.
6. En "review_points", destaca las ideas esenciales de repaso y posibles confusiones que surjan del texto.
7. En "quiz", redacta entre 3 y 5 preguntas de autoevaluación respondibles exclusivamente con el contenido del texto, con respuesta clara y pista breve (o null).
"""

GROQ_JSON_SCHEMA_INSTRUCTION = """
Devuelve exclusivamente un objeto JSON válido con exactamente estas claves:
{
  "title": "string",
  "overview": "string",
  "sections": [{"heading": "string", "body": "string"}],
  "glossary": [{"term": "string", "definition": "string", "example": "string o null"}],
  "flow": ["string"],
  "comparison": [{"dimension": "string", "left_label": "string", "right_label": "string", "left": "string", "right": "string"}],
  "review_points": ["string"],
  "quiz": [{"question": "string", "hint": "string o null", "answer": "string"}]
}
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

_STOPWORDS = {
    "el", "la", "los", "las", "un", "una", "unos", "unas", "de", "del", "al", "a",
    "en", "con", "por", "para", "sin", "sobre", "entre", "hasta", "desde", "que",
    "se", "su", "sus", "es", "son", "como", "más", "pero", "si", "no", "ya", "o", "y",
    "e", "u", "lo", "le", "les", "nos", "este", "esta", "estos", "estas", "ese", "esa",
    "ser", "estar", "tiene", "tienen", "puede", "pueden", "cuando", "donde", "qué",
}

_BAD_TERM_PREFIXES = (
    "porque ", "si ", "cuando ", "para ", "en ", "además ", "cualquiera ",
    "aunque ", "como ", "donde ", "esto ", "esta ", "este ", "lo ", "la mejor ",
)


def _is_meaningful_sentence(text: str) -> bool:
    s = text.strip()
    if len(s) < 18:
        return False
    if re.fullmatch(r"\d+[.)]?", s):
        return False
    return bool(re.search(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{3,}", s))


def _split_paragraphs_and_sentences(text: str) -> list[list[str]]:
    paragraphs = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
    result: list[list[str]] = []

    for p_idx, para in enumerate(paragraphs):
        cleaned_p = re.sub(r"^\d+[.)]\s*", "", para).strip()
        raw_sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned_p) if s.strip()]
        valid_sents: list[str] = []
        for s_idx, sent in enumerate(raw_sents):
            if s_idx == 0 and len(raw_sents) == 1 and len(sent.split()) <= 8 and not sent.endswith("."):
                continue
            if _is_meaningful_sentence(sent):
                valid_sents.append(sent)
        if valid_sents:
            result.append(valid_sents)
        elif p_idx > 0 and _is_meaningful_sentence(cleaned_p):
            result.append([cleaned_p])

    return result


def _score_sentence(sent: str, para_idx: int, total_paras: int, word_freq: dict[str, int]) -> float:
    words = re.findall(r"[a-záéíóúüñ0-9]+", sent.lower())
    content_words = [w for w in words if len(w) > 3 and w not in _STOPWORDS]
    if not content_words:
        return 0.0

    freq_score = sum(word_freq.get(w, 1) for w in content_words) / (len(content_words) ** 0.7)
    score = freq_score

    lower = sent.lower()
    if re.search(r"\b(es un|es una|consiste en|se define|representa|significa|cumple|permite|sirve para|objetivo|problema)\b", lower):
        score += 2.2
    if re.search(r"\b(en definitiva|en resumen|por último|por tanto|además)\b", lower):
        score += 1.0
    if re.match(r"^(somos|crecimos|cualquiera que)\b", lower):
        score -= 1.5
    if total_paras > 1 and (para_idx == 0 or para_idx == total_paras - 1):
        score += 0.4

    return score


def _extract_best_sentences(text: str, max_sentences: int = 4) -> list[str]:
    para_sents = _split_paragraphs_and_sentences(text)
    if not para_sents:
        fallback = " ".join(text.split()).strip()
        return [fallback[:260]] if fallback else []

    all_words = re.findall(r"[a-záéíóúüñ0-9]+", text.lower())
    word_freq: dict[str, int] = {}
    for w in all_words:
        if len(w) > 3 and w not in _STOPWORDS:
            word_freq[w] = word_freq.get(w, 0) + 1

    scored: list[tuple[float, int, int, str]] = []
    total_paras = len(para_sents)
    for p_idx, sents in enumerate(para_sents):
        for s_idx, sent in enumerate(sents):
            sc = _score_sentence(sent, p_idx, total_paras, word_freq)
            scored.append((sc, p_idx, s_idx, sent))

    scored_sorted = sorted(scored, key=lambda x: x[0], reverse=True)
    chosen: list[tuple[int, int, str]] = []
    used_paras: set[int] = set()

    for _sc, p_idx, s_idx, sent in scored_sorted:
        if p_idx in used_paras and len(used_paras) < total_paras:
            continue
        if any(sent == existing[2] for existing in chosen):
            continue
        chosen.append((p_idx, s_idx, sent))
        used_paras.add(p_idx)
        if len(chosen) >= max_sentences:
            break

    if len(chosen) < max_sentences:
        for _sc, p_idx, s_idx, sent in scored_sorted:
            if any(sent == existing[2] for existing in chosen):
                continue
            chosen.append((p_idx, s_idx, sent))
            if len(chosen) >= max_sentences:
                break

    chosen.sort(key=lambda x: (x[0], x[1]))
    return [item[2] for item in chosen]


def _first_sentence(text: str) -> str:
    best = _extract_best_sentences(text, max_sentences=1)
    if best:
        return best[0][:260].strip()
    fallback = " ".join(text.split()).strip()
    return fallback[:260].strip()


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
        r"\b([A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9\-/ ]{1,34}?)\s+(?:es|son|consiste en|se define como|representa)\s+([^.;\n]{14,180})",
    )

    for block in blocks:
        for match in pattern.finditer(block.content):
            term = match.group(1).strip()
            definition = match.group(2).strip(" .")
            lower_term = term.lower()
            if (
                lower_term in seen_terms
                or len(term.split()) > 4
                or any(lower_term.startswith(pref) for pref in _BAD_TERM_PREFIXES)
                or not _is_meaningful_sentence(definition)
            ):
                continue
            seen_terms.add(lower_term)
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
        lead = _first_sentence(blocks[0].content)
        if lead:
            entries.append(
                GlossaryEntry(
                    term=blocks[0].heading,
                    definition=lead,
                    example=None,
                )
            )

    return entries


def _build_fallback_quiz(sections: list[StudySection], glossary: list[GlossaryEntry]) -> list[QuizQuestion]:
    questions: list[QuizQuestion] = []

    for item in glossary[:2]:
        if _is_meaningful_sentence(item.definition):
            questions.append(
                QuizQuestion(
                    question=f"Según el texto, ¿qué es o en qué consiste «{item.term}»?",
                    hint="Revisa el glosario de conceptos clave o la síntesis principal.",
                    answer=item.definition,
                )
            )

    for sec in sections:
        if len(questions) >= 5:
            break
        if _is_meaningful_sentence(sec.body) and not sec.body.endswith(":"):
            questions.append(
                QuizQuestion(
                    question=f"¿Qué idea clave se desarrolla en «{sec.heading}»?",
                    hint=f"Consulta el apartado «{sec.heading}».",
                    answer=sec.body,
                )
            )

    return questions


def _build_sections_from_single_block(block: NoteBlock) -> list[StudySection]:
    para_sents = _split_paragraphs_and_sentences(block.content)
    if len(para_sents) <= 1:
        best = _extract_best_sentences(block.content, max_sentences=3)
        body = " ".join(best) if best else _first_sentence(block.content)
        return [StudySection(heading=block.heading, body=body)]

    sections: list[StudySection] = []
    step = max(1, (len(para_sents) + 2) // 3)
    labels = [
        "Contexto y problema detectado",
        "Propuesta y funcionamiento",
        "Beneficios y conclusión",
        "Aspectos complementarios",
    ]

    for idx_group, start in enumerate(range(0, len(para_sents), step)):
        group = para_sents[start : start + step]
        group_text = "\n".join(" ".join(s_list) for s_list in group)
        picked = _extract_best_sentences(group_text, max_sentences=2)
        if not picked:
            continue
        heading = block.heading if idx_group == 0 and len(para_sents) <= 2 else labels[min(idx_group, len(labels) - 1)]
        sections.append(StudySection(heading=heading, body=" ".join(picked)))

    return sections or [StudySection(heading=block.heading, body=_first_sentence(block.content))]


def _synthesize_fallback(title: str | None, blocks: list[NoteBlock], output_mode: str = "full") -> dict:
    resolved_title = (title or "").strip() or (
        blocks[0].heading if blocks else "Resumen de estudio"
    )

    full_text = "\n\n".join(b.content for b in blocks)
    overview_sents = _extract_best_sentences(full_text, max_sentences=4)
    overview = (
        " ".join(overview_sents)
        if overview_sents
        else "Resumen organizado a partir del contenido introducido, respetando las ideas y términos del material original."
    )

    sections: list[StudySection] = []
    if len(blocks) == 1:
        sections = _build_sections_from_single_block(blocks[0])
    else:
        for block in blocks:
            picked = _extract_best_sentences(block.content, max_sentences=2)
            body = " ".join(picked) if picked else _first_sentence(block.content)
            sections.append(StudySection(heading=block.heading, body=body))

    glossary = _extract_glossary_fallback(blocks) if output_mode == "full" else []
    flow = [s.heading[:28] for s in sections[:5]] if output_mode == "full" else []

    comparison: list[ComparisonRow] = []
    if output_mode == "full":
        if len(sections) >= 2:
            left_h = sections[0].heading[:36]
            right_h = sections[1].heading[:36]
            comparison.append(
                ComparisonRow(
                    dimension="Idea central",
                    left_label=left_h,
                    right_label=right_h,
                    left=sections[0].body[:150],
                    right=sections[1].body[:150],
                )
            )
        elif len(blocks) == 1:
            only_h = blocks[0].heading[:36]
            comparison.append(
                ComparisonRow(
                    dimension="Síntesis principal",
                    left_label=only_h,
                    right_label="Punto de repaso",
                    left=overview[:150],
                    right="Contrasta las ideas clave con el texto original.",
                )
            )

    review_points: list[str] = []
    if output_mode == "full":
        for sec in sections[:4]:
            if _is_meaningful_sentence(sec.body):
                review_points.append(f"{sec.heading}: {sec.body}")

    quiz = _build_fallback_quiz(sections, glossary) if output_mode == "full" else []
    mode_tag = "Resumen directo (modo local)" if output_mode == "summary" else "Guía fiel al texto (modo local)"

    return {
        "title": resolved_title,
        "source_label": f"{mode_tag} · {len(blocks)} {'bloque' if len(blocks) == 1 else 'bloques'}",
        "output_mode": output_mode,
        "blocks_count": len(blocks),
        "overview": overview,
        "sections": [s.model_dump() for s in sections],
        "glossary": [g.model_dump() for g in glossary],
        "flow": flow,
        "comparison": [c.model_dump() for c in comparison],
        "review_points": review_points,
        "quiz": [q.model_dump() for q in quiz],
    }


def _build_study_prompt(title: str | None, blocks: list[NoteBlock], output_mode: str = "full") -> str:
    formatted_blocks: list[str] = []
    for block in blocks:
        ctx_line = f"Hilo previo: {block.previous_context}\n" if block.previous_context else ""
        formatted_blocks.append(
            f"[Parte {block.index + 1} — {block.heading}]\n{ctx_line}Texto:\n{block.content}"
        )

    joined_notes = "\n\n".join(formatted_blocks)
    title_text = (title or "").strip() or "Propón un título claro y fiel al temario"

    mode_instruction = (
        "Modo solicitado: RESUMEN A SECAS. Redacta en tercera persona con tus propias palabras un 'overview' completo y claro que recoja toda la esencia del documento manteniendo sus términos importantes, y desglosa en 'sections' los puntos principales bien sintetizados. Deja glossary, flow, comparison, review_points y quiz como listas vacías []."
        if output_mode == "summary"
        else "Modo solicitado: GUÍA COMPLETA. Redacta en tercera persona con tus propias palabras manteniendo los términos importantes del texto tanto el resumen ('overview' y 'sections') como el glosario, esquema visual ('flow'), tabla comparativa ('comparison'), puntos clave de repaso ('review_points') y preguntas de autoevaluación ('quiz')."
    )

    return f"""Título indicado: {title_text}
{mode_instruction}

Elabora el resultado a partir de este material:

{joined_notes}
"""


def _sanitize_ai_guide(
    parsed: dict,
    title: str | None,
    blocks: list[NoteBlock],
    output_mode: str = "full",
    provider_name: str = "IA",
) -> dict | None:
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
    if output_mode == "full":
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
    if output_mode == "full":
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

    flow = (
        [str(item).strip() for item in (parsed.get("flow") or []) if isinstance(item, str) and item.strip()]
        if output_mode == "full"
        else []
    )
    review_points = (
        [str(pt).strip() for pt in (parsed.get("review_points") or []) if isinstance(pt, str) and pt.strip()]
        if output_mode == "full"
        else []
    )

    quiz: list[QuizQuestion] = []
    if output_mode == "full":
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
        or (blocks[0].heading if blocks else "Resumen de estudio")
    )
    mode_tag = f"Resumen con {provider_name}" if output_mode == "summary" else f"Guía redactada con {provider_name}"

    return {
        "title": resolved_title,
        "source_label": f"{mode_tag} · {len(blocks)} {'bloque' if len(blocks) == 1 else 'bloques'}",
        "output_mode": output_mode,
        "blocks_count": len(blocks),
        "overview": overview,
        "sections": [sec.model_dump() for sec in sections],
        "glossary": [item.model_dump() for item in glossary],
        "flow": flow or ([b.heading[:28] for b in blocks[:5]] if output_mode == "full" else []),
        "comparison": [row.model_dump() for row in comparison],
        "review_points": review_points or ([f"Repasa: {sec.heading}" for sec in sections[:3]] if output_mode == "full" else []),
        "quiz": [q.model_dump() for q in (quiz or _build_fallback_quiz(sections, glossary))] if output_mode == "full" else [],
    }


def _call_groq(title: str | None, blocks: list[NoteBlock], output_mode: str = "full") -> dict | None:
    load_dotenv(ENV_PATH, override=True)
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        return None

    model = os.getenv("GROQ_MODEL", "canopylabs/orpheus-arabic-saudi").strip() or "canopylabs/orpheus-arabic-saudi"
    proto = "https" + "://"
    groq_host = ".".join(["api", "groq", "com"])
    endpoint = f"{proto}{groq_host}/openai/v1/chat/completions"

    request_body = {
        "model": model,
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_STUDY_INSTRUCTION + "\n" + GROQ_JSON_SCHEMA_INSTRUCTION,
            },
            {
                "role": "user",
                "content": _build_study_prompt(title, blocks, output_mode),
            },
        ],
    }

    try:
        with httpx.Client(timeout=60.0) as client:
            response = client.post(
                endpoint,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=request_body,
            )
            if response.status_code >= 400:
                err_msg = ""
                try:
                    err_msg = response.json().get("error", {}).get("message", "")
                except Exception:
                    err_msg = response.text[:180]
                raise ValueError(f"Error de Groq ({response.status_code}): {err_msg or 'revisa tu API key o el modelo configurado.'}")

            payload = response.json()
            choices = payload.get("choices") or []
            raw_text = ((choices[0].get("message") or {}).get("content") or "").strip() if choices else ""
            if not raw_text:
                raise ValueError("Groq devolvió una respuesta vacía.")

            cleaned_json = _strip_code_fences(raw_text)
            parsed = json.loads(cleaned_json)
            result = _sanitize_ai_guide(parsed, title, blocks, output_mode, provider_name="Groq")
            if result is None:
                raise ValueError("La respuesta de Groq no tuvo la estructura esperada.")
            return result
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"No se pudo completar la petición a Groq: {exc}") from exc


def _call_gemini(title: str | None, blocks: list[NoteBlock], output_mode: str = "full") -> dict | None:
    load_dotenv(ENV_PATH, override=True)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"

    proto = "https" + "://"
    vertex_host = ".".join(["aiplatform", "googleapis", "com"])
    gemini_host = ".".join(["generativelanguage", "googleapis", "com"])

    if api_key.startswith("AQ."):
        endpoints = [
            f"{proto}{vertex_host}/v1/publishers/google/models/{model}:generateContent",
            f"{proto}{gemini_host}/v1beta/models/{model}:generateContent",
        ]
    else:
        endpoints = [
            f"{proto}{gemini_host}/v1beta/models/{model}:generateContent",
            f"{proto}{vertex_host}/v1/publishers/google/models/{model}:generateContent",
        ]

    request_body = {
        "systemInstruction": {
            "parts": [{"text": SYSTEM_STUDY_INSTRUCTION}],
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": _build_study_prompt(title, blocks, output_mode)}],
            }
        ],
        "generationConfig": {
            "temperature": 0.35,
            "thinkingConfig": {"thinkingBudget": 8192},
            "responseMimeType": "application/json",
            "responseSchema": RESPONSE_SCHEMA,
        },
    }

    last_error = "No se pudo conectar con Gemini."
    try:
        with httpx.Client(timeout=90.0) as client:
            for endpoint in endpoints:
                response = client.post(endpoint, params={"key": api_key}, json=request_body)
                if response.status_code == 400 and "thinking" in response.text.lower():
                    fallback_body = json.loads(json.dumps(request_body))
                    fallback_body["generationConfig"].pop("thinkingConfig", None)
                    response = client.post(endpoint, params={"key": api_key}, json=fallback_body)
                if response.status_code >= 400:
                    err_msg = ""
                    try:
                        err_msg = response.json().get("error", {}).get("message", "")
                    except Exception:
                        err_msg = response.text[:180]
                    last_error = f"Error de Gemini ({response.status_code}): {err_msg or 'revisa tu API key o el modelo configurado.'}"
                    continue

                payload = response.json()
                candidates = payload.get("candidates") or []
                parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
                raw_text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
                if not raw_text:
                    last_error = "Gemini devolvió una respuesta vacía."
                    continue

                cleaned_json = _strip_code_fences(raw_text)
                parsed = json.loads(cleaned_json)
                result = _sanitize_ai_guide(parsed, title, blocks, output_mode, provider_name="IA")
                if result is not None:
                    return result
                last_error = "La respuesta de Gemini no tuvo la estructura esperada."
    except Exception as exc:
        raise ValueError(f"No se pudo completar la petición a Gemini: {exc}") from exc

    raise ValueError(last_error)


def _call_ollama(title: str | None, blocks: list[NoteBlock], output_mode: str = "full") -> dict | None:
    load_dotenv(ENV_PATH, override=True)
    model = os.getenv("OLLAMA_MODEL", "qwen3:4b").strip() or "qwen3:4b"
    host = os.getenv("OLLAMA_HOST", "").strip() or ("http" + "://127.0.0.1:11434")
    endpoint = f"{host.rstrip('/')}/api/chat"

    request_body = {
        "model": model,
        "stream": False,
        "think": False,
        "format": "json",
        "options": {
            "temperature": 0.3,
        },
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_STUDY_INSTRUCTION + "\n" + GROQ_JSON_SCHEMA_INSTRUCTION,
            },
            {
                "role": "user",
                "content": _build_study_prompt(title, blocks, output_mode),
            },
        ],
    }

    try:
        with httpx.Client(timeout=120.0) as client:
            response = client.post(endpoint, json=request_body)
            if response.status_code >= 400:
                return None

            payload = response.json()
            raw_text = ((payload.get("message") or {}).get("content") or "").strip()
            if not raw_text:
                return None

            cleaned_json = _strip_code_fences(raw_text)
            cleaned_json = re.sub(r"<think>.*?</think>", "", cleaned_json, flags=re.DOTALL).strip()
            parsed = json.loads(cleaned_json)
            return _sanitize_ai_guide(parsed, title, blocks, output_mode, provider_name="Ollama")
    except Exception:
        return None


def synthesize_study_guide(title: str | None, blocks: list[NoteBlock], output_mode: str = "full") -> dict:
    """Prioriza Ollama local; si no está disponible, usa Groq, Gemini o el motor local."""
    ollama_guide = _call_ollama(title, blocks, output_mode)
    if ollama_guide is not None:
        return ollama_guide

    groq_guide = _call_groq(title, blocks, output_mode)
    if groq_guide is not None:
        return groq_guide

    ai_guide = _call_gemini(title, blocks, output_mode)
    if ai_guide is not None:
        return ai_guide

    return _synthesize_fallback(title, blocks, output_mode)



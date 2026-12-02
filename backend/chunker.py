import re
from dataclasses import dataclass


@dataclass
class NoteBlock:
    index: int
    heading: str
    content: str
    previous_context: str


_SECTION_HEADING_RE = re.compile(
    r"^(?:(?:\d{1,2}[.)]\s+)|(?:tema|bloque|apartado|cap[íi]tulo|secci[óo]n)\s+\d+[:.)-]?\s+)(.+)\$",
    re.IGNORECASE,
)


def _looks_like_section_start(line: str, current_len: int) -> bool:
    stripped = line.strip()
    if current_len < 120 or len(stripped) < 4 or len(stripped) > 110:
        return False
    if _SECTION_HEADING_RE.match(stripped):
        return True
    return False


def split_notes_with_context(raw_notes: str, max_chars: int = 4000) -> list[NoteBlock]:
    """Divide apuntes en bloques conservando una breve referencia del bloque previo."""
    normalized = raw_notes.replace("\r\n", "\n").strip()
    if not normalized:
        return []

    raw_paragraphs = [p.strip() for p in re.split(r"\n\s*\n", normalized) if p.strip()]
    expanded_units: list[str] = []

    for para in raw_paragraphs:
        lines = [ln.strip() for ln in para.splitlines() if ln.strip()]
        if len(lines) <= 1:
            expanded_units.append(para)
            continue

        current_lines: list[str] = []
        current_chars = 0
        for ln in lines:
            if current_lines and _looks_like_section_start(ln, current_chars):
                expanded_units.append("\n".join(current_lines).strip())
                current_lines = [ln]
                current_chars = len(ln)
            else:
                current_lines.append(ln)
                current_chars += len(ln) + 1

        if current_lines:
            expanded_units.append("\n".join(current_lines).strip())

    merged: list[str] = []
    for unit in expanded_units:
        if merged and len(merged[-1]) + len(unit) + 2 <= max_chars:
            merged[-1] = f"{merged[-1]}\n\n{unit}"
        else:
            merged.append(unit)

    blocks: list[NoteBlock] = []
    previous_snippet = ""

    for idx, chunk in enumerate(merged):
        first_line = chunk.splitlines()[0].strip()
        clean_heading = re.sub(r"^[#\-*\d.):\s]+", "", first_line).strip(" -–—:")
        heading = (
            clean_heading[:72]
            if 2 <= len(clean_heading) <= 72
            else f"Apartado {idx + 1}"
        )

        blocks.append(
            NoteBlock(
                index=idx,
                heading=heading,
                content=chunk,
                previous_context=previous_snippet,
            )
        )

        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", chunk) if len(s.strip()) > 6]
        tail = sentences[-1] if sentences else chunk
        previous_snippet = tail[:180]

    return blocks


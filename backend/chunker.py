import re
from dataclasses import dataclass


@dataclass
class NoteBlock:
    index: int
    heading: str
    content: str
    previous_context: str


def split_notes_with_context(raw_notes: str, max_chars: int = 1600) -> list[NoteBlock]:
    """Divide apuntes extensos en bloques conservando una breve referencia del bloque previo."""
    normalized = raw_notes.replace("\r\n", "\n").strip()
    if not normalized:
        return []

    raw_paragraphs = [p.strip() for p in re.split(r"\n\s*\n", normalized) if p.strip()]
    merged: list[str] = []

    for para in raw_paragraphs:
        if merged and len(merged[-1]) + len(para) + 2 <= max_chars:
            merged[-1] = f"{merged[-1]}\n\n{para}"
        else:
            merged.append(para)

    blocks: list[NoteBlock] = []
    previous_snippet = ""

    for idx, chunk in enumerate(merged):
        first_line = chunk.splitlines()[0].strip()
        clean_heading = re.sub(r"^[#\-*\d.)\s]+", "", first_line).strip()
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

        # Conserva una síntesis corta del cierre del bloque anterior sin alterar el texto
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", chunk) if s.strip()]
        tail = sentences[-1] if sentences else chunk
        previous_snippet = tail[:180]

    return blocks

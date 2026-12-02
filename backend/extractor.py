import io
import re
from pathlib import Path

from docx import Document
from pypdf import PdfReader

MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB


def _clean_extracted_text(text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"[ \t]+\n", "\n", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def extract_text_from_upload(filename: str, content_bytes: bytes) -> tuple[str, str]:
    """Devuelve (texto_limpio, titulo_sugerido) o lanza ValueError si no es válido."""
    if not content_bytes:
        raise ValueError("El archivo está vacío.")

    if len(content_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError("El archivo supera el límite de 15 MB.")

    ext = Path(filename or "").suffix.lower()
    suggested_title = Path(filename or "apuntes").stem.replace("_", " ").replace("-", " ").strip()

    if ext in {".txt", ".md"}:
        try:
            decoded = content_bytes.decode("utf-8")
        except UnicodeDecodeError:
            decoded = content_bytes.decode("latin-1", errors="replace")
        cleaned = _clean_extracted_text(decoded)
        if not cleaned:
            raise ValueError("No se encontró texto legible en el archivo.")
        return cleaned, suggested_title

    if ext == ".pdf":
        reader = PdfReader(io.BytesIO(content_bytes))
        if reader.is_encrypted:
            raise ValueError("El PDF está protegido con contraseña y no se puede leer.")
        pages_text: list[str] = []
        for page in reader.pages:
            page_str = (page.extract_text() or "").strip()
            if page_str:
                pages_text.append(page_str)
        cleaned = _clean_extracted_text("\n\n".join(pages_text))
        if not cleaned:
            raise ValueError(
                "No se pudo extraer texto de este PDF (puede ser un documento escaneado sin capa de texto)."
            )
        return cleaned, suggested_title

    if ext == ".docx":
        doc = Document(io.BytesIO(content_bytes))
        parts: list[str] = []
        for para in doc.paragraphs:
            txt = para.text.strip()
            if txt:
                parts.append(txt)
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
        cleaned = _clean_extracted_text("\n\n".join(parts))
        if not cleaned:
            raise ValueError("El documento Word no contiene texto legible.")
        return cleaned, suggested_title

    raise ValueError("Formato no compatible. Usa archivos .txt, .md, .pdf o .docx.")


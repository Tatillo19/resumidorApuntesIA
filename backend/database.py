import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "guides.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS study_guides (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                source_label TEXT NOT NULL,
                raw_notes TEXT NOT NULL,
                blocks_count INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                guide_json TEXT NOT NULL
            )
            """
        )
        conn.commit()


def save_guide(raw_notes: str, guide_data: dict) -> dict:
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    payload = {
        "title": guide_data["title"],
        "source_label": guide_data["source_label"],
        "output_mode": guide_data.get("output_mode", "full"),
        "blocks_count": guide_data["blocks_count"],
        "overview": guide_data["overview"],
        "sections": guide_data["sections"],
        "glossary": guide_data["glossary"],
        "flow": guide_data["flow"],
        "comparison": guide_data["comparison"],
        "review_points": guide_data["review_points"],
        "quiz": guide_data.get("quiz", []),
    }

    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO study_guides (title, source_label, raw_notes, blocks_count, created_at, guide_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                payload["title"],
                payload["source_label"],
                raw_notes,
                payload["blocks_count"],
                created_at,
                json.dumps(payload, ensure_ascii=False),
            ),
        )
        conn.commit()
        guide_id = int(cursor.lastrowid)

    return {"id": guide_id, "created_at": created_at, "raw_notes": raw_notes, **payload}


def list_guides(limit: int = 50) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, title, source_label, blocks_count, created_at
            FROM study_guides
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [
        {
            "id": int(r["id"]),
            "title": r["title"],
            "source_label": r["source_label"],
            "blocks_count": int(r["blocks_count"]),
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def get_guide_by_id(guide_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT id, title, source_label, raw_notes, blocks_count, created_at, guide_json
            FROM study_guides
            WHERE id = ?
            """,
            (guide_id,),
        ).fetchone()

    if not row:
        return None

    parsed = json.loads(row["guide_json"])
    return {
        "id": int(row["id"]),
        "title": row["title"],
        "source_label": row["source_label"],
        "output_mode": parsed.get("output_mode", "full"),
        "raw_notes": row["raw_notes"] or "",
        "blocks_count": int(row["blocks_count"]),
        "created_at": row["created_at"],
        "overview": parsed.get("overview", ""),
        "sections": parsed.get("sections", []),
        "glossary": parsed.get("glossary", []),
        "flow": parsed.get("flow", []),
        "comparison": parsed.get("comparison", []),
        "review_points": parsed.get("review_points", []),
        "quiz": parsed.get("quiz", []),
    }


def update_guide_title(guide_id: int, new_title: str) -> dict | None:
    cleaned_title = new_title.strip()
    if not cleaned_title:
        return None

    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT id, title, source_label, raw_notes, blocks_count, created_at, guide_json
            FROM study_guides
            WHERE id = ?
            """,
            (guide_id,),
        ).fetchone()

        if not row:
            return None

        parsed = json.loads(row["guide_json"])
        parsed["title"] = cleaned_title

        conn.execute(
            """
            UPDATE study_guides
            SET title = ?, guide_json = ?
            WHERE id = ?
            """,
            (cleaned_title, json.dumps(parsed, ensure_ascii=False), guide_id),
        )
        conn.commit()

    return {
        "id": int(row["id"]),
        "title": cleaned_title,
        "source_label": row["source_label"],
        "output_mode": parsed.get("output_mode", "full"),
        "raw_notes": row["raw_notes"] or "",
        "blocks_count": int(row["blocks_count"]),
        "created_at": row["created_at"],
        "overview": parsed.get("overview", ""),
        "sections": parsed.get("sections", []),
        "glossary": parsed.get("glossary", []),
        "flow": parsed.get("flow", []),
        "comparison": parsed.get("comparison", []),
        "review_points": parsed.get("review_points", []),
        "quiz": parsed.get("quiz", []),
    }


def delete_guide_by_id(guide_id: int) -> bool:
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM study_guides WHERE id = ?",
            (guide_id,),
        )
        conn.commit()
        return cursor.rowcount > 0

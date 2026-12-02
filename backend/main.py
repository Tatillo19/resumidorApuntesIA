from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from chunker import split_notes_with_context
from database import get_guide_by_id, init_db, list_guides, save_guide
from models import NoteInput, StudyGuideResponse, StudyGuideSummary
from synthesizer import synthesize_study_guide


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="IA Resumen Apuntes API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/guides", response_model=list[StudyGuideSummary])
def get_all_guides() -> list[dict]:
    return list_guides()


@app.get("/api/guides/{guide_id}", response_model=StudyGuideResponse)
def get_single_guide(guide_id: int) -> dict:
    guide = get_guide_by_id(guide_id)
    if not guide:
        raise HTTPException(status_code=404, detail="Guía no encontrada.")
    return guide


@app.post("/api/guides", response_model=StudyGuideResponse, status_code=201)
def create_study_guide(payload: NoteInput) -> dict:
    cleaned_notes = payload.raw_notes.strip()
    if not cleaned_notes:
        raise HTTPException(status_code=400, detail="El contenido de los apuntes no puede estar vacío.")

    blocks = split_notes_with_context(cleaned_notes)
    synthesized = synthesize_study_guide(payload.title, blocks)
    return save_guide(cleaned_notes, synthesized)

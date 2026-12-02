from contextlib import asynccontextmanager
from typing import Literal
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from chunker import split_notes_with_context
from database import (
    delete_guide_by_id,
    get_guide_by_id,
    init_db,
    list_guides,
    save_guide,
    update_guide_title,
)
from extractor import extract_text_from_upload
from models import ApiKeyConfigInput, GuideRenameInput, NoteInput, StudyGuideResponse, StudyGuideSummary
from synthesizer import get_ai_status, set_gemini_api_key, synthesize_study_guide


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="IA Resumen Apuntes API", version="0.5.2", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)



@app.exception_handler(Exception)
async def unhandled_exception_handler(_request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": f"Error interno al procesar: {exc}"},
        headers={"Access-Control-Allow-Origin": "*"},
    )

@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/status")
def service_status() -> dict:
    return {"status": "ok", **get_ai_status()}


@app.post("/api/config/api-key")
def update_api_key(payload: ApiKeyConfigInput) -> dict:
    return {"status": "ok", **set_gemini_api_key(payload.api_key, payload.model)}


@app.get("/api/guides", response_model=list[StudyGuideSummary])
def get_all_guides() -> list[dict]:
    return list_guides()


@app.get("/api/guides/{guide_id}", response_model=StudyGuideResponse)
def get_single_guide(guide_id: int) -> dict:
    guide = get_guide_by_id(guide_id)
    if not guide:
        raise HTTPException(status_code=404, detail="Guía no encontrada.")
    return guide


@app.patch("/api/guides/{guide_id}", response_model=StudyGuideResponse)
def rename_guide(guide_id: int, payload: GuideRenameInput) -> dict:
    cleaned = payload.title.strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="El título no puede estar vacío.")
    updated = update_guide_title(guide_id, cleaned)
    if not updated:
        raise HTTPException(status_code=404, detail="Guía no encontrada.")
    return updated


@app.delete("/api/guides/{guide_id}", status_code=204)
def remove_guide(guide_id: int) -> None:
    deleted = delete_guide_by_id(guide_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Guía no encontrada.")


@app.post("/api/guides", response_model=StudyGuideResponse, status_code=201)
def create_study_guide(payload: NoteInput) -> dict:
    cleaned_notes = payload.raw_notes.strip()
    if not cleaned_notes:
        raise HTTPException(status_code=400, detail="El contenido de los apuntes no puede estar vacío.")

    blocks = split_notes_with_context(cleaned_notes)
    try:
        synthesized = synthesize_study_guide(payload.title, blocks, output_mode=payload.output_mode)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return save_guide(cleaned_notes, synthesized)


@app.post("/api/guides/upload", response_model=StudyGuideResponse, status_code=201)
async def create_guide_from_upload(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    output_mode: Literal["summary", "full"] = Form(default="full"),
) -> dict:
    content = await file.read()
    try:
        extracted_text, suggested_title = extract_text_from_upload(file.filename or "", content)
        resolved_title = (title or "").strip() or suggested_title
        blocks = split_notes_with_context(extracted_text)
        synthesized = synthesize_study_guide(resolved_title, blocks, output_mode=output_mode)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return save_guide(extracted_text, synthesized)


from typing import Literal
from pydantic import BaseModel, Field


class NoteInput(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    raw_notes: str = Field(..., min_length=1, max_length=2000000)
    output_mode: Literal["summary", "full"] = "full"


class GuideRenameInput(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)


class ApiKeyConfigInput(BaseModel):
    api_key: str | None = Field(default=None, max_length=300)
    model: str | None = Field(default=None, max_length=100)


class StudySection(BaseModel):
    heading: str
    body: str


class GlossaryEntry(BaseModel):
    term: str
    definition: str
    example: str | None = None


class ComparisonRow(BaseModel):
    dimension: str
    left_label: str = "Elemento A"
    right_label: str = "Elemento B"
    left: str
    right: str


class QuizQuestion(BaseModel):
    question: str
    hint: str | None = None
    answer: str


class StudyGuideResponse(BaseModel):
    id: int
    title: str
    source_label: str
    output_mode: Literal["summary", "full"] = "full"
    created_at: str
    blocks_count: int
    raw_notes: str = ""
    overview: str
    sections: list[StudySection]
    glossary: list[GlossaryEntry]
    flow: list[str]
    comparison: list[ComparisonRow]
    review_points: list[str]
    quiz: list[QuizQuestion] = Field(default_factory=list)


class StudyGuideSummary(BaseModel):
    id: int
    title: str
    source_label: str
    created_at: str
    blocks_count: int

from uuid import UUID
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1)
    redaction_token: str | None = Field(default=None, min_length=1, max_length=40)
    sensitivity_profile: Literal["balanced", "sensitive", "selective"] = "balanced"

    @field_validator("text")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text must contain non-whitespace characters")
        return value


class Detection(BaseModel):
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    entity_type: str
    confidence: float = Field(ge=0, le=1)
    source: str


class AnalyzeResponse(BaseModel):
    analysis_id: UUID
    redacted_text: str
    detections: list[Detection]
    detection_count: int
    models: list[str]
    risk_thresholds: dict[str, float] = Field(default_factory=dict)
    sensitivity_profile: str = "balanced"


class AnalysisRecord(AnalyzeResponse):
    created_at: str
    input_length: int


class PublicConfig(BaseModel):
    models: list[str]
    risk_thresholds: dict[str, float]
    sensitivity_profiles: dict[str, float]
    max_input_chars: int
    regex_categories: list[str]


class AnalysisHistory(BaseModel):
    items: list[AnalysisRecord]
    total_count: int

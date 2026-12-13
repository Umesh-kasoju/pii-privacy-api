from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query

from app.core.config import get_settings
from app.db import repository
from app.models.schemas import AnalysisHistory, AnalysisRecord, AnalyzeRequest, AnalyzeResponse, PublicConfig
from app.services.ensemble import predict_ensemble
from app.services.fusion import fuse_spans
from app.services.preprocess import preprocess_text
from app.services.redaction import redact_text
from app.services.regex_detector import find_structured_pii
from app.services.thresholds import PROFILE_ADJUSTMENTS, thresholds_for_profile

router = APIRouter()


@router.get("/config", response_model=PublicConfig)
def public_config():
    settings = get_settings()
    return PublicConfig(
        models=[settings.deberta_model_id, settings.roberta_model_id],
        risk_thresholds=settings.risk_thresholds,
        sensitivity_profiles=PROFILE_ADJUSTMENTS,
        max_input_chars=settings.max_input_chars,
        regex_categories=["EMAIL", "PHONE", "SSN", "CREDIT_CARD"],
    )


@router.get("/analyses", response_model=AnalysisHistory)
def list_analyses(limit: int = Query(default=10, ge=1, le=50)):
    return repository.list_analyses(limit)


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest):
    settings = get_settings()
    if len(request.text) > settings.max_input_chars:
        raise HTTPException(status_code=413, detail=f"text exceeds {settings.max_input_chars} characters")
    text = preprocess_text(request.text)
    effective_thresholds = thresholds_for_profile(settings.risk_thresholds, request.sensitivity_profile)
    try:
        model_detections = predict_ensemble(text, effective_thresholds)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Transformer models could not complete analysis") from exc
    detections = fuse_spans(model_detections + find_structured_pii(text))
    redacted = redact_text(text, detections, request.redaction_token)
    analysis_id = uuid4()
    model_ids = [settings.deberta_model_id, settings.roberta_model_id]
    repository.save_analysis(analysis_id, len(text), redacted, detections, model_ids,
                             request.sensitivity_profile, effective_thresholds)
    return AnalyzeResponse(analysis_id=analysis_id, redacted_text=redacted, detections=detections,
                          detection_count=len(detections), models=model_ids,
                          risk_thresholds=effective_thresholds,
                          sensitivity_profile=request.sensitivity_profile)


@router.get("/analyses/{analysis_id}", response_model=AnalysisRecord)
def fetch_analysis(analysis_id: UUID):
    record = repository.get_analysis(analysis_id)
    if record is None:
        raise HTTPException(status_code=404, detail="analysis not found")
    return record

from functools import lru_cache

import torch
from transformers import AutoModelForTokenClassification, AutoTokenizer

from app.core.config import get_settings
from app.services.thresholds import threshold_for


@lru_cache(maxsize=2)
def _load_model(model_id: str):
    tokenizer = AutoTokenizer.from_pretrained(model_id, use_fast=True)
    if not tokenizer.is_fast:
        raise RuntimeError(f"{model_id} requires a fast tokenizer to preserve PII offsets")
    model = AutoModelForTokenClassification.from_pretrained(model_id)
    device = torch.device(get_settings().model_device)
    model.to(device)
    model.eval()
    return tokenizer, model, device


def _category(label: str) -> str | None:
    label = label.upper().split("-")[-1]
    mapping = {"PER": "PERSON", "PERSON": "PERSON", "LOC": "LOCATION", "LOCATION": "LOCATION",
               "ORG": "ORGANIZATION", "ORGANIZATION": "ORGANIZATION"}
    return mapping.get(label)


def _char_probabilities(text: str, model_id: str) -> list[dict[str, float]]:
    tokenizer, model, device = _load_model(model_id)
    settings = get_settings()
    encoded = tokenizer(text, return_tensors="pt", return_offsets_mapping=True,
                        truncation=True, max_length=settings.model_max_length)
    offsets = encoded.pop("offset_mapping")[0].tolist()
    encoded = {key: value.to(device) for key, value in encoded.items()}
    with torch.inference_mode():
        logits = model(**encoded).logits[0]
    probabilities = torch.softmax(logits, dim=-1).cpu().tolist()
    result = [dict() for _ in text]
    id2label = model.config.id2label
    for (start, end), scores in zip(offsets, probabilities):
        if end <= start:
            continue
        token_scores: dict[str, float] = {}
        for index, score in enumerate(scores):
            category = _category(str(id2label.get(index, id2label.get(str(index), "O"))))
            if category:
                token_scores[category] = max(token_scores.get(category, 0.0), float(score))
        for position in range(start, min(end, len(text))):
            result[position] = token_scores
    return result


def predict_ensemble(text: str, thresholds: dict[str, float]) -> list[dict]:
    """Character-aligned equal-weight soft voting over two token classifiers."""
    settings = get_settings()
    model_ids = [settings.deberta_model_id, settings.roberta_model_id]
    model_results = [_char_probabilities(text, model_id) for model_id in model_ids]
    combined: list[dict[str, float]] = []
    for position in range(len(text)):
        scores: dict[str, float] = {}
        categories = set(model_results[0][position]) | set(model_results[1][position])
        for category in categories:
            scores[category] = (model_results[0][position].get(category, 0.0)
                                + model_results[1][position].get(category, 0.0)) / 2
        combined.append(scores)

    candidates: list[dict] = []
    start = 0
    while start < len(text):
        eligible = [(score, category) for category, score in combined[start].items()
                    if score >= threshold_for(category, thresholds)]
        if not eligible:
            start += 1
            continue
        confidence, category = max(eligible)
        end = start + 1
        while end < len(text):
            same_category = combined[end].get(category, 0.0)
            if same_category < threshold_for(category, thresholds):
                break
            confidence = min(confidence, same_category)
            end += 1
        left, right = start, end
        while left < right and text[left].isspace():
            left += 1
        while right > left and text[right - 1].isspace():
            right -= 1
        if left < right:
            candidates.append({"start": left, "end": right, "entity_type": category,
                               "confidence": round(confidence, 4), "source": "ensemble"})
        start = max(end, start + 1)
    return candidates

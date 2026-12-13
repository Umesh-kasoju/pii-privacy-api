def redact_text(text: str, detections: list[dict], custom_token: str | None = None) -> str:
    """Replace fused spans from right to left, preserving all earlier offsets."""
    result = text
    for detection in sorted(detections, key=lambda item: item["start"], reverse=True):
        token = custom_token or f"[REDACTED:{detection['entity_type']}]"
        result = result[:detection["start"]] + token + result[detection["end"]:]
    return result

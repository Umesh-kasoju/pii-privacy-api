from app.services.fusion import fuse_spans
from app.services.redaction import redact_text
from app.services.regex_detector import find_structured_pii
from app.services.thresholds import threshold_for


def test_email_and_phone_regex_detection():
    text = "Write to alex@example.com or call (212) 555-0199."
    results = find_structured_pii(text)
    assert {item["entity_type"] for item in results} == {"EMAIL", "PHONE"}
    assert all(text[item["start"]:item["end"]] for item in results)


def test_credit_card_regex_uses_luhn_check():
    valid = find_structured_pii("Card 4111 1111 1111 1111")
    invalid = find_structured_pii("Card 4111 1111 1111 1112")
    assert any(item["entity_type"] == "CREDIT_CARD" for item in valid)
    assert not any(item["entity_type"] == "CREDIT_CARD" for item in invalid)


def test_risk_threshold_uses_category_and_fallback():
    assert threshold_for("SSN", {"SSN": 0.4}) == 0.4
    assert threshold_for("UNKNOWN", {}) == 0.85


def test_fusion_and_redaction_hide_original_value():
    text = "mail alex@example.com today"
    fused = fuse_spans([
        {"start": 5, "end": 22, "entity_type": "PERSON", "confidence": 0.88, "source": "ensemble"},
        {"start": 5, "end": 22, "entity_type": "EMAIL", "confidence": 1.0, "source": "regex"},
    ])
    assert fused[0]["entity_type"] == "EMAIL"
    assert redact_text(text, fused) == "mail [REDACTED:EMAIL] today"
    assert "alex@example.com" not in redact_text(text, fused)

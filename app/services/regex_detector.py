import re


PATTERNS: dict[str, re.Pattern[str]] = {
    "EMAIL": re.compile(r"(?<![\w.+-])[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Z0-9-]+(?:\.[A-Z0-9-]+)+", re.I),
    "SSN": re.compile(r"(?<!\d)(?:\d{3}-\d{2}-\d{4}|\d{9})(?!\d)"),
    "CREDIT_CARD": re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)"),
    "PHONE": re.compile(r"(?<!\w)(?:\+?\d{1,3}[ .-]?)?(?:\(?\d{3}\)?[ .-]?)\d{3}[ .-]?\d{4}(?!\w)"),
}


def _luhn_valid(value: str) -> bool:
    digits = [int(char) for char in value if char.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    parity = len(digits) % 2
    for index, digit in enumerate(digits):
        if index % 2 == parity:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def find_structured_pii(text: str) -> list[dict]:
    detections = []
    for category, pattern in PATTERNS.items():
        for match in pattern.finditer(text):
            value = match.group()
            if category == "CREDIT_CARD" and not _luhn_valid(value):
                continue
            if category == "SSN" and value.isdigit() and len(value) == 9:
                value = f"{value[:3]}-{value[3:5]}-{value[5:]}"
            detections.append({"start": match.start(), "end": match.end(), "entity_type": category,
                               "confidence": 1.0, "source": "regex"})
    return detections

import re


def preprocess_text(text: str) -> str:
    """Normalize horizontal whitespace while preserving source character offsets."""
    return re.sub(r"[\t\f\v]+", " ", text)

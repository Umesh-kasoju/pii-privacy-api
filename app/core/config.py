import json
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql://pii:pii_dev_password@localhost:5432/pii_privacy"
    deberta_model_id: str = "NeverLearn/deberta-v3-base-finetuned-ner"
    roberta_model_id: str = "Jean-Baptiste/roberta-large-ner-english"
    model_device: str = "cpu"
    model_max_length: int = Field(default=256, ge=32, le=512)
    max_input_chars: int = Field(default=20000, ge=1, le=100000)
    risk_thresholds: dict[str, float] = {
        "SSN": 0.45,
        "CREDIT_CARD": 0.50,
        "EMAIL": 0.70,
        "PHONE": 0.70,
        "PERSON": 0.80,
        "LOCATION": 0.82,
        "ORGANIZATION": 0.85,
    }

    @field_validator("risk_thresholds", mode="before")
    @classmethod
    def parse_thresholds(cls, value):
        if isinstance(value, str):
            value = json.loads(value)
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()

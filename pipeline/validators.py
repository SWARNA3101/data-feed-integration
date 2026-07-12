"""
validators.py

Pydantic schemas that validate each source's raw payload BEFORE it enters
the transformation pipeline. This is the "response validation" piece of
the resume bullet: malformed or unexpected API responses are caught here
with a clear error, rather than silently corrupting downstream reports.

Add a new source = add a new schema class here + register it in SCHEMA_REGISTRY.
"""

from datetime import datetime
from typing import Dict, Optional
from pydantic import BaseModel, Field, field_validator, ValidationError


class WeatherReading(BaseModel):
    temperature_c: float
    humidity_pct: float = Field(ge=0, le=100)
    wind_speed_kmh: float = Field(ge=0)
    observed_at: str

    @field_validator("observed_at")
    @classmethod
    def must_be_parseable_datetime(cls, v):
        # Open-Meteo returns ISO-ish strings like "2026-07-12T14:00"
        try:
            datetime.fromisoformat(v)
        except ValueError:
            raise ValueError(f"observed_at is not a valid ISO datetime: {v}")
        return v


class ForexReading(BaseModel):
    base: str
    date: str
    rates: Dict[str, float]

    @field_validator("rates")
    @classmethod
    def must_have_at_least_one_rate(cls, v):
        if not v:
            raise ValueError("rates dict is empty")
        return v


class CryptoReading(BaseModel):
    prices: Dict[str, Dict[str, float]]

    @field_validator("prices")
    @classmethod
    def must_have_at_least_one_coin(cls, v):
        if not v:
            raise ValueError("prices dict is empty")
        return v


SCHEMA_REGISTRY = {
    "WeatherReading": WeatherReading,
    "ForexReading": ForexReading,
    "CryptoReading": CryptoReading,
}


class ValidationResult(BaseModel):
    source: str
    is_valid: bool
    error: Optional[str] = None


def validate_payload(source_name: str, schema_name: str, data: dict) -> ValidationResult:
    """Validate `data` against the schema registered for `schema_name`.

    Returns a ValidationResult rather than raising, so a bad payload from
    one source never crashes the whole pipeline run.
    """
    schema_cls = SCHEMA_REGISTRY.get(schema_name)
    if schema_cls is None:
        return ValidationResult(
            source=source_name, is_valid=False, error=f"No schema registered: {schema_name}"
        )

    try:
        schema_cls(**data)
        return ValidationResult(source=source_name, is_valid=True)
    except ValidationError as e:
        return ValidationResult(source=source_name, is_valid=False, error=str(e))

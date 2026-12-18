"""Request bodies."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, StrictBool, StrictInt


class EventIn(BaseModel):
    record_id: int | None = None
    term: str | None = None
    serious: bool | None = None
    onset_date: date | None = None


class SeedCase(BaseModel):
    receipt_date: date | None = None
    reporter_type: int | None = None
    patient_age: int | None = None
    events: list[EventIn] = Field(default_factory=list)


class CasePatch(BaseModel):
    receipt_date: date | None = None
    reporter_type: int | None = None
    patient_age: int | None = None
    events: list[EventIn] | None = None
    deleted_record_ids: list[int] = Field(default_factory=list)


class ExtractRequest(BaseModel):
    text: str


Confidence = Literal["High", "Low", "Reviewed"] | None


class ExtractedDate(BaseModel):
    value: date | None
    confidence: Confidence


class ExtractedInt(BaseModel):
    value: StrictInt | None
    confidence: Confidence


class ExtractedText(BaseModel):
    value: str | None
    confidence: Confidence


class ExtractedBool(BaseModel):
    value: StrictBool | None
    confidence: Confidence


class ExtractedCoded(BaseModel):
    value: StrictInt | None
    label: str | None
    confidence: Confidence


class ExtractedEvent(BaseModel):
    term: ExtractedText
    serious: ExtractedBool
    onset_date: ExtractedDate


class ExtractionFields(BaseModel):
    receipt_date: ExtractedDate
    reporter_type: ExtractedCoded
    patient_age: ExtractedInt
    events: list[ExtractedEvent]


class Extraction(BaseModel):
    fields: ExtractionFields


class CreateCaseRequest(BaseModel):
    extraction: Extraction

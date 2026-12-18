"""Request bodies."""

import re
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, Field, StrictBool, StrictInt

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _iso_date_only(v: Any) -> Any:
    if isinstance(v, date) and not isinstance(v, datetime):
        return v
    if isinstance(v, str) and _ISO_DATE.match(v):
        return v
    raise ValueError("must be a date in YYYY-MM-DD format")


IsoDate = Annotated[date, BeforeValidator(_iso_date_only)]


class EventIn(BaseModel):
    record_id: int | None = None
    term: str | None = None
    serious: StrictBool | None = None
    onset_date: IsoDate | None = None


class SeedCase(BaseModel):
    receipt_date: IsoDate | None = None
    reporter_type: StrictInt | None = None
    patient_age: StrictInt | None = None
    events: list[EventIn] = Field(default_factory=list)


class CasePatch(BaseModel):
    receipt_date: IsoDate | None = None
    reporter_type: StrictInt | None = None
    patient_age: StrictInt | None = None
    events: list[EventIn] | None = None
    deleted_record_ids: list[int] = Field(default_factory=list)


class ExtractRequest(BaseModel):
    text: str


Confidence = Literal["High", "Low", "Reviewed"] | None


class ExtractedDate(BaseModel):
    value: IsoDate | None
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

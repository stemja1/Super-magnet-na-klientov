"""Atomic company changes. Never edit a Lead through a registry import."""
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select

from app.models.company import Company, CompanyChange


def normalize(value):
    ico = "".join(value.split())
    if not re.fullmatch("[0-9]{8}", ico):
        raise ValueError("IČO musí mať osem číslic")
    return ico


class Record(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    ico: str
    name: str = Field(min_length=1, max_length=200)
    city: str | None = Field(None, max_length=100)
    sector: str | None = Field(None, max_length=100)
    company_size: str | None = Field(None, max_length=50)
    email: str | None = Field(None, max_length=254, pattern=r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")
    phone: str | None = Field(None, max_length=40)
    notes: str | None = Field(None, max_length=2000)

    @field_validator("ico")
    @classmethod
    def validate_ico(cls, value):
        return normalize(value)


def save(db, record, source, reference=None):
    row = db.scalar(select(Company).where(Company.ico == record.ico).with_for_update())
    new = row is None
    if new:
        row = Company(ico=record.ico)
        db.add(row)
    data = record.model_dump(exclude={"ico"}, exclude_none=True)
    fields = {k: v for k, v in data.items() if v and v != getattr(row, k)}
    if not fields:
        return "unchanged"
    if row.score is not None:
        fields["score"] = None
    row.source = source
    change(db, row, fields, source, reference)
    return "created" if new else "updated"


def change(db, row, fields, source, reference):
    delta = {k: [getattr(row, k), v] for k, v in fields.items()}
    for key, value in fields.items():
        setattr(row, key, value)
    db.flush()
    db.add(CompanyChange(ico=row.ico, source=source, reference=reference, changes=delta))
    db.flush()

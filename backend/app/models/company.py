"""Company identity is independent of the number of people in leads."""
from datetime import datetime, timezone

from sqlalchemy import JSON, Column, DateTime, Float, ForeignKey, Integer, String

from app.db.session import Base


class Company(Base):
    __tablename__ = "companies"
    ico = Column(String(8), primary_key=True)
    name = Column(String(200), nullable=False, index=True)
    city = Column(String(100), index=True)
    sector = Column(String(100), index=True)
    company_size = Column(String(50))
    email = Column(String(254))
    phone = Column(String(40))
    notes = Column(String(2000))
    score = Column(Float)
    source = Column(String(30), nullable=False)
    version = Column(Integer, nullable=False)
    __mapper_args__ = {"version_id_col": version}


class CompanyChange(Base):
    __tablename__ = "company_changes"
    id = Column(Integer, primary_key=True)
    ico = Column(ForeignKey("companies.ico"), index=True, nullable=False)
    at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    source = Column(String(30), nullable=False)
    reference = Column(String(500))
    changes = Column(JSON, nullable=False)

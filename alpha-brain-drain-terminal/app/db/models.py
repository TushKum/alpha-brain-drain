"""ORM models — the persisted shape of the talent-intelligence data.

A Company owns three time-stamped child collections:
  * Departure     — executive exits (the attrition signal).
  * Review        — employee reviews, NLP-scored at ingest time.
  * MonthlyPoint  — the 12-month aggregated time-series.

`is_synthetic` flags demo data produced by the seeder so it is never confused
with real ingested data.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticker: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    # Denominator for the attrition rate (starting executive population).
    senior_headcount: Mapped[int] = mapped_column(Integer, default=0)
    # Pre-discount projected enterprise value (USD) used by the valuation model.
    projected_valuation_usd: Mapped[float] = mapped_column(Float, default=0.0)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    departures: Mapped[List["Departure"]] = relationship(
        back_populates="company", cascade="all, delete-orphan", passive_deletes=True
    )
    reviews: Mapped[List["Review"]] = relationship(
        back_populates="company", cascade="all, delete-orphan", passive_deletes=True
    )
    monthly_points: Mapped[List["MonthlyPoint"]] = relationship(
        back_populates="company", cascade="all, delete-orphan", passive_deletes=True
    )


class Departure(Base):
    __tablename__ = "departures"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), index=True
    )
    full_name: Mapped[str] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(String(200))
    seniority: Mapped[str] = mapped_column(String(40))
    department: Mapped[str] = mapped_column(String(120), default="")
    departure_date: Mapped[date] = mapped_column(Date, index=True)
    tenure_years: Mapped[float] = mapped_column(Float, default=0.0)
    is_regretted: Mapped[bool] = mapped_column(Boolean, default=False)
    destination: Mapped[str] = mapped_column(String(120), default="")

    company: Mapped["Company"] = relationship(back_populates="departures")


class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), index=True
    )
    external_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    posted_date: Mapped[date] = mapped_column(Date, index=True)
    rating: Mapped[int] = mapped_column(Integer, default=3)
    job_title: Mapped[str] = mapped_column(String(160), default="")
    status: Mapped[str] = mapped_column(String(20), default="current")
    headline: Mapped[str] = mapped_column(Text, default="")
    pros: Mapped[str] = mapped_column(Text, default="")
    cons: Mapped[str] = mapped_column(Text, default="")
    # Filled by the NLP engine at ingest time (single source of truth).
    sentiment_score: Mapped[float] = mapped_column(Float, default=0.0)
    distress_keywords: Mapped[list] = mapped_column(JSON, default=list)

    company: Mapped["Company"] = relationship(back_populates="reviews")


class MonthlyPoint(Base):
    __tablename__ = "monthly_points"
    __table_args__ = (UniqueConstraint("company_id", "month_timestamp", name="uq_company_month"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), index=True
    )
    month_timestamp: Mapped[str] = mapped_column(String(7))  # "YYYY-MM"
    executive_departures: Mapped[int] = mapped_column(Integer, default=0)
    key_developer_attrition_rate: Mapped[float] = mapped_column(Float, default=0.0)
    average_sentiment_score: Mapped[float] = mapped_column(Float, default=0.0)

    company: Mapped["Company"] = relationship(back_populates="monthly_points")

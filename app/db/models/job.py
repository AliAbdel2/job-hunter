from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class JobSource(Base):
    __tablename__ = "job_sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    source_type: Mapped[str] = mapped_column(String(50))
    base_url: Mapped[str] = mapped_column(String(2048))
    discovery_mode: Mapped[str] = mapped_column(String(50), default="exa")
    requires_supervised_browser: Mapped[bool] = mapped_column(default=False)
    requires_visible_session: Mapped[bool] = mapped_column(default=False)
    requires_authenticated_session: Mapped[bool] = mapped_column(default=False)
    allows_scheduled_fetch: Mapped[bool] = mapped_column(default=True)
    allows_application_probe: Mapped[bool] = mapped_column(default=False)

    jobs: Mapped[list["JobPosting"]] = relationship(back_populates="source")


class JobPosting(Base):
    __tablename__ = "job_postings"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("job_sources.id"))
    canonical_url: Mapped[str] = mapped_column(String(2048), unique=True)
    title: Mapped[str] = mapped_column(String(255))
    company_name: Mapped[str] = mapped_column(String(255))
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    normalized_payload: Mapped[dict] = mapped_column(JSON, default=dict)
    discovered_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    source: Mapped[JobSource | None] = relationship(back_populates="jobs")
    browser_attempts: Mapped[list["BrowserAttempt"]] = relationship(
        back_populates="job_posting"
    )


class BrowserAttempt(Base):
    __tablename__ = "browser_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_posting_id: Mapped[int | None] = mapped_column(ForeignKey("job_postings.id"))
    adapter: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32))
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    job_posting: Mapped[JobPosting | None] = relationship(back_populates="browser_attempts")

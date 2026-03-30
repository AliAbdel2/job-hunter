from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.job import JobPosting


class JobPostingRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def upsert(self, canonical_url: str, payload: dict) -> JobPosting:
        statement = select(JobPosting).where(JobPosting.canonical_url == canonical_url)
        instance = self.session.scalars(statement).first()
        if instance is None:
            instance = JobPosting(
                canonical_url=canonical_url,
                title=payload["title"],
                company_name=payload["company_name"],
                location=payload.get("location"),
                summary=payload.get("summary"),
                normalized_payload=payload,
            )
            self.session.add(instance)
        else:
            instance.title = payload["title"]
            instance.company_name = payload["company_name"]
            instance.location = payload.get("location")
            instance.summary = payload.get("summary")
            instance.normalized_payload = payload
        self.session.commit()
        self.session.refresh(instance)
        return instance

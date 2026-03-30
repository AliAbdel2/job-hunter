from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from app.storage.files import drafts_dir, slugify


@dataclass(slots=True)
class DraftStore:
    document_content: str = ""
    email_body: str = ""
    email_subject: str | None = None
    email_recipients: list[str] = field(default_factory=list)

    def update_document(self, content: str) -> dict[str, str]:
        self.document_content = content
        return {"status": "updated", "content": self.document_content}

    def save_document(self, filename: str) -> dict[str, str]:
        path = self._safe_path(filename, suffix=".txt")
        path.write_text(self.document_content, encoding="utf-8")
        return {"status": "saved", "path": str(path)}

    def update_email_draft(
        self,
        content: str,
        *,
        subject: str | None = None,
        recipients: list[str] | None = None,
    ) -> dict[str, object]:
        self.email_body = content
        if subject is not None:
            self.email_subject = subject
        if recipients is not None:
            self.email_recipients = recipients
        return {
            "status": "updated",
            "subject": self.email_subject,
            "recipients": self.email_recipients,
            "body": self.email_body,
        }

    def save_email_draft(self, filename: str) -> dict[str, str]:
        path = self._safe_path(filename, suffix=".json")
        path.write_text(
            json.dumps(
                {
                    "subject": self.email_subject,
                    "recipients": self.email_recipients,
                    "body": self.email_body,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        return {"status": "saved", "path": str(path)}

    def hydrate(self, snapshot: dict | None) -> None:
        snapshot = snapshot or {}
        self.document_content = str(snapshot.get("document_content", ""))
        self.email_body = str(snapshot.get("email_body", ""))
        subject = snapshot.get("email_subject")
        self.email_subject = str(subject) if subject is not None else None
        recipients = snapshot.get("email_recipients", [])
        self.email_recipients = [str(item) for item in recipients]

    def snapshot(self) -> dict[str, object]:
        return {
            "document_content": self.document_content,
            "email_body": self.email_body,
            "email_subject": self.email_subject,
            "email_recipients": self.email_recipients,
        }

    def _safe_path(self, filename: str, *, suffix: str) -> Path:
        stem = slugify(filename.removesuffix(suffix))
        return drafts_dir() / f"{stem}{suffix}"

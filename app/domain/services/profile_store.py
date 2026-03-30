from __future__ import annotations

import json
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from app.core.config import get_settings
from app.storage.files import profile_dir


@dataclass(slots=True)
class UserProfileStore:
    settings: object

    @classmethod
    def default(cls) -> "UserProfileStore":
        return cls(settings=get_settings())

    def index(self, *, cv_text: str | None, user_metadata: dict[str, str]) -> dict:
        profile_key = self._profile_key(cv_text=cv_text, user_metadata=user_metadata)
        base_dir = profile_dir(profile_key)
        chunks = self._build_chunks(cv_text=cv_text, user_metadata=user_metadata)
        backend = "chroma-local-json"
        chroma_summary = self._index_with_chroma(profile_key=profile_key, chunks=chunks)
        if chroma_summary is not None:
            backend = "chroma"
        payload = {
            "profile_key": profile_key,
            "collection_name": self.settings.chroma_collection_name,
            "backend": backend,
            "chunks": chunks,
            "user_metadata": user_metadata,
        }
        if chroma_summary is not None:
            payload["chroma"] = chroma_summary
        (base_dir / "index.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload

    def retrieve(self, *, profile_key: str, query: str, limit: int = 3) -> list[dict[str, str]]:
        index_path = profile_dir(profile_key) / "index.json"
        if not index_path.exists():
            return []
        payload = json.loads(index_path.read_text(encoding="utf-8"))
        if payload.get("backend") == "chroma":
            chroma_hits = self._retrieve_with_chroma(profile_key=profile_key, query=query, limit=limit)
            if chroma_hits:
                return chroma_hits
        terms = {token.lower() for token in self._tokenize(query)}
        scored: list[tuple[int, dict[str, str]]] = []
        for item in payload.get("chunks", []):
            haystack = f"{item.get('content', '')} {json.dumps(item.get('metadata', {}))}".lower()
            score = sum(1 for term in terms if term and term in haystack)
            if score:
                scored.append((score, item))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in scored[:limit]]

    def _profile_key(self, *, cv_text: str | None, user_metadata: dict[str, str]) -> str:
        digest = sha256()
        digest.update((cv_text or "").encode("utf-8"))
        digest.update(json.dumps(user_metadata, sort_keys=True).encode("utf-8"))
        return digest.hexdigest()[:16]

    def _build_chunks(self, *, cv_text: str | None, user_metadata: dict[str, str]) -> list[dict]:
        chunks: list[dict] = []
        for key, value in sorted(user_metadata.items()):
            if not value:
                continue
            chunks.append(
                {
                    "content": value,
                    "metadata": {"source": "user_profile", "field": key},
                }
            )
        if cv_text:
            words = self._tokenize(cv_text)
            chunk_size = 120
            for offset in range(0, len(words), chunk_size):
                part = words[offset : offset + chunk_size]
                if part:
                    chunks.append(
                        {
                            "content": " ".join(part),
                            "metadata": {
                                "source": "cv_text",
                                "chunk_index": str(offset // chunk_size),
                            },
                        }
                    )
        return chunks

    def _tokenize(self, text: str) -> list[str]:
        return [token for token in text.replace("\n", " ").split(" ") if token]

    def _index_with_chroma(self, *, profile_key: str, chunks: list[dict]) -> dict | None:
        try:
            import chromadb
        except Exception:
            return None

        client = chromadb.PersistentClient(path=str(Path(self.settings.chroma_path)))
        collection = client.get_or_create_collection(name=self.settings.chroma_collection_name)
        ids = [f"{profile_key}-{index}" for index, _ in enumerate(chunks)]
        documents = [chunk["content"] for chunk in chunks]
        metadatas = [
            {
                **{key: str(value) for key, value in chunk.get("metadata", {}).items()},
                "profile_key": profile_key,
            }
            for chunk in chunks
        ]
        existing = set(collection.get(where={"profile_key": profile_key}, include=[])["ids"])
        if existing:
            collection.delete(ids=list(existing))
        if ids:
            collection.add(ids=ids, documents=documents, metadatas=metadatas)
        return {"path": str(self.settings.chroma_path), "documents_indexed": len(ids)}

    def _retrieve_with_chroma(self, *, profile_key: str, query: str, limit: int) -> list[dict[str, str]]:
        try:
            import chromadb
        except Exception:
            return []

        client = chromadb.PersistentClient(path=str(Path(self.settings.chroma_path)))
        collection = client.get_or_create_collection(name=self.settings.chroma_collection_name)
        result = collection.query(
            query_texts=[query],
            n_results=limit,
            where={"profile_key": profile_key},
        )
        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        hits: list[dict[str, str]] = []
        for document, metadata in zip(documents, metadatas, strict=False):
            hits.append(
                {
                    "content": document,
                    "metadata": json.dumps(metadata, sort_keys=True),
                }
            )
        return hits

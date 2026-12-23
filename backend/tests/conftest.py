"""Shared test fixtures for Member 3 (in-memory MongoDB-compatible collections)."""

from __future__ import annotations

import copy
import io
import os
import struct
import sys
import wave
from typing import Any

import pytest
from bson import ObjectId


# Ensure backend/ is on sys.path for `import app...`
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


class FakeCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    def sort(self, field: str, direction: int = 1) -> "FakeCursor":
        self._docs.sort(key=lambda d: d.get(field) or 0, reverse=(direction < 0))
        return self

    def skip(self, count: int) -> "FakeCursor":
        self._docs = self._docs[count:]
        return self

    def limit(self, count: int) -> "FakeCursor":
        self._docs = self._docs[:count]
        return self

    def __iter__(self):
        return iter(copy.deepcopy(self._docs))


class FakeCollection:
    def __init__(self) -> None:
        self.docs: list[dict[str, Any]] = []

    def create_index(self, *args: Any, **kwargs: Any) -> str:
        return "fake_index"

    def _matches(self, doc: dict[str, Any], query: dict[str, Any]) -> bool:
        return all(doc.get(k) == v for k, v in query.items())

    def insert_one(self, doc: dict[str, Any]) -> Any:
        stored = copy.deepcopy(doc)
        stored.setdefault("_id", ObjectId())
        self.docs.append(stored)
        return type("InsertResult", (), {"inserted_id": stored["_id"]})()

    def find_one(self, query: dict[str, Any]) -> dict[str, Any] | None:
        for doc in self.docs:
            if self._matches(doc, query):
                return copy.deepcopy(doc)
        return None

    def find(self, query: dict[str, Any]) -> FakeCursor:
        return FakeCursor([d for d in self.docs if self._matches(d, query)])

    def update_one(
        self, query: dict[str, Any], update: dict[str, Any], upsert: bool = False
    ) -> Any:
        for doc in self.docs:
            if self._matches(doc, query):
                if "$set" in update:
                    doc.update(copy.deepcopy(update["$set"]))
                return type("UpdateResult", (), {"matched_count": 1, "modified_count": 1})()
        if upsert:
            new_doc = copy.deepcopy(query)
            new_doc.setdefault("_id", ObjectId())
            if "$setOnInsert" in update:
                new_doc.update(copy.deepcopy(update["$setOnInsert"]))
            if "$set" in update:
                new_doc.update(copy.deepcopy(update["$set"]))
            self.docs.append(new_doc)
            return type("UpdateResult", (), {"matched_count": 0, "modified_count": 0})()
        return type("UpdateResult", (), {"matched_count": 0, "modified_count": 0})()

    def delete_many(self, query: dict[str, Any]) -> Any:
        before = len(self.docs)
        self.docs = [d for d in self.docs if not self._matches(d, query)]
        return type("DeleteResult", (), {"deleted_count": before - len(self.docs)})()


class FakeMongoDB:
    def __init__(self) -> None:
        self.podcasts = FakeCollection()
        self.transcripts = FakeCollection()
        self.speakers = FakeCollection()
        self.summaries = FakeCollection()
        self.topics = FakeCollection()
        self.chapters = FakeCollection()
        self.quotations = FakeCollection()
        self.sentiments = FakeCollection()
        self.generated_assets = FakeCollection()
        self.quizzes = FakeCollection()


@pytest.fixture
def fake_db() -> FakeMongoDB:
    return FakeMongoDB()


def make_wav_bytes(duration_seconds: float = 0.25, sample_rate: int = 16000) -> bytes:
    """Create a minimal valid PCM WAV byte stream for tests."""
    buf = io.BytesIO()
    n_frames = max(1, int(duration_seconds * sample_rate))
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack("<" + "h" * n_frames, *([0] * n_frames)))
    return buf.getvalue()

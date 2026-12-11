import sqlite3
from contextlib import closing
from datetime import UTC, datetime

import pytest

from finsight.kb.models import Chunk, SourceVersion
from finsight.kb.store import KnowledgeStore


def test_initialize_creates_tables_and_can_run_twice(tmp_path):
    db_path = tmp_path / "data" / "finsight.sqlite"
    store = KnowledgeStore(db_path)

    store.initialize()
    store.initialize()

    assert db_path.is_file()
    with closing(sqlite3.connect(db_path)) as connection:
        rows = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()

    table_names = {row[0] for row in rows}
    assert {"source_versions", "chunks"} <= table_names


def test_save_snapshot_and_read_passages_in_order(tmp_path):
    db_path = tmp_path / "finsight.sqlite"
    store = KnowledgeStore(db_path)
    store.initialize()

    version = SourceVersion(
        version_id="test-v1",
        url="https://example.org/chequing",
        title="Test article",
        fetched_at=datetime(2026, 12, 10, tzinfo=UTC),
        content_hash="test-hash",
        active=True,
    )
    first = Chunk(
        chunk_id="test-v1-001",
        version_id=version.version_id,
        heading="Test article > Usage",
        position=0,
        text="First test passage.",
    )
    second = Chunk(
        chunk_id="test-v1-002",
        version_id=version.version_id,
        heading="Test article > Fees",
        position=1,
        text="Second test passage.",
    )

    store.save_snapshot(version, [second, first])

    reader = KnowledgeStore(db_path)
    assert reader.active_version() == version
    assert reader.chunks(version.version_id) == [first, second]


def test_failed_save_preserves_active_snapshot(tmp_path):
    store = KnowledgeStore(tmp_path / "finsight.sqlite")
    store.initialize()

    original = SourceVersion(
        version_id="v1",
        url="https://example.org/chequing",
        title="Test article",
        fetched_at=datetime(2026, 12, 10, tzinfo=UTC),
        content_hash="hash-v1",
        active=True,
    )
    passage = Chunk(
        chunk_id="v1-001",
        version_id="v1",
        heading="Fees",
        position=0,
        text="Original passage.",
    )
    store.save_snapshot(original, [passage])

    updated = original.model_copy(update={"version_id": "v2", "content_hash": "hash-v2"})
    first = passage.model_copy(update={"version_id": "v2", "chunk_id": "v2-001"})
    duplicate_position = first.model_copy(update={"chunk_id": "v2-002"})

    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        store.save_snapshot(updated, [first, duplicate_position])

    assert store.active_version() == original
    assert store.chunks("v1") == [passage]
    assert store.chunks("v2") == []

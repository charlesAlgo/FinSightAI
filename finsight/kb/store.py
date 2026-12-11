"""SQLite storage for FinSight's FCAC article snapshots and passages."""

import sqlite3
from contextlib import closing
from pathlib import Path

from finsight.kb.models import Chunk, SourceVersion

SCHEMA = """
CREATE TABLE IF NOT EXISTS source_versions (
    version_id   TEXT PRIMARY KEY NOT NULL,
    url          TEXT NOT NULL,
    title        TEXT NOT NULL,
    fetched_at   TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    active       INTEGER NOT NULL CHECK (active IN (0, 1))
);

CREATE UNIQUE INDEX IF NOT EXISTS one_active_version
ON source_versions (active)
WHERE active = 1;

CREATE TABLE IF NOT EXISTS chunks (
    chunk_id   TEXT PRIMARY KEY NOT NULL,
    version_id TEXT NOT NULL REFERENCES source_versions(version_id),
    heading    TEXT NOT NULL,
    position   INTEGER NOT NULL CHECK (position >= 0),
    text       TEXT NOT NULL,
    UNIQUE (version_id, position)
);
"""


class KnowledgeStore:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection:
            connection.executescript(SCHEMA)

    def chunks(self, version_id: str) -> list[Chunk]:
        """Return the passages for one snapshot in article order."""
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT chunk_id, version_id, heading, position, text
                FROM chunks
                WHERE version_id = ?
                ORDER BY position
                """,
                (version_id,),
            ).fetchall()

        return [Chunk.model_validate(dict(row)) for row in rows]

    def active_version(self) -> SourceVersion:
        """Return the active snapshot or raise LookupError if none is active."""
        with closing(self._connect()) as connection:
            row = connection.execute(
                """
                SELECT version_id, url, title, fetched_at, content_hash, active
                FROM source_versions
                WHERE active = 1
                """
            ).fetchone()

        if row is None:
            raise LookupError("No active snapshot is available.")

        return SourceVersion.model_validate(dict(row))

    def save_snapshot(self, version: SourceVersion, chunks: list[Chunk]) -> None:
        """Save a new snapshot and all its passages in one transaction."""
        if not chunks:
            raise ValueError("A snapshot must contain at least one passage.")

        if any(chunk.version_id != version.version_id for chunk in chunks):
            raise ValueError("Every passage must belong to the snapshot being saved.")

        with closing(self._connect()) as connection, connection:
            if version.active:
                connection.execute("UPDATE source_versions SET active = 0 WHERE active = 1")

            connection.execute(
                """
                INSERT INTO source_versions
                    (version_id, url, title, fetched_at, content_hash, active)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    version.version_id,
                    version.url,
                    version.title,
                    version.fetched_at.isoformat(),
                    version.content_hash,
                    version.active,
                ),
            )

            connection.executemany(
                """
                INSERT INTO chunks (chunk_id, version_id, heading, position, text)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (chunk.chunk_id, chunk.version_id, chunk.heading, chunk.position, chunk.text)
                    for chunk in chunks
                ],
            )

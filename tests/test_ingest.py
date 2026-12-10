import hashlib
from pathlib import Path

from pydantic import TypeAdapter

from finsight.kb.ingest import extract_chunks, load_snapshot
from finsight.kb.models import Chunk, SourceVersion
from finsight.kb.store import KnowledgeStore

SNAPSHOT_DIR = Path(__file__).resolve().parents[1] / "data" / "snapshot"


def test_pinned_html_reproduces_exported_chunks():
    html_path = SNAPSHOT_DIR / "chequing-accounts.html"
    version = SourceVersion.model_validate_json((SNAPSHOT_DIR / "source-version.json").read_bytes())
    expected = TypeAdapter(list[Chunk]).validate_json((SNAPSHOT_DIR / "chunks.json").read_bytes())

    assert hashlib.sha256(html_path.read_bytes()).hexdigest() == version.content_hash

    actual = extract_chunks(html_path, version.version_id)

    assert len(actual) == 138
    assert actual == expected


def test_load_snapshot_from_scratch_and_run_again(tmp_path):
    db_path = tmp_path / "data" / "finsight.sqlite"

    assert load_snapshot(SNAPSHOT_DIR, db_path) == 138
    assert load_snapshot(SNAPSHOT_DIR, db_path) == 138

    store = KnowledgeStore(db_path)
    active = store.active_version()
    assert len(store.chunks(active.version_id)) == 138

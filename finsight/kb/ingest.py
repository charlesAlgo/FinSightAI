"""Extract passages from the saved FCAC chequing accounts article."""

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path

from bs4 import BeautifulSoup, Tag
from pydantic import TypeAdapter

from finsight.kb.models import Chunk, SourceVersion
from finsight.kb.store import KnowledgeStore


def article_blocks(html_path: Path) -> Iterator[Tag]:
    """Yield article headings and text blocks in their original order."""
    page = BeautifulSoup(html_path.read_bytes(), "html.parser")
    main = page.find("main")
    if main is None:
        raise ValueError("The snapshot is missing its main content area.")

    headings = {"h1", "h2", "h3", "h4"}
    in_contents = False

    for block in main.find_all(["h1", "h2", "h3", "h4", "p", "li"]):
        if block.name in headings:
            title = block.get_text(" ", strip=True).casefold()
            if title in {"related links", "page details"}:
                break
            in_contents = title == "on this page"

        if not in_contents:
            yield block


def extract_chunks(html_path: Path, version_id: str) -> list[Chunk]:
    """Build one searchable passage per paragraph or list item."""
    chunks = []
    heading_path = {}

    for block in article_blocks(html_path):
        if block.name in {"h1", "h2", "h3", "h4"}:
            title = block.get_text(" ", strip=True)

            # Keep tip and example text under the topic it explains.
            if title.casefold() in {"tip", "example"}:
                continue

            level = int(block.name[1])
            heading_path = {
                depth: heading for depth, heading in heading_path.items() if depth < level
            }
            heading_path[level] = title
            continue

        # A list item can contain a paragraph or another list. Each piece
        # of text belongs to its nearest paragraph or list item.
        parts = [str(part) for part in block.strings if part.find_parent(["p", "li"]) is block]
        text = " ".join("".join(parts).split())
        if not text or not heading_path:
            continue

        position = len(chunks)
        chunks.append(
            Chunk(
                chunk_id=f"{version_id}-{position:04d}",
                version_id=version_id,
                heading=" > ".join(heading_path.values()),
                position=position,
                text=text,
            )
        )

    return chunks


def export_chunks(snapshot_dir: Path) -> int:
    """Verify the saved HTML and export its passages in article order."""
    html_path = snapshot_dir / "chequing-accounts.html"
    version_path = snapshot_dir / "source-version.json"
    version = SourceVersion.model_validate_json(version_path.read_bytes())

    if hashlib.sha256(html_path.read_bytes()).hexdigest() != version.content_hash:
        raise ValueError("The HTML file does not match the recorded snapshot hash.")

    chunks = extract_chunks(html_path, version.version_id)
    if not chunks:
        raise ValueError("The snapshot produced no passages.")

    records = [chunk.model_dump() for chunk in chunks]
    output_path = snapshot_dir / "chunks.json"
    with output_path.open("w", encoding="utf-8", newline="\n") as output:
        json.dump(records, output, ensure_ascii=False, indent=2)
        output.write("\n")

    return len(chunks)


def load_snapshot(snapshot_dir: Path, db_path: Path) -> int:
    """Load the pinned snapshot and verify the stored metadata and passages."""
    version = SourceVersion.model_validate_json((snapshot_dir / "source-version.json").read_bytes())
    chunks = TypeAdapter(list[Chunk]).validate_json((snapshot_dir / "chunks.json").read_bytes())

    store = KnowledgeStore(db_path)
    store.initialize()

    try:
        active = store.active_version()
    except LookupError:
        active = None

    if active is None or active.version_id != version.version_id:
        store.save_snapshot(version, chunks)

    if store.active_version() != version or store.chunks(version.version_id) != chunks:
        raise ValueError("Stored snapshot differs from the pinned JSON files.")

    return len(chunks)


if __name__ == "__main__":
    count = load_snapshot(Path("data/snapshot"), Path("data/finsight.sqlite"))
    print(f"Verified {count} passages in data/finsight.sqlite")

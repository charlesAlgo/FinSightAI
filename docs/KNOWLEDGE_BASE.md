# Knowledge base

**Owner:** Rostom Lamadrid (Role A) · **Code:** `finsight/kb/ingest.py`, `finsight/kb/store.py`, `data/snapshot/` · **Source:** design document v2.0, sections 4 (ingestion) and 8.1

## 1. Source

| Item | Detail |
| --- | --- |
| Publisher | Financial Consumer Agency of Canada (FCAC) |
| Article | "Chequing accounts" |
| Snapshot | One captured, dated version. All citations point to it |
| Snapshot URL | "https://www.canada.ca/en/financial-consumer-agency/services/banking/bank-accounts/chequing-accounts.html" |
| Fetch date | "2026-12-10T05:09:24.826870Z" |
| Content hash | "5a3c187023b043c7c6269146555e5b8b056ce9a944b840b7aa92410453140ff3" |

Pinning one snapshot keeps chunk citations stable through every revision in a run, and makes the evidence easy to inspect. The cost is narrow coverage and no current prices ([DECISIONS.md](DECISIONS.md), ADR-008).

## 2. Ingestion

The ingestion script runs **offline, once per snapshot**. It:

1. captures the FCAC article body;
2. splits it into chunks that **keep their heading paths**;
3. stores the snapshot's URL, title, fetch date and content hash as a `SourceVersion`, and each chunk as a `Chunk`, through `KnowledgeStore.save_snapshot(version, chunks)` (interface `IWrite`).

**A run never changes the knowledge base.** At run time, `PassageSearch` only reads through `IRead`:

- `active_version() -> SourceVersion`
- `chunks(version_id) -> list[Chunk]`

The captured chunks (JSON) and their metadata are committed in `data/snapshot/`, so every team member searches the same text.

## 3. Data model

**`SourceVersion`** (owns 1..* `Chunk`):

| Field | Type | Meaning |
| --- | --- | --- |
| `version_id` | `str` | Identifier of this snapshot |
| `url` | `str` | Snapshot URL |
| `title` | `str` | Article title |
| `fetched_at` | `datetime` | When the article was captured |
| `content_hash` | `str` | Hash of the captured content, to detect changes |
| `active` | `bool` | The version used by runs |

**`Chunk`**:

| Field | Type | Meaning |
| --- | --- | --- |
| `chunk_id` | `str` | Stable ID used in citations; also the search tie-breaker |
| `version_id` | `str` | The snapshot it belongs to |
| `heading` | `str` | The heading path the chunk sits under |
| `position` | `int` | Order in the article |
| `text` | `str` | Passage text |

At search time a `Chunk` is copied into a `Passage`, which adds `score` and `facet_id` (see [INTERFACES.md](INTERFACES.md)).

Headings relevant to fee comparisons include "Count how often you bank" and "Compare fees and features".

## 4. Changing the snapshot

Changing the snapshot changes every chunk ID that tests and labels depend on. After M1, a new snapshot needs:

- a pull request from Rostom (Role A), approved by Charles (Role B, search index and `eval/labels.json`) and Amaru (Role E);
- `PassageSearch.rebuild(version_id)` on the new version;
- relabelling `eval/labels.json` if chunk IDs moved.

## 5. Open decisions (Rostom, Role A, at M1)

## 5. Build the knowledge base locally

From the repository root, with the project dependencies installed, run:

```bash
python -m finsight.kb.ingest
```

Expected output: `Verified 138 passages in data/finsight.sqlite`

The repository includes the captured HTML, snapshot metadata, and ordered passages
in `data/snapshot/`. Each teammate builds their own SQLite database locally.
Running the command again verifies the active snapshot and its passages against
the pinned JSON files.

The extractor creates one passage per nonempty paragraph or list item and
preserves its heading path. Each passage ID combines the snapshot version ID
with its zero-based position. The extractor skips the table of contents,
related links, and page details.

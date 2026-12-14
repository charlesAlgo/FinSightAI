# Contributing to FinSight AI

**Owner:** Role E (integration lead) · **Source:** design document v2.0, sections 14.1 and 15

This is how Team 3 works in this repository. The rules are enforced on GitHub where possible. Where they can't be, the integration lead checks them.

## 1. The workflow at a glance

```
Issue  →  Branch  →  Commits  →  Pull request  →  CI + review  →  Squash merge  →  Branch deleted
```

1. **Pick or create an issue.** One issue per task. Give it a milestone (M0 to M4) and a role label (`role-a` to `role-e`). Assign it to yourself.
2. **Branch from the latest `main`.**
   ```bash
   git switch main && git pull
   git switch -c feat/b-query-rewrite
   ```
3. **Commit in small steps** using Conventional Commits (section 4).
4. **Open a pull request early.** Open a draft PR if the work is not finished. Fill in the template and link the issue with `Closes #<n>`.
5. **Get CI green and one approval** from a member of another role.
6. **Squash merge.** The branch is deleted automatically. Pull `main` before starting the next task.

## 2. Branch protection on `main`

`main` is protected by a GitHub ruleset. Nobody, including admins, pushes to it directly. A pull request can merge only when **all** of these are true:

| Rule | Setting |
| --- | --- |
| Changes arrive through a pull request | Required |
| Approving reviews | **1**, from someone other than the author |
| New commits after approval | Dismiss the approval (re-review needed) |
| Status check `lint-and-test` (ruff + pytest) | Must pass |
| Status check `pr-title` (Conventional Commits title) | Must pass |
| Review conversations | All resolved |
| Merge method | **Squash only** |
| History | Linear; force-push and deletion of `main` blocked |

Branches are deleted automatically after merge.

Your branch does **not** have to be up to date with `main` to merge. Approvals are dismissed whenever new commits are pushed, so requiring up-to-date branches as well would force a re-review after every merge to `main`. Instead, CI runs again on `main` after every merge, and Role E checks `main` every evening. If `main` has changed files you touch, update your branch before asking for review.

## 3. Branch names

| Type | Pattern | Example |
| --- | --- | --- |
| Feature | `feat/<role>-<topic>` | `feat/b-query-rewrite` |
| Bug fix | `fix/<topic>` | `fix/router-retrieval-count` |
| Documentation | `docs/<topic>` | `docs/evaluation-results` |
| Tests only | `test/<topic>` | `test/router-table` |
| Tooling, CI | `chore/<topic>` | `chore/ci-cache` |

`<role>` is the lowercase role letter `a` to `e`. Use short, hyphenated topics.

## 4. Commit messages and PR titles

Use [Conventional Commits](https://www.conventionalcommits.org/). Write a short imperative summary. The scope is the module you changed:

```
feat(retrieval): add per-facet query rewrite
fix(graph): stop review loop when revision_count reaches 2
test(graph): cover every routing table row
docs(evaluation): record Recall@3 with and without rewriting
chore(ci): cache pip downloads
```

Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `perf`.
Scopes: `planner`, `retrieval`, `writer`, `reflection`, `graph`, `state`, `models`, `llm`, `search`, `kb`, `ui`, `eval`, `ci`, `docs`.

The squash merge turns the **PR title** into the commit on `main`, so the PR title must follow this format too.

## 5. Pull requests

- **Keep them small.** One task, one PR. Aim for a PR another person can review in about 15 minutes. Small PRs are the main defence against merge conflicts in shared files.
- **Fill in the template.** It contains the definition-of-done checklist.
- **Link the issue** with `Closes #<n>`, so it closes on merge.
- **Use draft PRs** for work in progress. They run CI and show your direction early.
- **Update your branch** when `main` moves, with the **Update branch** button or with:
  ```bash
  git fetch origin && git rebase origin/main && git push --force-with-lease
  ```
  Force-pushing is fine on your own feature branch. It is never allowed on `main`.

### Special pull requests

| Kind | Label | Extra rule |
| --- | --- | --- |
| Change to a frozen interface (`finsight/models.py`, `finsight/state.py` or any contract in [docs/INTERFACES.md](docs/INTERFACES.md)) after M1 | `interface-change` | Needs approval from **Role E and every owner who uses that interface**, not just one reviewer. Explain why and list the affected modules. |
| Change to a prompt in `finsight/prompts/` | `prompt-change` | Record **why** in the PR description. Prompt changes affect other agents. Include a before/after example output when you can. |
| After the code freeze (Sat 12 Dec, 9:00 PM) | — | Bug fixes and docs only. No new features. |

## 6. Reviewing

- **Everyone reviews at least one PR a day from another role.**
- Review within a few hours during the build window, because a waiting PR blocks someone.
- Check the PR against:
  - the interface contract in [docs/INTERFACES.md](docs/INTERFACES.md);
  - the routing rules and limits in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (if the graph changed);
  - tests that cover the change and use the `FakeLLM`, not the real model;
  - privacy (NFR-06): no external API calls during a run, no question written to disk;
  - the module's Markdown doc, updated in the same PR.
- Use **Request changes** only for real problems. Prefix optional points with `nit:`.
- The author resolves each conversation after addressing it. Every conversation must be resolved before merge.

## 7. Merging

- **Role E (integration lead) merges** approved, green pull requests. The design (section 14) gives "merges and release tags" to Role E, so one person knows what reached `main` and in what order.
- So Role E does not become a bottleneck: if Role E has not merged an approved, green PR within about two hours during the build window, the author may squash-merge it and tell Role E. This does not apply to `interface-change` PRs. Only Role E merges those.
- Always use **Squash and merge**, and check that the final commit title follows section 4.
- After a merge, everyone working on a branch that touches the same files should update it from `main`.

## 8. Issues, labels and milestones

| Label | Meaning |
| --- | --- |
| `role-a` … `role-e` | Which role owns the task |
| `interface-change` | Touches a frozen interface; needs the extra approvals in section 5 |
| `prompt-change` | Changes an agent prompt |
| `blocked` | Waiting on another task or decision; say on what in a comment |
| `bug`, `documentation`, `enhancement` | Standard GitHub labels |

Milestones match [docs/ROADMAP.md](docs/ROADMAP.md): **M0 Kickoff** (Wed 9 Dec), **M1 Foundations** (Thu 10 Dec), **M2 Working agents** (Fri 11 Dec), **M3 Integration and freeze** (Sat 12 Dec), **M4 Test and document** (Sun 13 Dec).

## 9. Continuous integration

GitHub Actions runs two required checks.

**`lint-and-test`** (`.github/workflows/ci.yml`) runs on every pull request and on every push to `main`:

1. a guard that fails if a `.env` file is committed;
2. `ruff check .` and `ruff format --check .`;
3. `pytest`, which skips tests marked `@pytest.mark.llm`.

**`pr-title`** (`.github/workflows/pr-title.yml`) checks that the PR title follows Conventional Commits (section 4).

Tests use a **`FakeLLM`** that returns fixed JSON, so CI never needs a GPU or a running model. Tests that need the real model are marked `@pytest.mark.llm` and run locally with `pytest -m llm`.

Before pushing, run the same checks locally:

```bash
ruff check . && ruff format --check . && pytest
```

## 10. Definition of done

A task is done when **all** of these are true:

- [ ] The code follows the interface contract in [docs/INTERFACES.md](docs/INTERFACES.md).
- [ ] Unit tests exist and pass, and CI is green.
- [ ] The module's Markdown document is updated.
- [ ] Another role has reviewed and approved the pull request.
- [ ] No secrets, API keys or personal data are committed. Settings come from `.env`, and only `.env.example` is in the repository.

## 11. Shared team rules

- Roles A to D build against the frozen interfaces and use stubs or the `FakeLLM` until the real parts are ready.
- **Evening integration check** (Role E, 15 minutes, 10 to 12 December): pull `main`, run all test cases, post the list of blockers.
- Anyone who changes a prompt records the reason in the pull request.
- Every role owns code, its tests and its Markdown documents. Nobody only writes documents.

## 12. Releases

Role E creates the release tags on `main`:

| Tag | When |
| --- | --- |
| `v2.0-rc` | Code freeze, Saturday 12 December 2026, 9:00 PM |
| `v2.0` | Submission, Sunday 13 December 2026 |

```bash
git switch main && git pull
git tag -a v2.0-rc -m "FinSight AI v2.0 release candidate (code freeze)"
git push origin v2.0-rc
```

## 13. Roles

| Role | Builds | Tests and evaluation | Documents |
| --- | --- | --- | --- |
| **A. Planner and knowledge base** | `agents/planner.py` and prompt; facet schema and scope rules; `kb/ingest.py`; `kb/store.py`; the FCAC snapshot | Planner unit tests; Case 5 (out of scope) | `docs/agents/planner.md`, `docs/KNOWLEDGE_BASE.md` |
| **B. Retrieval and evaluation** | `agents/retrieval.py` and prompts; `tools/search.py` (TF-IDF); evidence cap | Labelled relevant chunks; `eval/run_eval.py`; Recall@3 with and without rewriting | `docs/agents/retrieval.md`, `docs/EVALUATION.md` |
| **C. Writer and model serving** | `agents/writer.py` and prompt; `llm/client.py`; Ollama setup on the laptop; Colab notebook; JSON repair | Writer unit tests; Case 1; latency measurements | `docs/agents/writer.md`, `docs/SETUP.md`, `docs/COST.md` |
| **D. Reflection and quality** | `agents/reflection.py` and prompt; issue types; verdict schema | Seeded defective drafts; Cases 2 and 3; reviewer false-approval rate; NFR results table | `docs/agents/reflection.md`, `docs/TESTING.md`, `docs/NFR.md`, `docs/RESPONSIBLE_AI.md` |
| **E. Orchestration, UI and integration lead** | `state.py`; `graph.py` (nodes, routers, limits, checkpointer); release and limitation nodes; Streamlit app | Router unit tests; Case 4; end-to-end runs; merges and release tags | `README.md`, `docs/ARCHITECTURE.md`, `docs/INTERFACES.md`, `CONTRIBUTING.md`, `docs/ROADMAP.md`, `docs/RISKS.md` |

Code owners for each path are listed in [`.github/CODEOWNERS`](.github/CODEOWNERS). Fill in GitHub handles once roles are chosen.

## Part E verification handoff

Run the standard CI commands and the real-model case/evaluation commands in
[`docs/PART_E_VERIFICATION.md`](docs/PART_E_VERIFICATION.md). Use only the built-in synthetic
questions in saved evaluation files. A successful CI run is not proof of real-model quality.
Record unresolved blockers, ask the relevant role owners to approve, and tag only the reviewed
commit. Do not backdate freeze or submission evidence.

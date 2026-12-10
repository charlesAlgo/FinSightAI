<!--
PR title must follow Conventional Commits, e.g. "feat(retrieval): add per-facet query rewrite".
It becomes the commit message on main (squash merge).
-->

## What and why

Closes #

## Role

<!-- A, B, C, D or E -->

## How I tested it

<!-- Commands run, test names, and for real-model changes the case(s) run with `pytest -m llm` and what happened. -->

## Definition of done

- [ ] Follows the interface contract in `docs/INTERFACES.md`
- [ ] Unit tests exist and pass, using the `FakeLLM` (no real model needed in CI)
- [ ] The module's Markdown document is updated
- [ ] No secrets, API keys or personal data committed; settings come from `.env`
- [ ] Privacy (NFR-06): no external API calls during a run, no question written to disk
- [ ] PR title follows Conventional Commits

## Interface change (only if labelled `interface-change`)

<!--
Which contract or schema in models.py / state.py changes, and why?
Which modules and owners are affected? Each of them, plus Role E, must approve.
-->

## Prompt change (only if labelled `prompt-change`)

<!--
Why the prompt changed, and a before/after example output if possible.
Prompt changes affect other agents.
-->

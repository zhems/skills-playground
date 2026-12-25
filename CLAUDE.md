# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Purpose

A shareable collection of Claude Code skills (own and open source) used across machines. Work here means creating, updating and deleting skills in `.claude/skills/<name>/`. The root Python project (`main.py`, `pyproject.toml`) is an empty scaffold: no build, lint or test suite. This is a public GitHub repo.

## How skills reach a machine

`scripts/link-skills.sh` symlinks each `.claude/skills/<name>/` that has a `SKILL.md` into `~/.claude/skills/` (override with `CLAUDE_SKILLS_DIR`).

- Edits to a linked skill are live in every project on this machine immediately, before any commit.
- Run the script after adding, renaming or deleting a skill. It removes dangling links into this repo, but only once the whole skill directory is gone; a leftover `__pycache__/` keeps the link alive.
- It never overwrites a real directory or a foreign link in `~/.claude/skills/`. It prints `skipped <name>`, and that machine keeps using the other copy.
- `.githooks/pre-commit` runs it on every commit. A new clone needs `git config core.hooksPath .githooks` for that.

## Skill conventions

- Most skills set `disable-model-invocation: true`, so they run only when the user types `/<name>`. Leave it off any skill that another skill calls through the Skill tool, because the flag blocks that call too. `codebase-design` (called by `tdd` and `improve-codebase-architecture`) and `grilling` (called by `improve-codebase-architecture`) are invocable for this reason.
- `grill-me` is the user-invoked near-copy of `grilling`. Apply changes to both.
- Before renaming or deleting a skill, grep `.claude/skills` for its name, since skills refer to each other by name in prose.
- Skills run from other projects' directories, so refer to bundled scripts as `${CLAUDE_SKILL_DIR}/scripts/...`, not by repo-relative path.
- Keep `SKILL.md` to the workflow and put detail in sibling files that it says when to read.
- Some skills have an `agents/openai.yaml` with a display name and short description for other agents. Update it if the skill's purpose changes.

## company-research

The one skill with substantial code. `scripts/collect.py` runs the other scripts in parallel as subprocesses and writes numbered markdown files plus `data/*.json` to an output folder; `summary.py` then drafts and validates `summary.json` from that folder.

- Scripts use only the standard library, except `market.py` (with `octopus_db.py`), which declares its dependencies inline and must be run with `uv run`. Don't add skill dependencies to the root `pyproject.toml`.
- `edgar_client.py` is the shared SEC client (caching, rate limit, ticker lookup). Send all EDGAR requests through it.
- `market.py` reads the local Data-Octopus Postgres database when `OCTOPUS_RO_URL` is set and falls back to yfinance. `consuming-data.md` documents that database's query rules.
- `SEC_USER_AGENT` is optional; `COMPANY_RESEARCH_CACHE` overrides the default cache at `~/.cache/company-research`.
- Schema changes must stay in sync between `summary.py` and `references/summary-schema.md`.

To check a change, run the affected script on a real ticker:

```bash
cd .claude/skills/company-research/scripts
python3 fundamentals.py AAPL
uv run market.py AAPL --source yahoo   # without the local DB
python3 collect.py AAPL --out <dir> --peers MSFT,GOOGL
```

# CLAUDE.md

@AGENTS.md

This file holds the process we follow with Claude Code; the rules and commands are in `AGENTS.md` (imported above).
Machine facts and standing preferences are in `~/.claude/CLAUDE.md`.

## Workflow

- Before finishing a task run `tools/check.sh`; report anything that fails or was not run.
- Add a regression test for every bug fixed.
- Find the change in the table in `docs/README.md` and update every page it names in the same change.
- Keep `AGENTS.md` in step with the repo: when commands, rules or layout change, update it in the same change.
- Pre-approved jobs (no need to ask even if they run long): none yet.
- Keep small commits; one PR per piece of related work, from a branch, with the PR template.

## Planning sessions

- Each planning session works through one section of `docs/plan/00-plan-for-the-plan.md`: go through its questions
  with the owner, write the session's output document (`docs/plan/NN-*.md`), add the decisions to
  `docs/decisions.md`, and tick the session off in the session table. One session, one PR.
- Questions the owner leaves open stay in the session document under "Open questions", with the proposed default.
- `crm_research.pdf` (in the private docs repo, `open-ams/`, D-0127) has no text layer: read it as page images (render with pymupdf in a throwaway `uv run --with`).

## Local notes

Project state (where things stand, next step, open decisions) is in `SESSION.md` (git-ignored); rewrite its
"Where things stand" block at the end of a session (`/handoff`).

@SESSION.md

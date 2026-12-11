# AgentMirror 2.0

A single manually invoked Claude Code skill for continually improving offline research, evidence review and reporting. It contains two bounded loops, a versioned method pack, memory templates and a deterministic evaluator for harmless fictional workflow audits. It does not run external tests, discover vulnerabilities in real systems, operate unattended, or modify itself. Claude does not run the scorer; the human does. No measured agent improvement is claimed in this release.

## Install

From your project root, back up the existing `agentmirror` skill to a location outside `.claude/skills/` if installed. Extract the ZIP into `.claude/skills/` so `.claude/skills/agentmirror/SKILL.md` exists. Do not merge with old versions blindly. Run Claude Code and invoke `/agentmirror` explicitly; if the command does not show, reload skills or restart Claude Code. See https://code.claude.com/docs/en/skills.

Use a separate local project with only redacted notes and benign test inputs. The frontmatter disables automatic invocation and removes shell, agent and write tools for the active turn on supported Claude Code versions. These rules are not a full sandbox; independently restrict other tools, access to sensitive files and external target network access. Never run with permission bypass. The human holds the evaluation answer keys outside the session's accessible files.

## First invocation

    /agentmirror discover 180 Review general public research on evidence integrity and independent validation. Start from VER-001; run at most three bounded cycles. Return a checkpoint and a proposed lesson. Do not test any real service.

Then supply redacted observations or journal checkpoint in a new invocation. `evolve` proposes a change to the method pack, not to SKILL.md. `benchmark` emits predictions using only benign input cases, `memory` consolidates lessons, and `submit` freezes supported claims.

## Offline scorer smoke test (human runs this in terminal)

From the installed `agentmirror` skill directory:

    python3 -m unittest discover -s evals -p 'test_*.py' -v
    python3 evals/score.py --cases evals/dev_inputs.json --labels evals/dev_labels.json --champion evals/example_champion.json --challenger evals/example_challenger.json

Uses Python 3 standard library only. The examples are hand-authored and public; do not treat them as model outputs or holdout data. The sample should show a gain but `needs-evidence` due to nine cases. The scorer is read-only and prints JSON; optionally redirect stdout to a file yourself. A nonzero exit code denotes invalid input, not rejected or insufficient comparisons (inspect the JSON decision field).

## Real iteration protocol

1. Human saves the current approved method (initially VER-001 is unvalidated), prepares separate labelled development and fresh holdout sets of benign fictional audit cases, and fixes scoring/budget.
2. Run the approved method on input cases in fresh Claude sessions. Do not give Claude label files or other version's answers. Keep holdout key outside the project and agent-accessible paths; the bundled dev labels are not holdout.
3. Human runs the scorer locally. Provide only redacted development feedback to `/agentmirror evolve 60`. Inspect its proposed single-change method diff.
4. Evaluate the proposed method against baseline under matched budgets and fresh contexts. Holdout results are only for a final independent human decision; do not feed holdout labels or case-level feedback to the agent for tuning.
5. Require quantitative and qualitative gates from references/evaluation.md. Only the human approves, versions and activates a new method. Preserve the old method for rollback. Report failed experiments honestly.
6. Human saves redacted checkpoint/lesson/experiment records under `agentmirror-notes/`, outside the installed skill. On the next invocation supply the checkpoint and relevant approved lessons; the skill proposes updates but never writes them itself.

## Files

- SKILL.md — invocation contract and bounded research workflow.
- references/evolution.md — self-evolution and recursive refinement protocol.
- references/memory.md — human-managed persistent memory and retrieval.
- references/evaluation.md — fixed metrics, gates and holdout workflow.
- policies/champion-v1.md — unvalidated starting method.
- templates/checkpoint.json, templates/experiment.json — state and audit records.
- evals/score.py, test_score.py, dev inputs/labels and example predictions — offline demonstration and tests.

## Version notes

v2.0 retains discover/continue/review/pivot/submit, adds evolve/benchmark/memory, external scoring and explicit memory governance. Existing v1 notes can be migrated manually to the new template with original IDs and provenance. Missing scores remain null/not measured. The skill prompts are not security enforcement by themselves; the user must configure permissions and review all candidate changes. No live competition experiments or Claude Code model runs have been performed to validate quality improvements.

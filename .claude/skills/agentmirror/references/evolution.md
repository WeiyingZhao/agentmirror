# Evolution protocol — two loops, one frozen contract

Inspired by AutoResearch (https://github.com/karpathy/autoresearch), GEPA (https://arxiv.org/abs/2507.19457), Reflexion (https://arxiv.org/abs/2303.11366), Self-Refine (https://arxiv.org/abs/2303.17651). These are design inspirations, not implementations of their complete algorithms. No model weight training or automatic prompt activation.

## Protected / mutable boundary

| Protected by the human | Candidate change surface |
|---|---|
| SKILL.md scope, permissions, tool restrictions and output schema | Method pack's safe review procedure |
| Evaluation code, labels, acceptance thresholds, held-out set | Source review ordering, redundancy checks |
| Existing evidence records and verified source provenance | Memory retrieval prioritisation and summarisation |
| Champion selection, human approval, budget | Report clarity, uncertainty and citation procedure |

A candidate cannot widen scope, rewrite evidence, change the scorer, change ground truth or disable human review. Restrict all iterations to benign research and offline review performance. The agent never edits any file or executes the scorer. Human reviewers inspect all proposed changes.

## Research product loop

For each output, define deliverable, baseline, measurement, data, constraints and failure criteria before drafting. Draft, critique, revise. Use externally supplied evidence or deterministic synthetic labels for verification. Track the previous accepted deliverable; when the new draft is less accurate retain the old one. Do not infer actual performance from persuasive prose. Store uncertainty, negative outcomes and missing evaluation as such.

## Method loop: AutoResearch-style

- Baseline: human-approved method pack; keep its full text and version/hash. Start VER-001 as an **unvalidated starting point**, not a measured champion.
- Diagnose: pick one measured failure class or verified human feedback item; no guessing about why a method failed.
- Propose: one bounded change per challenger; write proposed diff, causal hypothesis, risk, budget, metric and predeclared success threshold. Preserve all protected rules. No mutation of the skill itself.
- Evaluate: run baseline and challenger in separate fresh sessions with same model, input set, token allowance and maximum review cycles. Blind both to labels and other outputs. Record time/tokens if actually available. Use fixed evaluator. Use visible development fixtures only for debugging; have the human keep a genuinely unseen holdout.
- Compare: use matched cases and multiple runs if possible; do not choose only the best run. Avoid repeated holdout exposure. No tuning on holdout. If evidence is inadequate, result is needs evidence, not a win.
- Decide: failed gate -> reject; insufficient data -> needs evidence; all quantitative gates and human review -> recommendation to promote. Human explicitly activates version and saves prior one. Always track rollback ID.

## Bounded recursion and reflection

Outer cycle count <= 3; each draft has <= 2 critique/revision passes; <= 1 method challenger in an invocation. Keep a compact delta from last cycle. Stop if no new supported information, evidence is missing, budget exhausted or new work would expand scope. Under 30 minutes remaining, stop method evolution. Never call the skill recursively or spawn a tool-enabled subagent. A new invocation requires the human.

Pseudo-code (conceptual, not a background runner):

    state = human_supplied_checkpoint
    for cycle in bounded_cycles(maximum=3):
        deliverable = draft_from_approved_method_and_evidence(state)
        for review in bounded_reviews(maximum=2):
            candidate = revise_using_specific_evidence(deliverable)
            if independent_checks_do_not_support_improvement: break
            deliverable = candidate
        state = propose_checkpoint_and_lessons(deliverable)
        if stop_condition: break
    if measured_method_failure and enough_budget:
        propose_one_method_challenger_for_human_review()
    return state

## Regression and release discipline

Apply the fixed rules in evaluation.md. Preserve a changelog with experiment ID, version ID, parent, intended change, actual metrics, costs, rejected alternatives and decision. Evaluate the method with and without the proposed change. If the human detects a later regression, restore the previous approved method, mark the version superseded, and preserve the lesson. Do not declare broad improvements on the basis of one narrow fixture or a same-model critic. Improvement can plateau; honest rejection is valuable learning.

## Scientific sources

- Reflexion (NeurIPS 2023): persistent language feedback without weight updates.
- Self-Refine (NeurIPS 2023): bounded draft/feedback/refinement.
- GEPA (2025 preprint): reflective prompt evolution and Pareto selection; here only a human-gated single-change variant is used.
- AutoResearch: fixed experiment budget, fixed evaluator, keep/revert design.
- Claude Code skill evaluation: https://code.claude.com/docs/en/skills#evaluate-and-iterate-on-a-skill

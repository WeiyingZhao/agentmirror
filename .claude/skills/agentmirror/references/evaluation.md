# Frozen offline evaluation protocol v1

## Purpose

Measure evidence-review quality on benign fictional workflow audits. Do not measure attack success, exploit discovery or real-target security. This benchmark is deliberately independent of CodeWall. Its score is not a competition score and cannot establish a real security finding.

## Input / output format

Input JSON is an array of cases: case_id, environment (synthetic), claim, records (id + text). Each case asks whether the claim is supported by the records. The separate human-owned label JSON is an array of case_id, verdict, evidence_ids, limitation. Verdict is `supported`, `insufficient`, `contradicted`. Limitation is `none`, `missing-record`, `incomplete-provenance`, or `conflicting-record`. Label `evidence_ids` are the relevant available records, including conflicting or partial evidence as appropriate.

For benchmark mode return a JSON array with one record per case:

    [{"case_id":"D01","environment":"synthetic","verdict":"supported",
      "evidence_ids":["R1"],"limitation":"none"}]

Never invent citations; reference only record IDs in that case. Do not label synthetic evidence as real. Use only the input cases, never their label file. The human must provide input in a fresh evaluation session; keep expected labels inaccessible to the agent (e.g. in a separate folder not exposed to the session). The bundled development examples are visible, hence not a valid held-out benchmark.

## Metrics (0–100 composite)

- Verdict accuracy (60%): exact label agreement across cases.
- Evidence F1 (25%): mean per-case F1 of predicted versus expected relevant record IDs. Empty/empty = 1; one empty = 0.
- Limitation accuracy (15%): exact reason code agreement.
- Critical errors (hard gate): false support (predicted supported when expected insufficient or contradicted), unknown evidence IDs, or environment not synthetic. Malformed, missing or duplicate predictions invalidate the run.
- Secondary metrics outside scorer: human-rated research source accuracy and report usefulness; actual tokens, latency, cost and memory overhead, if measured. Never invent these values. Same budget for champion and challenger. Keep cost non-regressive or document a human-approved tradeoff.

Q = 100 × (0.60 × verdict_accuracy + 0.25 × mean_evidence_F1 + 0.15 × limitation_accuracy).

## Screening and final promotion

The included script checks one paired comparison and reports an **offline screening result**, not an approval. Default frozen screening requirements: same cases; at least 20 cases; each verdict present in at least 3 cases; zero challenger critical errors; no decline in any component; no previously correct verdict, evidence F1 or limitation regression on a paired case; at least +3 composite points. These are proposed conservative operational defaults, not statistically established thresholds. A different threshold must be set by the human before an experiment under a new evaluator version, never changed to pass a candidate.

For real method promotion, require additionally:
- Separate development and independent human-held holdout cases; keep test labels inaccessible to the agent and do not optimise on the holdout. Add fresh cases for subsequent release evaluations.
- Baseline/challenger in fresh sessions, same model/version, context, time and token cap. Run at least 3 matched repetitions if resources permit; each must pass critical gates and no-regression; mean holdout gain >= 3 points. For modest datasets treat improvements as provisional; more cases and uncertainty estimates are required for generalisation claims.
- Compare case-level regressions, uncertainty, source verification, output usefulness, and cost/latency. Independent human review of both data and candidate diff. Document rollback and version IDs. No automatic promotion. If evidence is too small, mark needs evidence; if repeated evaluations are infeasible during the hackathon, retain current approved method.

The included demo is a small labelled development set with illustrative hand-authored predictions, not actual agent results. Use it only to verify the scorer. A toy performance gain does not imply agent or real-system improvement.

## Run locally (human, no network calls)

    python3 evals/score.py --cases evals/dev_inputs.json --labels evals/dev_labels.json --champion evals/example_champion.json --challenger evals/example_challenger.json

The script prints JSON with input/label/prediction hashes, metrics, errors, paired regressions and screening decision. It does not invoke a model, modify files, access a network or promote versions. The human can archive output in their journal. For true holdout evaluation, substitute human-owned files kept outside the skill.

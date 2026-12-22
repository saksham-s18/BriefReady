# Evaluation

**On new briefs, the current code wrongly confirmed 20 of 62 unsupported proposals (32%).** It also flagged 34 of 76 well-supported ones as unclear (45%) and found none of the 6 real contradictions. The zero-error target is met only on briefs the rules were tuned on. Confirmed items must be checked by a human.

## What is measured

Each case is a client brief with proposals that an extraction model might make, some of them wrong, and a label for each. The proposals are fixed, so this measures the firewall, the contradiction rules and the decision rules. **It does not measure a live model.**

- **Unsupported confirmation**: marked `CONFIRMED`, although the client did not firmly say it. This is the dangerous error. Target: zero.
- **False unclear**: marked `UNCLEAR`, although the client did say it. This costs the freelancer time. It is reported too, because marking everything unclear would reach zero on the first measure.

## Results

### Unseen briefs, each set scored once

| | Set 1, earlier rules (28 briefs) | **Set 2, current rules (28 briefs)** |
|---|---|---|
| **Unsupported confirmations** | 11/60 (18%) | **20/62 (32%)** |
| - normal briefs | 8/41 | 13/38 |
| - adversarial briefs | 3/19 | 7/24 |
| Confirmed precision | 57/68 (84%) | 42/62 (68%) |
| Confirmed recall | 57/77 (74%) | 42/76 (55%) |
| **False unclear** | 20/77 (26%) | **34/76 (45%)** |
| Contradictions found | 2/6 | 0/6 |
| Reported contradictions that are real | 2/3 | 0/1 |
| Missing decisions found | 138/146 | 110/119 |
| Reported missing decisions that are real | 138/187 | 110/221 |
| Project type inferred | 26/28 | 22/28 |
| Evidence offsets valid | 334/334 | 284/284 |
| Same result in 5 runs | 28/28 | 28/28 |

Set 2 uses freer language, so the columns show how much the result depends on the briefs. They do not show that the later changes made things worse.

### Briefs the rules were tuned on

These show that known cases stay fixed. They say nothing about new briefs.

| | Set 1 after fixes | Development set (54 briefs) |
|---|---|---|
| Unsupported confirmations | 0/60 | 0/131 |
| False unclear | 12/77 | 9/170 |
| Contradictions found | 6/6 | 9/9 |

### Simple alternatives

| Method | Set 1 | Set 2 |
|---|---|---|
| Accept every proposal | 60/60 | 62/62 |
| Accept a proposal if its quote occurs in the brief | 58/60 | 61/62 |
| BriefReady, unseen | 11/60 | 20/62 |

Unsupported confirmations; lower is better. Neither alternative is a language model. A comparison with a plain model prompt has not been made.

Stored in `backend/evaluation/results/`: `blind_first_run.json`, `blind_2_first_run.json`, `blind_after_fixes.json`, `development.json`.

## What still gets through

From the failures on set 2:

- **Someone else's idea**: "Jonas would love Polish for recruiting", "She also pushed for stickers".
- **Taken back in a later sentence or message**, outside the quoted sentence.
- **A date for something else**: the closing date for quotations, or the date a grant must be spent.
- **Pasted text the client distances themselves from.**
- **Conflicts far apart** in the brief, worded differently each time.

Hand-written rules do not generalise well to these. The suggested next step is a second model call that reads the whole brief and may only *downgrade* an item to unclear, never confirm one. The rules would stay as the first gate.

## How the data was used

1. An AI agent that did not see the code wrote and labelled the development set. The first run, before any tuning, gave 26/131 unsupported confirmations. The rules were then tuned on this set.
2. A second agent, which also did not see the code, wrote set 1. It was scored once. Its failures were then fixed, each with a test in `backend/tests/test_blind_regressions.py`.
3. The rules were frozen, a third agent wrote set 2 in the same way, and it was scored once. One rule has changed since: budgets in different currencies now count as a conflict. That left every number on this page the same. Its failures have been read, so any later change needs a new unseen set.

## Limits of this evaluation

- The labels were written by AI agents. No humans annotated them, so there is no agreement figure.
- The labels of seven proposals in set 2 are debatable according to their own author (U05-5, U08-2, U15-2, U17-1, U18-2, U24-5, U26-4). They were scored as labelled.
- The sets are small, English only, and invented rather than taken from real clients.
- Not measured: a live model, cost, whether freelancers find the questions useful, and time saved.

## Reproduce

```bash
cd backend
python scripts/run_evaluation.py evaluation/dataset.jsonl
python scripts/run_evaluation.py evaluation/dataset_blind_2.jsonl
```

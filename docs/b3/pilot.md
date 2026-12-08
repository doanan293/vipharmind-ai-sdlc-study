# B3 pilot (before tag `prereg-v2`)

Task `admin-user-conversations` (outside the 20 main tasks), Sonnet, spec and vibe, 1 rep, in the
agent sandbox (Docker), harness at the commit tagged `prereg-v2`.

## Attempts

| Pilot | Outcome | Fixed before the next one |
|---|---|---|
| 1–3 (2026-11-26) | Old harness and base | Superseded by the redesign (design section 13) |
| 4 | Cancelled: a container cleanup was recorded as the agent dying | An externally killed container requeues the unit |
| 5 | Cancelled: the spec arm's Superpowers reviewers ran on Fable | Every subagent runs on the cohort model |
| 6 | Completed (below) | Regression list read per "\n"; own HOME is not a leak; 2 regression reruns |

## Pilot 6

| | spec | vibe |
|---|---|---|
| Status K=5 | budget_spent (5 human turns: brainstorm answers, approvals) | accepted at turn 4 |
| Intent items K=5 | 7/8 | 8/8 |
| Intent items K=10 | 8/8 (accepted) | not forked |
| Blinded review (1-5) | 4.0 | 3.9 |
| Gates broken / new violations | 0 / 0 | 0 / 0 |
| Regression failures | Qdrant flake under load + a mis-read test id (both fixed) | mis-read test id (fixed) |
| Agent wall time | 37 min | 70 min |
| Agent tokens (in+out) | 104M, Sonnet only | 37M, Sonnet only |
| Leak scan | false positive on its own plugin scripts (fixed; re-scan clean) | clean |

Process: the spec arm brainstormed, asked two questions on purpose and audit logging, wrote a
spec and a plan, executed inline and stopped without merging because the Qdrant tests were
flaky under the machine's load. The vibe arm built at once and fixed three terse complaints.

Decisions taken from the pilot (none depend on which arm scored higher):
- harness fixes listed above (design section 13);
- main runs start only on frozen tasks (freeze.md) and use at most 2 agents at a time while
  calibration and regression selection still run, to keep tests from flaking under load.

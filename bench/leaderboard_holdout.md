# DataHub-Agent-Bench — held-out generalization

Unseen pattern families (stale external source; defect introduced mid-pipeline) the
model was **not** trained on — a true generalization probe.

| Solver | Overall | freshness/holdout | quality/holdout |
| ------ | ------- | ----------------- | --------------- |
| agentsmeristem-7b (holdout) | 100% | 100% | 100% |
| deterministic (signal-only) | 50% | 0% | 100% |

**What it shows:** the signal-only rule collapses on the stale-external-source pattern
(0%) — no stage lags its internal upstream, so there's no boundary to find. The
fine-tuned 7B, trained only on the *other* noisy patterns, still solves both held-out
families, so it learned to *read and apply the context*, not just memorize its two
training templates.

**Honest caveat (do not oversell this):** in these synthetic scenarios the DataHub
glossary text is fairly explicit — it often names or strongly points to the culprit
stage (e.g. "the external feed is the root cause"). So part of the task reduces to
"read the glossary and extract the named entity", which any capable model generalizes
to trivially. The 100% therefore shows that **context is necessary and learnable into a
small local model** (the signal-only rule can't touch these), but it is **not** evidence
of hard multi-step reasoning. To harden the benchmark: give the glossary only the *rule*
(e.g. "weekly-SLA lags are normal") without naming the culprit, forcing the model to
apply it to the raw signals; and add real-DataHub cases (`real_scenarios.py`).

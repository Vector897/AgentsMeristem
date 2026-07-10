# Upstream contribution

This skill was contributed to the official DataHub skills registry as **`datahub-triage`**:

- PR: https://github.com/datahub-project/datahub-skills/pull/32
- Repo: https://github.com/datahub-project/datahub-skills

## Relationship to AgentsMeristem

The skill and the product are two altitudes of the same idea — lineage-native
root-cause triage — and they complement each other:

- **`datahub-triage` (the skill)** teaches *any* agent to localize a failure using
  **catalog-level signals** available through DataHub's own CLI/GraphQL: lineage,
  health, assertions, incidents, operations. It works with nothing but the DataHub
  tools, which is why it belongs upstream.
- **AgentsMeristem (the product)** goes a level deeper: it probes the **actual
  warehouse data** (max timestamps, defect predicates) to catch the exact cases the
  skill flags as its "metadata blind spot" — freshness and quality issues that are
  invisible in the catalog because every stage reads "ingested now." It ships the
  same workflow as a deterministic engine + MCP tool + benchmark.

In short: the skill is the DataHub-native baseline we gave back to the community; the
product is the data-level extension. The skill's Step 4 fallback ("when metadata is
clean but the symptom is real, check the data") is exactly where AgentsMeristem takes
over.

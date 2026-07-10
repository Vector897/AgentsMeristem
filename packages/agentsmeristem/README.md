# agentsmeristem (core + SDK)

The shared lineage-reasoning core, importable by any Python agent (LangChain, Google ADK, custom).

```python
from agentsmeristem import RootCauseEngine

engine = RootCauseEngine(gms_url="http://localhost:8080", model="http://localhost:8000/v1")
result = engine.trace_root_cause(
    target_urn="urn:li:dataset:(urn:li:dataPlatform:snowflake,revenue_dashboard,PROD)",
    symptom="dashboard is empty since this morning",
)
```

Four methods, matching [`docs/interfaces.md`](../../docs/interfaces.md):
`trace_root_cause`, `assess_impact`, `trace_provenance`, `record_finding`.

> Status: scaffold. Methods return `status="stub"` results so the agent → engine
> path is exercisable now; real logic lands in W1.

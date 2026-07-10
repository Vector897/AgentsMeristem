# agentsmeristem-mcp

Plug AgentsMeristem into **any MCP host** — Claude Desktop, Cursor, Cline, Goose, Copilot Studio. This is the "any agent can use it" surface.

## Install & run

```bash
pip install agentsmeristem-mcp
DATAHUB_GMS_URL=http://localhost:8080 agentsmeristem-mcp
```

## Add to an agent (one block)

Claude Desktop / Cursor (`mcp` config):

```json
{
  "mcpServers": {
    "agentsmeristem": {
      "command": "agentsmeristem-mcp",
      "env": {
        "DATAHUB_GMS_URL": "http://localhost:8080",
        "DATAHUB_GMS_TOKEN": "<optional-pat>",
        "MERISTEM_MODEL": "http://localhost:8000/v1"
      }
    }
  }
}
```

That is the whole integration. The agent now has four tools:

| Tool | Read/Write | Use |
|---|---|---|
| `trace_root_cause` | read | symptom → upstream root cause |
| `assess_impact` | read | before a change → what breaks |
| `trace_provenance` | read | asset/model → its sources |
| `record_finding` | **write** | diagnosis → DataHub incident + structured properties |

> Status: scaffold — tools return `status="stub"` until the engine is wired (W1).

# Setup

Local dev: bring up DataHub OSS, load the demo datapacks, install the packages, wire the MCP server.

## 1. DataHub OSS (Docker)

```bash
pip install acryl-datahub
datahub docker quickstart          # pulls the stack (ES, Kafka, MySQL, GMS, frontend)
# UI: http://localhost:9002  (datahub / datahub)   GMS: http://localhost:8080
```

Needs Docker running and ~8 GB RAM free. Tear down with `datahub docker nuke`.

## 2. Load demo datapacks

```bash
datahub datapack load showcase-ecommerce   # 1,049 entities, cross-platform lineage
datahub datapack load bootstrap            # lightweight starter
# Hackathon packs (confirm exact names in #agent-hackathon Slack):
#   datahub datapack load nyc-taxi          # freshness track
#   datahub datapack load healthcare        # quality track
```

Time-shifting keeps data "fresh"; use `--no-time-shift` to preserve planted freshness issues.

## 3. Install the packages (editable)

```bash
pip install -e packages/agentsmeristem
pip install -e packages/agentsmeristem-mcp
```

## 4. Run the MCP server

```bash
DATAHUB_GMS_URL=http://localhost:8080 agentsmeristem-mcp
```

Then add the config block from `packages/agentsmeristem-mcp/README.md` to Claude Desktop / Cursor.

## Open questions (ROADMAP W0)
- Exact datapack load commands for nyc-taxi / healthcare (Slack).
- Column-level lineage retrieval shape from OSS `get_lineage`.
- Incident write path: SDK vs GraphQL `raiseIncident`.

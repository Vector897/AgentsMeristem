# Setup

Local dev: bring up DataHub OSS, load the demo datapacks, install the packages, wire the MCP server.

## 1. DataHub OSS (Docker)

```bash
pip install acryl-datahub
datahub docker quickstart          # pulls the stack (ES, Kafka, MySQL, GMS, frontend)
# UI: http://localhost:9002  (datahub / datahub)   GMS: http://localhost:8080
```

Needs Docker running and ~8 GB RAM free. Tear down with `datahub docker nuke`.

**Port conflict:** if you already run a local MySQL on 3306, the mysql container
can't bind and GMS never starts. Remap the host port (container stays 3306 internally):

```bash
DATAHUB_MAPPED_MYSQL_PORT=3316 datahub docker quickstart
```

## 2. Load demo datapacks

**On Windows, load via a Linux container** (see gotcha below):

```bash
bash scripts/load-datapack.sh showcase-ecommerce   # 1,049 entities, cross-platform lineage
```

On Linux/macOS the native CLI works directly:

```bash
DATAHUB_GMS_URL=http://localhost:8080 datahub datapack load showcase-ecommerce --force
```

Only `bootstrap` and `showcase-ecommerce` are in the public registry. The hackathon
packs (`nyc-taxi` freshness, `healthcare` quality) are **not** listed — get the
registry/command from the `#agent-hackathon` Slack.

Time-shifting keeps data "fresh"; use `--no-time-shift` to preserve planted freshness issues.
Don't re-run the same load repeatedly — it creates OpenSearch version-conflict churn
that slows indexing and can make lineage queries time out for a while.

### Windows gotchas (learned the hard way)
- **`KeyError: 'Did not find a registered class for c'`** — the DataHub file source
  parses the `C:` drive letter as a URI scheme. Run ingestion inside a Linux container
  (`scripts/load-datapack.sh` does this via `python:3.11-slim` + `host.docker.internal`).
- **CLI must match the server version** (here `1.5.0.6`); a newer CLI emits aspects the
  older GMS can't parse.
- **MySQL port 3306 conflict** — see §1.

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

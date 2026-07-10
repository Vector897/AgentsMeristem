#!/usr/bin/env python3
"""Drive the AgentsMeristem MCP server the way any MCP host (Claude, Cursor) would.

Spawns the server over stdio, lists its tools, then runs the freshness loop through
the real MCP protocol: trace_root_cause -> record_finding. This is the "any agent can
use it" claim, exercised end-to-end without a GUI host.

Run:
  MERISTEM_DB=/path/to/nyc_taxi_pipeline.db python examples/mcp_client_check.py
"""
from __future__ import annotations

import asyncio
import json
import os

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

MART = (
    "urn:li:dataset:(urn:li:dataPlatform:sqlite,"
    "nyc_taxi_pipeline.main.mart_daily_summary,PROD)"
)


def _payload(result) -> dict:
    """Pull the tool's dict result out of an MCP CallToolResult."""
    if getattr(result, "structuredContent", None):
        sc = result.structuredContent
        return sc.get("result", sc) if isinstance(sc, dict) else sc
    for block in result.content:
        if getattr(block, "type", None) == "text":
            return json.loads(block.text)
    return {}


async def main() -> None:
    db = os.environ.get("MERISTEM_DB", "nyc_taxi_pipeline.db")
    child_env = {
        **os.environ,
        "DATAHUB_GMS_URL": os.environ.get("DATAHUB_GMS_URL", "http://localhost:8080"),
        "MERISTEM_SQLITE_DBS": f"nyc_taxi_pipeline={db}",
    }
    params = StdioServerParameters(
        command="python", args=["-m", "agentsmeristem_mcp.server"], env=child_env
    )

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            print("tools exposed over MCP:", [t.name for t in tools.tools])

            print("\n-> call trace_root_cause")
            r = _payload(
                await session.call_tool(
                    "trace_root_cause",
                    {"target_urn": MART, "symptom": "report is stale", "max_hops": 5},
                )
            )
            print("   status:", r.get("status"))
            print("   root cause:", r.get("root_cause_urn", "").split(",")[-2] if r.get("root_cause_urn") else "-")
            print("   action:", r.get("suggested_action"))

            if r.get("status") == "diagnosed":
                print("\n-> call record_finding (write-back)")
                w = _payload(
                    await session.call_tool(
                        "record_finding",
                        {
                            "target_urn": MART,
                            "finding": {
                                "root_cause_urn": r["root_cause_urn"],
                                "verdict": r["suggested_action"],
                                "confidence": r["confidence"],
                                "evidence": r["evidence"],
                                "incident_type": "FRESHNESS",
                            },
                        },
                    )
                )
                print("   incident:", w.get("incident_urn"), "| status:", w.get("status"))


if __name__ == "__main__":
    asyncio.run(main())

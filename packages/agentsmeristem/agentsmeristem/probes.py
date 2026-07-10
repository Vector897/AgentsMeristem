"""Warehouse probes — query the *actual data* behind a DataHub dataset.

Freshness incidents are invisible in metadata (every table reads "ingested now");
the only way to catch them is to query the data's own timestamps. In production this
is a Snowflake/BigQuery connector; for the demo the "warehouse" is a SQLite file.

A probe maps a dataset URN to its physical table and returns the max timestamp — the
signal `trace_root_cause` ranks lineage stages by.
"""
from __future__ import annotations

import re
import sqlite3
from typing import Protocol

_DATASET_NAME_RE = re.compile(r"urn:li:dataset:\(urn:li:dataPlatform:[^,]+,([^,]+),[^)]+\)")


def parse_dataset_name(urn: str) -> tuple[str, str] | None:
    """Return (platform_instance, table) from a dataset URN, or None.

    e.g. ...sqlite,nyc_taxi_pipeline.main.staging_trips,PROD) -> ("nyc_taxi_pipeline",
    "staging_trips"). Assumes <instance>.<schema>.<table>; falls back gracefully.
    """
    m = _DATASET_NAME_RE.match(urn)
    if not m:
        return None
    parts = m.group(1).split(".")
    if len(parts) < 2:
        return None
    return parts[0], parts[-1]


class WarehouseProbe(Protocol):
    def max_timestamp(self, urn: str) -> dict | None:
        """Return {"column": str, "max": str} for the table's freshest timestamp, or None."""
        ...


# Built-in quality checks. Each runs only on tables that actually have the column.
QUALITY_CHECKS = [
    {"label": "negative billing amount", "column": "billing_amount", "predicate": "billing_amount < 0"},
    {"label": "null patient name", "column": "name", "predicate": "name IS NULL"},
    {"label": "invalid age", "column": "age", "predicate": "CAST(age AS INTEGER) < 0 OR CAST(age AS INTEGER) > 120"},
]


class SqliteQualityProbe:
    """Scan a table for planted data-quality defects (demo: SQLite-backed).

    Returns the checks that fire (matched > 0). A quality defect propagates unchanged
    downstream, so the root cause is the *deepest upstream* stage that still shows it.
    """

    def __init__(self, db_paths: dict[str, str], checks: list[dict] | None = None) -> None:
        self.db_paths = db_paths
        self.checks = checks or QUALITY_CHECKS

    def scan(self, urn: str) -> list[dict]:
        parsed = parse_dataset_name(urn)
        if not parsed:
            return []
        instance, table = parsed
        path = self.db_paths.get(instance)
        if not path:
            return []
        defects: list[dict] = []
        try:
            conn = sqlite3.connect(path)
            have = {c[1] for c in conn.execute(f'PRAGMA table_info("{table}")').fetchall()}
            total = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            for chk in self.checks:
                if chk["column"] not in have:
                    continue
                matched = conn.execute(
                    f'SELECT COUNT(*) FROM "{table}" WHERE {chk["predicate"]}'
                ).fetchone()[0]
                if matched:
                    defects.append({"label": chk["label"], "matched": matched, "total": total})
        except sqlite3.Error:
            return []
        finally:
            try:
                conn.close()
            except Exception:
                pass
        return defects


class SqliteProbe:
    """Demo probe backed by the static-assets SQLite files.

    db_paths maps a platform_instance to its .db file, e.g.
        {"nyc_taxi_pipeline": r"D:\\...\\nyc_taxi_pipeline.db"}
    """

    # column-name hints in priority order (best signal first)
    _NAME_HINTS = ("trip_date", "date", "datetime", "timestamp", "time", "_at", "day")
    _TYPE_HINTS = ("date", "timestamp", "datetime")

    def __init__(self, db_paths: dict[str, str]) -> None:
        self.db_paths = db_paths

    def _timestamp_column(self, conn: sqlite3.Connection, table: str) -> str | None:
        cols = conn.execute(f'PRAGMA table_info("{table}")').fetchall()  # (cid,name,type,...)
        named = [(c[1], (c[2] or "").lower()) for c in cols]
        for hint in self._NAME_HINTS:
            for name, _ in named:
                if hint in name.lower():
                    return name
        for name, ctype in named:
            if any(h in ctype for h in self._TYPE_HINTS):
                return name
        return None

    def max_timestamp(self, urn: str) -> dict | None:
        parsed = parse_dataset_name(urn)
        if not parsed:
            return None
        instance, table = parsed
        path = self.db_paths.get(instance)
        if not path:
            return None
        try:
            conn = sqlite3.connect(path)
            col = self._timestamp_column(conn, table)
            if not col:
                return None
            row = conn.execute(f'SELECT MAX("{col}") FROM "{table}"').fetchone()
            return {"column": col, "max": row[0]} if row and row[0] is not None else None
        except sqlite3.Error:
            return None
        finally:
            try:
                conn.close()
            except Exception:
                pass

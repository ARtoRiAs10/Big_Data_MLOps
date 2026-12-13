"""
Data Lakehouse Architecture with Governance & Lineage Tracking
--------------------------------------------------------------------
Implements a mini lakehouse (Delta Lake/Iceberg-inspired) on local Parquet
files queried through DuckDB (a real, fast SQL engine that queries Parquet
directly without loading into a separate database — the core lakehouse idea
of "SQL directly on open table formats"). Includes:
  - Bronze/Silver/Gold medallion architecture (raw -> cleaned -> aggregated)
  - Schema registry + validation (governance)
  - Table version history with commit log (Delta-Lake-style time travel)
  - Data lineage tracking (which upstream tables/columns fed each downstream table)
"""

import os
import re
import shutil
import tempfile
from datetime import datetime

import duckdb
import numpy as np
import pandas as pd

_VALID_LAYERS = {"bronze", "silver", "gold"}
_TABLE_RE = re.compile(r"^[A-Za-z0-9_]+$")
_FORBIDDEN_SQL = re.compile(r"\b(insert|update|delete|drop|alter|create|copy|attach|pragma|replace|truncate)\b", re.I)

LAKE_DIR = os.path.join(tempfile.gettempdir(), "lakehouse_demo")


class Lakehouse:
    def __init__(self, lake_dir=LAKE_DIR):
        if os.path.exists(lake_dir):
            shutil.rmtree(lake_dir)
        os.makedirs(lake_dir)
        for layer in ["bronze", "silver", "gold"]:
            os.makedirs(os.path.join(lake_dir, layer))
        self.lake_dir = lake_dir
        self.con = duckdb.connect()
        self.schema_registry = {}
        self.commit_log = []
        self.lineage = {}

    def _table_path(self, layer, table_name, version=None):
        base = os.path.join(self.lake_dir, layer, table_name)
        if version is not None:
            return f"{base}_v{version}.parquet"
        return base

    def _next_version(self, layer, table_name):
        existing = [c for c in self.commit_log if c["layer"] == layer and c["table"] == table_name]
        return len(existing) + 1

    def write_table(self, layer, table_name, df, upstream_tables=None, description=""):
        if layer not in _VALID_LAYERS:
            raise ValueError(f"invalid layer {layer!r}; expected one of {sorted(_VALID_LAYERS)}")
        if not _TABLE_RE.match(table_name):
            raise ValueError(f"invalid table name {table_name!r}")
        df = df.reset_index(drop=True)  # never leak __index_level_0__ artifacts into tables
        version = self._next_version(layer, table_name)
        path = self._table_path(layer, table_name, version)
        df.to_parquet(path)

        schema = {col: str(dtype) for col, dtype in df.dtypes.items()}
        key = f"{layer}.{table_name}"
        if key in self.schema_registry and self.schema_registry[key] != schema:
            print(f"⚠️ Schema change detected for {key}!")
        self.schema_registry[key] = schema

        self.commit_log.append(
            {
                "layer": layer,
                "table": table_name,
                "version": version,
                "timestamp": datetime.now().isoformat(),
                "n_rows": len(df),
                "path": path,
                "description": description,
            }
        )

        if upstream_tables:
            self.lineage[key] = upstream_tables

        return path

    def read_table(self, layer, table_name, version=None):
        if version is None:
            versions = [c for c in self.commit_log if c["layer"] == layer and c["table"] == table_name]
            version = max(v["version"] for v in versions)
        path = self._table_path(layer, table_name, version)
        return self.con.execute("SELECT * FROM read_parquet(?)", [path]).df()

    def query(self, sql):
        """Run a read-only SELECT over the lakehouse's Parquet files via DuckDB.

        The dashboard exposes this over user-typed SQL, so anything that is not a
        single SELECT/WITH statement (DDL, DML, multi-statement) is rejected
        before execution (OWASP A03 injection hardening for this local demo).
        """
        stmt = sql.strip().rstrip(";").strip()
        if not re.match(r"(select|with)\b", stmt, re.I):
            raise ValueError("only SELECT queries are allowed")
        if ";" in stmt:
            raise ValueError("multiple SQL statements are not allowed")
        if _FORBIDDEN_SQL.search(stmt):
            raise ValueError("only read-only SELECT queries are allowed")
        return self.con.execute(stmt).df()

    def get_lineage_graph(self):
        edges = []
        for downstream, upstreams in self.lineage.items():
            for up in upstreams:
                edges.append({"from": up, "to": downstream})
        return pd.DataFrame(edges)


def build_demo_lakehouse():
    lh = Lakehouse()
    rng = np.random.default_rng(0)

    # BRONZE: raw ingested data (messy, unvalidated)
    n = 5000
    raw_orders = pd.DataFrame(
        {
            "order_id": range(n),
            "customer_id": rng.integers(0, 500, n),
            "amount": rng.lognormal(3, 1, n),
            "region": rng.choice(
                np.array(["north", "south", "east", "west", None], dtype=object), n, p=[0.24, 0.24, 0.24, 0.24, 0.04]
            ),
            "order_date": pd.date_range("2024-01-01", periods=n, freq="h"),
        }
    )
    lh.write_table("bronze", "raw_orders", raw_orders, description="Raw ingested order events")

    # SILVER: cleaned + validated (governance: drop nulls, dedupe, type-enforce)
    silver_orders = raw_orders.dropna(subset=["region"]).drop_duplicates(subset="order_id").copy()
    silver_orders["amount"] = silver_orders["amount"].round(2)
    lh.write_table(
        "silver",
        "cleaned_orders",
        silver_orders,
        upstream_tables=["bronze.raw_orders"],
        description="Cleaned, deduped, validated orders",
    )

    # GOLD: business-level aggregates for BI/reporting
    gold_daily_revenue = (
        silver_orders.groupby([silver_orders.order_date.dt.date, "region"])
        .agg(total_revenue=("amount", "sum"), n_orders=("order_id", "count"))
        .reset_index()
    )
    gold_daily_revenue.columns = ["date", "region", "total_revenue", "n_orders"]
    lh.write_table(
        "gold",
        "daily_revenue_by_region",
        gold_daily_revenue,
        upstream_tables=["silver.cleaned_orders"],
        description="Daily revenue rollup by region (BI-ready)",
    )

    # simulate a schema evolution: v2 of silver table adds a new column
    silver_v2 = silver_orders.copy()
    silver_v2["discount_applied"] = rng.random(len(silver_v2)) < 0.15
    lh.write_table(
        "silver",
        "cleaned_orders",
        silver_v2,
        upstream_tables=["bronze.raw_orders"],
        description="Added discount_applied column (schema evolution)",
    )

    return lh


if __name__ == "__main__":
    lh = build_demo_lakehouse()
    print("Commit log:")
    for c in lh.commit_log:
        print(f"  {c['layer']}.{c['table']} v{c['version']} — {c['n_rows']} rows — {c['description']}")

    print("\nLineage:")
    print(lh.get_lineage_graph())

    print("\nQuerying gold layer directly with SQL (DuckDB on Parquet):")
    result = lh.query(f"""
        SELECT region, SUM(total_revenue) as revenue, SUM(n_orders) as orders
        FROM read_parquet('{lh._table_path("gold", "daily_revenue_by_region", 1)}')
        GROUP BY region ORDER BY revenue DESC
    """)
    print(result)

    print("\nTime travel: reading silver table v1 (before schema evolution) vs v2:")
    v1 = lh.read_table("silver", "cleaned_orders", version=1)
    v2 = lh.read_table("silver", "cleaned_orders", version=2)
    print(f"v1 columns: {list(v1.columns)}")
    print(f"v2 columns: {list(v2.columns)}")

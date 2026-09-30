"""Run reproducible, disposable PostgreSQL DBMS experiments.

The harness uses only temporary tables and does not modify project data.
Run from repository root with: python backend/scripts/dbms_benchmarks.py
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import get_settings


def execution_ms(cursor, sql: str, params: tuple | None = None) -> tuple[float, dict]:
    cursor.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql, params)
    plan = cursor.fetchone()[0][0]
    return float(plan["Execution Time"]), plan["Plan"]


def median_plan(cursor, sql: str, repetitions: int = 5) -> tuple[float, dict]:
    observations, plan = [], {}
    for _ in range(repetitions):
        elapsed, plan = execution_ms(cursor, sql)
        observations.append(elapsed)
    return statistics.median(observations), plan


def run_size(cursor, size: int) -> dict:
    cursor.execute("DROP TABLE IF EXISTS bench_deps, bench_edges, bench_ranges, bench_alerts")
    cursor.execute("CREATE TEMP TABLE bench_deps(project_id integer NOT NULL, package_id integer NOT NULL, version_num integer NOT NULL)")
    insert_started = time.perf_counter()
    cursor.execute("INSERT INTO bench_deps SELECT 1, mod(g, 10000) + 1, mod(g, 100) + 1 FROM generate_series(1, %s) AS g", (size,))
    bulk_insert_ms = (time.perf_counter() - insert_started) * 1000
    cursor.execute("ANALYZE bench_deps")
    lookup_sql = "SELECT version_num FROM bench_deps WHERE project_id = 1 AND package_id = 7331"
    no_index_ms, no_index_plan = median_plan(cursor, lookup_sql)
    cursor.execute("CREATE INDEX bench_deps_project_package_idx ON bench_deps(project_id, package_id)")
    cursor.execute("ANALYZE bench_deps")
    index_ms, index_plan = median_plan(cursor, lookup_sql)

    cursor.execute("CREATE TEMP TABLE bench_edges(parent_id integer NOT NULL, child_id integer NOT NULL)")
    cursor.execute("INSERT INTO bench_edges SELECT g, g + 1 FROM generate_series(1, %s) AS g", (max(0, size - 1),))
    cursor.execute("CREATE INDEX bench_edges_parent_idx ON bench_edges(parent_id)")
    cursor.execute("ANALYZE bench_edges")
    recursive_sql = "WITH RECURSIVE walk(id, depth) AS (SELECT 1, 0 UNION ALL SELECT edge.child_id, walk.depth + 1 FROM walk JOIN bench_edges edge ON edge.parent_id = walk.id) SELECT count(*), max(depth) FROM walk"
    recursive_ms, recursive_plan = median_plan(cursor, recursive_sql, repetitions=3)

    cursor.execute("CREATE TEMP TABLE bench_ranges(package_id integer PRIMARY KEY, lower_version integer NOT NULL, upper_version integer NOT NULL)")
    cursor.execute("INSERT INTO bench_ranges SELECT g, 10, 30 FROM generate_series(1, 1000) AS g")
    cursor.execute("ANALYZE bench_ranges")
    impact_sql = "SELECT count(*) FROM bench_deps d JOIN bench_ranges r ON r.package_id=d.package_id AND d.version_num >= r.lower_version AND d.version_num < r.upper_version"
    impact_ms, impact_plan = median_plan(cursor, impact_sql)

    cursor.execute("CREATE TEMP TABLE bench_alerts(project_id integer, package_id integer, vulnerability_id integer, PRIMARY KEY(project_id, package_id, vulnerability_id))")
    alert_sql = "INSERT INTO bench_alerts SELECT 1, d.package_id, r.package_id FROM bench_deps d JOIN bench_ranges r ON r.package_id=d.package_id AND d.version_num >= r.lower_version AND d.version_num < r.upper_version ON CONFLICT DO NOTHING"
    alert_ms, alert_plan = execution_ms(cursor, alert_sql)
    cursor.execute("SELECT count(*) FROM bench_alerts")
    alerts_written = int(cursor.fetchone()[0])
    cursor.execute("TRUNCATE bench_alerts")

    return {
        "rows": size,
        "bulk_insert_ms": bulk_insert_ms,
        "bulk_insert_rows_per_second": round(size / (bulk_insert_ms / 1000), 2) if bulk_insert_ms else None,
        "selective_lookup_ms": {"without_index": no_index_ms, "with_index": index_ms},
        "query_plans": {"without_index": no_index_plan, "with_index": index_plan},
        "recursive_chain_ms": recursive_ms,
        "recursive_query_plan": recursive_plan,
        "vulnerability_impact_join_ms": impact_ms,
        "impact_query_plan": impact_plan,
        "alert_insert_ms": alert_ms,
        "alert_rows_written": alerts_written,
        "alert_insert_plan": alert_plan,
    }


def run_application_plans(cursor, project_id: str) -> dict:
    """Capture read-only EXPLAIN ANALYZE plans for real application tables."""
    queries = {
        "project_dependency_inventory": ("SELECT pd.package_version_id, pd.dependency_type FROM project_dependencies pd WHERE pd.project_id = %s", (project_id,)),
        "project_alert_workload": ("SELECT alert_id, vulnerability_id, package_version_id, severity FROM security_alerts WHERE project_id = %s AND status = 'OPEN'", (project_id,)),
        "project_recommendations": ("SELECT recommendation_id, package_id, status, priority FROM recommendations WHERE project_id = %s", (project_id,)),
        "latest_scan": ("SELECT scan_id, timestamp, dependency_count, vulnerability_count FROM dependency_scans WHERE project_id = %s AND status = 'COMPLETED' ORDER BY timestamp DESC LIMIT 1", (project_id,)),
    }
    output = {}
    for name, (sql, params) in queries.items():
        elapsed, plan = execution_ms(cursor, sql, params)
        output[name] = {"execution_ms": elapsed, "plan": plan}
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, default=[10_000, 50_000, 100_000], help="synthetic dependency row counts")
    parser.add_argument("--output", default="reports/dbms-benchmark-results.json")
    args = parser.parse_args()
    url = get_settings().database_url
    if not url:
        raise SystemExit("Configure DATABASE_URL or POSTGRES_* settings first")
    dsn = url.replace("postgresql+psycopg://", "postgresql://", 1)
    with psycopg.connect(dsn) as connection:
        connection.execute("SET statement_timeout = '5min'")
        with connection.cursor() as cursor:
            cursor.execute("SELECT version()")
            server_version = cursor.fetchone()[0]
            results = [run_size(cursor, size) for size in args.sizes]
            cursor.execute("SELECT project_id::text FROM projects WHERE EXISTS (SELECT 1 FROM project_dependencies pd WHERE pd.project_id = projects.project_id) ORDER BY created_at DESC LIMIT 1")
            project_row = cursor.fetchone()
            application_project_id = project_row[0] if project_row else None
            application_plans = run_application_plans(cursor, application_project_id) if application_project_id else {}
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "database": "PostgreSQL",
        "server_version": server_version,
        "dataset_kind": "synthetic temporary tables; no application rows modified",
        "repetitions": {"indexed_lookup": 5, "recursive_and_impact": 3},
        "results": results,
        "application_project_id_redacted": bool(application_project_id),
        "application_query_plans": application_plans,
    }
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(output), "server_version": server_version, "rows": args.sizes}, indent=2))


if __name__ == "__main__":
    main()

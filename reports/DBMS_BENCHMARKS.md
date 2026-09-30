# DBMS Performance Evaluation

Measured against the local PostgreSQL 16.15 service on 2026-09-28 using `backend/scripts/dbms_benchmarks.py`. The script uses disposable temporary synthetic tables for controlled comparisons and separately captures `EXPLAIN ANALYZE (BUFFERS, FORMAT JSON)` plans for the application's current project queries. It does not modify application records. Full plans and measurements are in [dbms-benchmark-results.json](dbms-benchmark-results.json).

Times are milliseconds. Bulk insert rate is rows per second. Selective lookup is the median of five runs; recursive traversal and vulnerability impact join are medians of three runs.

| Rows | Bulk insert | Insert rate | Lookup, no index | Lookup, indexed | Recursive chain | Affected-range join | Alert insert |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 10,000 | 7.78 | 1,285,644 | 0.436 | 0.028 | 16.269 | 1.466 | 4.835 |
| 50,000 | 20.12 | 2,484,670 | 2.570 | 0.032 | 78.814 | 6.529 | 19.908 |
| 100,000 | 45.21 | 2,211,695 | 4.176 | 0.041 | 160.998 | 12.928 | 38.218 |
| 500,000 | 226.36 | 2,208,859 | 28.128 | 0.071 | 880.608 | 66.826 | 234.536 |

The indexed selective lookup stayed below 0.1 ms through 500,000 rows in this run, while the sequential scan reached 28.128 ms. Recursive chain traversal and the affected-range join grew with synthetic data size. These figures describe one local environment and synthetic schema; they are not production capacity guarantees.

The script also captured actual plans for the selected project's dependency inventory, open alerts, recommendations, and latest scan. In the measured local database these completed in approximately 0.14 ms, 0.561 ms, 0.5 ms, and 0.185 ms, respectively. The JSON contains plans and buffer statistics. Results depend on current local data and should be repeated with representative production-sized data.

Reproduce from the repository root:

```powershell
python backend/scripts/dbms_benchmarks.py --sizes 10000 50000 100000 500000 --output reports/dbms-benchmark-results.json
```

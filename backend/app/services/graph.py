from uuid import UUID

from sqlalchemy import Uuid, bindparam, text
from sqlalchemy.orm import Session


GRAPH_SQL = text("""
WITH RECURSIVE latest_scan AS (
  SELECT scan_id FROM dependency_scans WHERE project_id = :project_id AND status = 'COMPLETED'
  ORDER BY timestamp DESC LIMIT 1
), walk(package_version_id, parent_id, dependency_type, edge_type, depth, path) AS (
  SELECT CAST(pd.package_version_id AS TEXT), CAST(NULL AS TEXT), pd.dependency_type, CAST(NULL AS TEXT), 0,
         '/' || CAST(pd.package_version_id AS TEXT) || '/'
  FROM project_dependencies pd CROSS JOIN latest_scan ls
  WHERE pd.project_id = :project_id AND pd.dependency_type = 'DIRECT'
    AND ((ls.scan_id IS NULL AND pd.scan_id IS NULL) OR pd.scan_id = ls.scan_id)
  UNION ALL
  SELECT CAST(child_pd.package_version_id AS TEXT), walk.package_version_id,
         child_pd.dependency_type, dep.dependency_type, walk.depth + 1,
         walk.path || CAST(child_pd.package_version_id AS TEXT) || '/'
  FROM walk
  JOIN dependencies dep ON CAST(dep.source_package_version_id AS TEXT) = walk.package_version_id
  JOIN package_versions resolved ON resolved.package_id = dep.target_package_id
  JOIN project_dependencies child_pd ON child_pd.package_version_id = resolved.package_version_id
  CROSS JOIN latest_scan ls
  WHERE child_pd.project_id = :project_id
    AND ((ls.scan_id IS NULL AND child_pd.scan_id IS NULL) OR child_pd.scan_id = ls.scan_id)
    AND walk.path NOT LIKE '%/' || CAST(child_pd.package_version_id AS TEXT) || '/%'
)
SELECT walk.package_version_id, walk.parent_id, walk.dependency_type, walk.edge_type, walk.depth,
       p.name AS package_name, p.ecosystem, pv.version
FROM walk
JOIN package_versions pv ON CAST(pv.package_version_id AS TEXT) = walk.package_version_id
JOIN packages p ON p.package_id = pv.package_id
ORDER BY walk.depth
""").bindparams(bindparam("project_id", type_=Uuid))


def dependency_graph(db: Session, project_id: UUID) -> tuple[list[dict], list[dict]]:
    rows = db.execute(GRAPH_SQL, {"project_id": project_id}).mappings().all()
    by_id: dict[str, dict] = {}
    edges: dict[str, dict] = {}
    for row in rows:
        node_id = str(row["package_version_id"])
        by_id.setdefault(node_id, {
            "id": node_id, "type": "package", "label": row["package_name"],
            "version": row["version"], "ecosystem": row["ecosystem"],
            "dependency_type": row["dependency_type"], "depth": row["depth"],
        })
        if row["parent_id"]:
            edge_id = f"{row['parent_id']}->{node_id}"
            edges.setdefault(edge_id, {"id": edge_id, "source": str(row["parent_id"]), "target": node_id, "dependency_type": row["edge_type"]})
    return list(by_id.values()), list(edges.values())

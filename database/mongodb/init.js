// MongoDB raw/semi-structured storage bootstrap. No application processing is performed here.
// The official image sets the shell's current database from MONGO_INITDB_DATABASE.
const raw = db;

for (const collection of [
  "security_advisories",
  "repository_snapshots",
  "package_manifests",
  "nlp_documents",
  "scan_events",
  "ml_predictions",
]) {
  if (!raw.getCollectionNames().includes(collection)) raw.createCollection(collection);
}

raw.security_advisories.createIndex({ source: 1, source_identifier: 1 }, { unique: true, name: "uq_advisory_source_identifier" });
raw.repository_snapshots.createIndex({ project_id: 1, commit_hash: 1 }, { name: "ix_snapshot_project_commit" });
raw.package_manifests.createIndex({ project_id: 1 }, { name: "ix_manifest_project" });
raw.nlp_documents.createIndex({ project_id: 1, created_at: -1 }, { name: "ix_nlp_project_created" });
raw.scan_events.createIndex({ scan_id: 1, timestamp: 1 }, { name: "ix_scan_event_scan_timestamp" });
raw.ml_predictions.createIndex({ project_id: 1, created_at: -1 }, { name: "ix_prediction_project_created" });

-- Deterministic local sample data. Password hashes are unusable placeholders; replace them
-- with hashes created by the future authentication layer before enabling login.
BEGIN;
INSERT INTO roles(name) VALUES ('USER'),('ADMIN') ON CONFLICT(name) DO NOTHING;
INSERT INTO users(user_id,name,email,password_hash,role_id)
SELECT '10000000-0000-4000-8000-000000000001','Demo User','demo@example.test','!development-password-not-set!',role_id FROM roles WHERE name='USER'
ON CONFLICT(email) DO NOTHING;
INSERT INTO users(user_id,name,email,password_hash,role_id)
SELECT '10000000-0000-4000-8000-000000000002','Demo Admin','admin@example.test','!development-password-not-set!',role_id FROM roles WHERE name='ADMIN'
ON CONFLICT(email) DO NOTHING;
INSERT INTO projects(project_id,owner_user_id,name,description,source_type)
SELECT '20000000-0000-4000-8000-000000000001',user_id,'CampusPool','Sample dependency graph for local database development.','MANUAL' FROM users WHERE email='demo@example.test'
ON CONFLICT(project_id) DO NOTHING;
INSERT INTO projects(project_id,owner_user_id,name,description,source_type)
SELECT '20000000-0000-4000-8000-000000000002',user_id,'DependencyLab','Second sample project.','GITHUB' FROM users WHERE email='demo@example.test'
ON CONFLICT(project_id) DO NOTHING;
INSERT INTO packages(package_id,name,ecosystem,canonical_identifier) VALUES
('30000000-0000-4000-8000-000000000001','requests','PyPI','pkg:pypi/requests'),
('30000000-0000-4000-8000-000000000002','fastapi','PyPI','pkg:pypi/fastapi'),
('30000000-0000-4000-8000-000000000003','starlette','PyPI','pkg:pypi/starlette'),
('30000000-0000-4000-8000-000000000004','pydantic','PyPI','pkg:pypi/pydantic'),
('30000000-0000-4000-8000-000000000005','urllib3','PyPI','pkg:pypi/urllib3'),
('30000000-0000-4000-8000-000000000006','react','npm','pkg:npm/react') ON CONFLICT(canonical_identifier) DO NOTHING;
INSERT INTO package_versions(package_version_id,package_id,version) VALUES
('40000000-0000-4000-8000-000000000001','30000000-0000-4000-8000-000000000001','2.31.0'),
('40000000-0000-4000-8000-000000000002','30000000-0000-4000-8000-000000000001','2.32.0'),
('40000000-0000-4000-8000-000000000003','30000000-0000-4000-8000-000000000002','0.115.0'),
('40000000-0000-4000-8000-000000000004','30000000-0000-4000-8000-000000000003','0.41.0'),
('40000000-0000-4000-8000-000000000005','30000000-0000-4000-8000-000000000004','2.9.0'),
('40000000-0000-4000-8000-000000000006','30000000-0000-4000-8000-000000000005','2.2.0'),
('40000000-0000-4000-8000-000000000007','30000000-0000-4000-8000-000000000006','18.3.1') ON CONFLICT(package_id,version) DO NOTHING;
INSERT INTO dependencies(source_package_version_id,target_package_id,version_constraint,dependency_type) VALUES
('40000000-0000-4000-8000-000000000003','30000000-0000-4000-8000-000000000003','>=0.40.0,<1','RUNTIME'),
('40000000-0000-4000-8000-000000000003','30000000-0000-4000-8000-000000000004','>=2.6.0,<3','RUNTIME'),
('40000000-0000-4000-8000-000000000004','30000000-0000-4000-8000-000000000001','>=2.0.0','RUNTIME') ON CONFLICT DO NOTHING;
INSERT INTO dependency_scans(scan_id,project_id,status,dependency_count,vulnerability_count)
VALUES('50000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000001','COMPLETED',4,1) ON CONFLICT DO NOTHING;
INSERT INTO project_dependencies(project_id,package_version_id,dependency_type,source,scan_id) VALUES
('20000000-0000-4000-8000-000000000001','40000000-0000-4000-8000-000000000003','DIRECT','MANUAL','50000000-0000-4000-8000-000000000001'),
('20000000-0000-4000-8000-000000000001','40000000-0000-4000-8000-000000000004','TRANSITIVE','SCAN','50000000-0000-4000-8000-000000000001'),
('20000000-0000-4000-8000-000000000001','40000000-0000-4000-8000-000000000005','TRANSITIVE','SCAN','50000000-0000-4000-8000-000000000001'),
('20000000-0000-4000-8000-000000000001','40000000-0000-4000-8000-000000000001','TRANSITIVE','SCAN','50000000-0000-4000-8000-000000000001') ON CONFLICT DO NOTHING;
INSERT INTO vulnerabilities(vulnerability_id,source,source_identifier,cve_id,title,description,severity)
VALUES('60000000-0000-4000-8000-000000000001','OSV','DEMO-REQUESTS-001',NULL,'Demonstration requests advisory','Synthetic local seed record: requests versions below 2.32.0 are marked affected for demonstrating data relationships.','HIGH')
ON CONFLICT(source,source_identifier) DO NOTHING;
INSERT INTO vulnerability_affected_ranges(vulnerability_id,package_id,affected_from,affected_until,fixed_version,range_type,raw_range)
SELECT '60000000-0000-4000-8000-000000000001','30000000-0000-4000-8000-000000000001','2.0.0','2.32.0','2.32.0','ECOSYSTEM','{"events":[{"introduced":"2.0.0"},{"fixed":"2.32.0"}]}'
WHERE NOT EXISTS (SELECT 1 FROM vulnerability_affected_ranges WHERE vulnerability_id='60000000-0000-4000-8000-000000000001' AND package_id='30000000-0000-4000-8000-000000000001' AND affected_from='2.0.0' AND affected_until='2.32.0');
INSERT INTO security_alerts(project_id,vulnerability_id,package_version_id,severity,status)
VALUES('20000000-0000-4000-8000-000000000001','60000000-0000-4000-8000-000000000001','40000000-0000-4000-8000-000000000001','HIGH','OPEN')
ON CONFLICT DO NOTHING;
INSERT INTO recommendations(project_id,package_id,vulnerability_id,current_version,target_version,recommendation_type,reason,priority)
SELECT '20000000-0000-4000-8000-000000000001','30000000-0000-4000-8000-000000000001','60000000-0000-4000-8000-000000000001','2.31.0','2.32.0','UPGRADE','Seed demonstration only: sample version is below the recorded fixed version.','HIGH'
WHERE NOT EXISTS (SELECT 1 FROM recommendations WHERE project_id='20000000-0000-4000-8000-000000000001' AND vulnerability_id='60000000-0000-4000-8000-000000000001' AND current_version='2.31.0');
INSERT INTO incidents(project_id,reported_by,vulnerability_id,package_version_id,title,description,severity,status)
SELECT '20000000-0000-4000-8000-000000000001',user_id,'60000000-0000-4000-8000-000000000001','40000000-0000-4000-8000-000000000001','Example reported incident','Synthetic example showing the distinction between an advisory alert and a user-reported event.','MEDIUM','REPORTED'
FROM users WHERE email='demo@example.test' AND NOT EXISTS (SELECT 1 FROM incidents WHERE title='Example reported incident' AND project_id='20000000-0000-4000-8000-000000000001');
COMMIT;

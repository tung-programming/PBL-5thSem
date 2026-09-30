from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON, Uuid

from app.db.postgres import Base

JSON_TYPE = JSON().with_variant(JSONB, "postgresql")


class Role(Base):
    __tablename__ = "roles"
    __table_args__ = (CheckConstraint("name IN ('USER','ADMIN')", name="ck_roles_name"),)
    role_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    users: Mapped[list["User"]] = relationship(back_populates="role")


class User(Base):
    __tablename__ = "users"
    user_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[str] = mapped_column(String, nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    role_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("roles.role_id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    role: Mapped[Role] = relationship(back_populates="users")
    projects: Mapped[list["Project"]] = relationship(back_populates="owner")


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (CheckConstraint("source_type IN ('GITHUB','MANUAL')", name="ck_projects_source_type"),)
    project_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    source_type: Mapped[str] = mapped_column(String, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    owner: Mapped[User] = relationship(back_populates="projects")
    repositories: Mapped[list["Repository"]] = relationship(back_populates="project", cascade="all, delete-orphan", passive_deletes=True)
    scans: Mapped[list["DependencyScan"]] = relationship(back_populates="project", cascade="all, delete-orphan", passive_deletes=True)


class Repository(Base):
    __tablename__ = "repositories"
    __table_args__ = (UniqueConstraint("project_id", "provider", "repository_url", name="uq_repositories_project_provider_url"),)
    repository_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("projects.project_id", ondelete="CASCADE"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String, nullable=False)
    repository_url: Mapped[str] = mapped_column(String, nullable=False)
    branch: Mapped[str | None] = mapped_column(String)
    commit_hash: Mapped[str | None] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    project: Mapped[Project] = relationship(back_populates="repositories")


class Package(Base):
    __tablename__ = "packages"
    __table_args__ = (
        UniqueConstraint("ecosystem", "name", name="uq_packages_ecosystem_name"),
        CheckConstraint("ecosystem IN ('PyPI','npm','Maven','Go','Rust','Composer')", name="ck_packages_ecosystem"),
    )
    package_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String, nullable=False)
    ecosystem: Mapped[str] = mapped_column(String, nullable=False)
    canonical_identifier: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    versions: Mapped[list["PackageVersion"]] = relationship(back_populates="package")


class PackageVersion(Base):
    __tablename__ = "package_versions"
    __table_args__ = (UniqueConstraint("package_id", "version", name="uq_package_versions_package_version"),)
    package_version_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    package_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("packages.package_id", ondelete="RESTRICT"), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String, nullable=False)
    release_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deprecated: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    package: Mapped[Package] = relationship(back_populates="versions")


class Dependency(Base):
    __tablename__ = "dependencies"
    __table_args__ = (
        UniqueConstraint("source_package_version_id", "target_package_id", "version_constraint", "dependency_type", name="uq_dependency_edge"),
        CheckConstraint("dependency_type IN ('RUNTIME','DEVELOPMENT','OPTIONAL')", name="ck_dependencies_type"),
    )
    dependency_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    source_package_version_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("package_versions.package_version_id", ondelete="CASCADE"), nullable=False, index=True)
    target_package_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("packages.package_id", ondelete="RESTRICT"), nullable=False, index=True)
    version_constraint: Mapped[str] = mapped_column(Text, nullable=False)
    dependency_type: Mapped[str] = mapped_column(String, nullable=False)


class DependencyScan(Base):
    __tablename__ = "dependency_scans"
    __table_args__ = (
        CheckConstraint("status IN ('PENDING','RUNNING','COMPLETED','FAILED')", name="ck_dependency_scans_status"),
        CheckConstraint("dependency_count >= 0 AND vulnerability_count >= 0", name="ck_dependency_scans_counts"),
        Index("ix_dependency_scans_project_timestamp", "project_id", text("timestamp DESC")),
    )
    scan_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("projects.project_id", ondelete="CASCADE"), nullable=False)
    repository_commit: Mapped[str | None] = mapped_column(String)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, server_default=text("'PENDING'"))
    dependency_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    vulnerability_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    project: Mapped[Project] = relationship(back_populates="scans")


class ProjectDependency(Base):
    __tablename__ = "project_dependencies"
    __table_args__ = (
        UniqueConstraint("project_id", "package_version_id", "scan_id", name="uq_project_dependency_scan", postgresql_nulls_not_distinct=True),
        CheckConstraint("dependency_type IN ('DIRECT','TRANSITIVE')", name="ck_project_dependencies_type"),
        CheckConstraint("source IN ('GITHUB','MANUAL','LOCKFILE','MANIFEST','SCAN')", name="ck_project_dependencies_source"),
    )
    project_dependency_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("projects.project_id", ondelete="CASCADE"), nullable=False, index=True)
    package_version_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("package_versions.package_version_id", ondelete="RESTRICT"), nullable=False, index=True)
    dependency_type: Mapped[str] = mapped_column(String, nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False)
    scan_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("dependency_scans.scan_id", ondelete="CASCADE"))


class Vulnerability(Base):
    __tablename__ = "vulnerabilities"
    __table_args__ = (
        UniqueConstraint("source", "source_identifier", name="uq_vulnerabilities_source_identifier"),
        CheckConstraint("severity IN ('LOW','MEDIUM','HIGH','CRITICAL','UNKNOWN')", name="ck_vulnerabilities_severity"),
    )
    vulnerability_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    source: Mapped[str] = mapped_column(String, nullable=False)
    source_identifier: Mapped[str] = mapped_column(String, nullable=False, index=True)
    cve_id: Mapped[str | None] = mapped_column(String, index=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String, nullable=False, server_default=text("'UNKNOWN'"), index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class VulnerabilityAffectedRange(Base):
    __tablename__ = "vulnerability_affected_ranges"
    affected_range_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    vulnerability_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("vulnerabilities.vulnerability_id", ondelete="CASCADE"), nullable=False, index=True)
    package_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("packages.package_id", ondelete="RESTRICT"), nullable=False, index=True)
    affected_from: Mapped[str | None] = mapped_column(Text)
    affected_until: Mapped[str | None] = mapped_column(Text)
    fixed_version: Mapped[str | None] = mapped_column(Text)
    range_type: Mapped[str | None] = mapped_column(String)
    raw_range: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False, server_default=text("'{}'"))


class VulnerabilityReference(Base):
    __tablename__ = "vulnerability_references"
    __table_args__ = (
        UniqueConstraint("vulnerability_id", "url", name="uq_vulnerability_reference_url"),
        CheckConstraint("reference_type IN ('ADVISORY','CVE','GHSA','NVD','PATCH','SOURCE')", name="ck_vulnerability_reference_type"),
    )
    reference_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    vulnerability_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("vulnerabilities.vulnerability_id", ondelete="CASCADE"), nullable=False)
    reference_type: Mapped[str] = mapped_column(String, nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)


class SecurityAlert(Base):
    __tablename__ = "security_alerts"
    __table_args__ = (
        CheckConstraint("severity IN ('LOW','MEDIUM','HIGH','CRITICAL','UNKNOWN')", name="ck_security_alerts_severity"),
        CheckConstraint("status IN ('OPEN','ACKNOWLEDGED','RESOLVED','IGNORED')", name="ck_security_alerts_status"),
        CheckConstraint("resolved_at IS NULL OR status='RESOLVED'", name="ck_security_alerts_resolved_at"),
    )
    alert_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("projects.project_id", ondelete="CASCADE"), nullable=False, index=True)
    vulnerability_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("vulnerabilities.vulnerability_id", ondelete="RESTRICT"), nullable=False, index=True)
    package_version_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("package_versions.package_version_id", ondelete="RESTRICT"), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String, nullable=False, server_default=text("'OPEN'"), index=True)
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("user_id", "alert_id", name="uq_notifications_user_alert"),)
    notification_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    alert_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("security_alerts.alert_id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Recommendation(Base):
    __tablename__ = "recommendations"
    __table_args__ = (
        CheckConstraint("recommendation_type IN ('UPGRADE','UPGRADE_PARENT','REMOVE','PIN_VERSION','CONFIGURATION_MITIGATION')", name="ck_recommendations_type"),
        CheckConstraint("priority IN ('LOW','MEDIUM','HIGH','CRITICAL')", name="ck_recommendations_priority"),
        CheckConstraint("status IN ('OPEN','ACCEPTED','DISMISSED','COMPLETED')", name="ck_recommendations_status"),
        CheckConstraint("risk_score IS NULL OR risk_score BETWEEN 0 AND 1", name="ck_recommendations_risk_score"),
    )
    recommendation_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("projects.project_id", ondelete="CASCADE"), nullable=False, index=True)
    package_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("packages.package_id", ondelete="RESTRICT"), nullable=False)
    vulnerability_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("vulnerabilities.vulnerability_id", ondelete="SET NULL"))
    current_version: Mapped[str] = mapped_column(Text, nullable=False)
    target_version: Mapped[str | None] = mapped_column(Text)
    recommendation_type: Mapped[str] = mapped_column(String, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String, nullable=False)
    risk_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    status: Mapped[str] = mapped_column(String, nullable=False, server_default=text("'OPEN'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        CheckConstraint("severity IN ('LOW','MEDIUM','HIGH','CRITICAL','UNKNOWN')", name="ck_incidents_severity"),
        CheckConstraint("status IN ('REPORTED','UNDER_INVESTIGATION','CONFIRMED','MITIGATED','RESOLVED','DISMISSED')", name="ck_incidents_status"),
    )
    incident_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("projects.project_id", ondelete="CASCADE"), nullable=False, index=True)
    reported_by: Mapped[UUID] = mapped_column(Uuid, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False)
    vulnerability_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("vulnerabilities.vulnerability_id", ondelete="SET NULL"))
    package_version_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("package_versions.package_version_id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, server_default=text("'REPORTED'"))
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class IncidentEvidence(Base):
    __tablename__ = "incident_evidence"
    __table_args__ = (CheckConstraint("evidence_type IN ('LOG','SCREENSHOT','URL','FILE','DESCRIPTION','OTHER')", name="ck_incident_evidence_type"),)
    evidence_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    incident_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("incidents.incident_id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_type: Mapped[str] = mapped_column(String, nullable=False)
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata", JSON_TYPE, nullable=False, server_default=text("'{}'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class SyncJob(Base):
    __tablename__ = "sync_jobs"
    __table_args__ = (
        CheckConstraint("status IN ('PENDING','RUNNING','COMPLETED','FAILED','PARTIAL')", name="ck_sync_jobs_status"),
        CheckConstraint("source IN ('OSV','GITHUB_ADVISORY')", name="ck_sync_jobs_source"),
        Index("ix_sync_jobs_source_started", "source", text("started_at DESC")),
    )
    sync_job_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    source: Mapped[str] = mapped_column(String, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String, nullable=False, server_default=text("'PENDING'"), index=True)
    records_processed: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    records_added: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    records_updated: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    records_failed: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    error_summary: Mapped[str | None] = mapped_column(Text)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_actor_timestamp", "actor_id", text("timestamp DESC")),)
    audit_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    actor_id: Mapped[UUID | None] = mapped_column(Uuid, ForeignKey("users.user_id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[str] = mapped_column(Text, nullable=False)
    entity_id: Mapped[str | None] = mapped_column(Text)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata", JSON_TYPE, nullable=False, server_default=text("'{}'"))

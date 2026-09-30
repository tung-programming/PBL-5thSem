from datetime import datetime
from decimal import Decimal
from typing import Any, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl, field_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


T = TypeVar("T")


class PageOf(BaseModel, Generic[T]):
    items: list[T]
    page: int
    page_size: int
    total: int


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class RoleResponse(ORMModel):
    role_id: UUID
    name: str


class UserResponse(ORMModel):
    user_id: UUID
    name: str
    email: EmailStr
    role: RoleResponse
    

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserResponse


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    source_type: Literal["GITHUB", "MANUAL"] = "MANUAL"


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    source_type: Literal["GITHUB", "MANUAL"] | None = None


class ProjectResponse(ORMModel):
    project_id: UUID
    owner_user_id: UUID
    name: str
    description: str | None
    source_type: str
    created_at: datetime
    updated_at: datetime


class RepositoryCreate(BaseModel):
    provider: str = Field(min_length=1, max_length=80)
    repository_url: HttpUrl
    branch: str | None = Field(default=None, max_length=255)
    commit_hash: str | None = Field(default=None, max_length=255)


class RepositoryResponse(ORMModel):
    repository_id: UUID
    project_id: UUID
    provider: str
    repository_url: str
    branch: str | None
    commit_hash: str | None
    created_at: datetime


class PackageResponse(ORMModel):
    package_id: UUID
    name: str
    ecosystem: str
    canonical_identifier: str


class PackageVersionResponse(ORMModel):
    package_version_id: UUID
    package_id: UUID
    version: str
    release_date: datetime | None
    deprecated: bool


class DependencyResponse(BaseModel):
    package: str
    ecosystem: str
    version: str
    dependency_type: str
    source: str
    scan_id: UUID | None


class ProjectDependenciesResponse(BaseModel):
    project_id: UUID
    dependencies: list[DependencyResponse]


class GraphNode(BaseModel):
    id: str
    type: Literal["package"] = "package"
    label: str
    version: str
    ecosystem: str
    dependency_type: str
    depth: int


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    dependency_type: str


class DependencyGraphResponse(BaseModel):
    project_id: UUID
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class ScanCreate(BaseModel):
    repository_commit: str | None = Field(default=None, max_length=255)


class ScanResponse(ORMModel):
    scan_id: UUID
    project_id: UUID
    repository_commit: str | None
    timestamp: datetime
    status: str
    dependency_count: int
    vulnerability_count: int


class VulnerabilityResponse(ORMModel):
    vulnerability_id: UUID
    source: str
    source_identifier: str
    cve_id: str | None
    title: str
    description: str | None
    severity: str
    published_at: datetime | None
    updated_at: datetime | None


class SecurityAlertResponse(ORMModel):
    alert_id: UUID
    project_id: UUID
    vulnerability_id: UUID
    package_version_id: UUID
    severity: str
    status: str
    first_seen: datetime
    last_seen: datetime
    created_at: datetime
    resolved_at: datetime | None
    vulnerability: VulnerabilityResponse | None = None


class NotificationResponse(ORMModel):
    notification_id: UUID
    user_id: UUID
    alert_id: UUID
    title: str
    body: str
    created_at: datetime
    read_at: datetime | None


class NotificationUpdate(BaseModel):
    is_read: bool


class AlertUpdate(BaseModel):
    status: Literal["OPEN", "ACKNOWLEDGED", "RESOLVED", "IGNORED"]


class RecommendationResponse(ORMModel):
    recommendation_id: UUID
    project_id: UUID
    package_id: UUID
    vulnerability_id: UUID | None
    current_version: str
    target_version: str | None
    recommendation_type: str
    reason: str
    priority: str
    risk_score: Decimal | None
    status: str
    created_at: datetime


class RecommendationUpdate(BaseModel):
    status: Literal["OPEN", "ACCEPTED", "DISMISSED", "COMPLETED"]


class IncidentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    description: str = Field(min_length=1)
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL", "UNKNOWN"] = "MEDIUM"
    vulnerability_id: UUID | None = None
    package_version_id: UUID | None = None


class IncidentUpdate(BaseModel):
    status: Literal["REPORTED", "UNDER_INVESTIGATION", "CONFIRMED", "MITIGATED", "RESOLVED", "DISMISSED"]


class IncidentResponse(ORMModel):
    incident_id: UUID
    project_id: UUID
    reported_by: UUID
    vulnerability_id: UUID | None
    package_version_id: UUID | None
    title: str
    description: str
    severity: str
    status: str
    reported_at: datetime
    resolved_at: datetime | None


class EvidenceCreate(BaseModel):
    evidence_type: Literal["LOG", "SCREENSHOT", "URL", "FILE", "DESCRIPTION", "OTHER"]
    metadata: dict[str, Any] = Field(default_factory=dict)


class EvidenceResponse(BaseModel):
    evidence_id: UUID
    incident_id: UUID
    evidence_type: str
    metadata: dict[str, Any]
    created_at: datetime


class HealthResponse(BaseModel):
    status: str


class DatabaseHealthResponse(BaseModel):
    status: str
    postgres: str
    mongodb: str


class SyncJobResponse(ORMModel):
    sync_job_id: UUID
    source: str
    started_at: datetime
    completed_at: datetime | None
    status: str
    records_processed: int
    records_added: int
    records_updated: int
    records_failed: int
    error_summary: str | None


class ManifestIngestRequest(BaseModel):
    manifest_content: str = Field(min_length=1)
    manifest_type: Literal["requirements.txt", "package.json", "package-lock.json", "npm-shrinkwrap.json", "pyproject.toml", "Pipfile", "poetry.lock"] = "requirements.txt"
    commit_hash: str | None = None


class NLPExtractRequest(BaseModel):
    description_text: str = Field(min_length=1)


class NLPExtractedPackage(BaseModel):
    name: str
    normalized_name: str
    version: str
    ecosystem: str
    confidence: float


class NLPExtractResponse(BaseModel):
    extracted_packages: list[NLPExtractedPackage]


class NLPConfirmRequest(BaseModel):
    confirmed_packages: list[NLPExtractedPackage]


class RiskAssessmentResponse(BaseModel):
    project_id: UUID
    overall_risk_tier: str
    risk_score: float
    features: dict[str, Any]
    ml_inference: dict[str, Any]


class VulnerabilityClassifyRequest(BaseModel):
    description: str = Field(min_length=1)


class VulnerabilityClassifyResponse(BaseModel):
    predicted_category: str
    confidence: float
    probabilities: dict[str, float]
    evaluation_metrics: dict[str, Any]


class AdminAnalyticsResponse(BaseModel):
    users_count: int
    projects_count: int
    packages_count: int
    vulnerabilities_count: int
    open_alerts_count: int
    open_incidents_count: int
    sync_jobs_count: int


class AuditLogResponse(ORMModel):
    audit_id: UUID
    actor_id: UUID | None
    action: str
    entity_type: str
    entity_id: str | None
    timestamp: datetime
    metadata: dict[str, Any]


class GitHubImportRequest(BaseModel):
    repository_url: HttpUrl
    branch: str | None = Field(default=None, max_length=255)
    github_token: str | None = None


class GitHubBrowseRequest(BaseModel):
    github_token: str = Field(min_length=1)


class GitHubBranchRequest(BaseModel):
    repository_url: HttpUrl
    github_token: str | None = None


class GitHubImportResponse(BaseModel):
    project_id: UUID
    repository_url: str
    owner: str
    repo: str
    branch: str
    scan_id: UUID
    found_manifests: list[str]
    dependency_count: int
    alerts_generated: int
    recommendations_generated: int



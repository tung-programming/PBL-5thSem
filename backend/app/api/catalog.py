from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.permissions import get_accessible_project
from app.db.dependencies import get_db
from app.models import Package, PackageVersion, ProjectDependency, SecurityAlert, Vulnerability, VulnerabilityAffectedRange
from app.models import User
from app.schemas.api import (DependencyGraphResponse, DependencyResponse, PackageResponse,
                             PackageVersionResponse, PageOf, ProjectDependenciesResponse,
                             VulnerabilityResponse)
from app.services.common import get_or_404, paginate
from app.services.graph import dependency_graph

router = APIRouter(tags=["Packages", "Dependencies", "Vulnerabilities"])


@router.get("/packages", response_model=PageOf[PackageResponse], tags=["Packages"])
def list_packages(ecosystem: str | None = None, name: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), _user=Depends(get_current_user)):
    statement = select(Package)
    if ecosystem:
        statement = statement.where(Package.ecosystem == ecosystem)
    if name:
        statement = statement.where(Package.name.ilike(f"%{name}%"))
    items, total = paginate(db, statement.order_by(Package.name), page, page_size)
    return {"items": items, "page": page, "page_size": page_size, "total": total}


@router.get("/packages/{package_id}", response_model=PackageResponse, tags=["Packages"])
def get_package(package_id: UUID, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return get_or_404(db, Package, package_id, "Package")


@router.get("/packages/{package_id}/versions", response_model=PageOf[PackageVersionResponse], tags=["Packages"])
def list_package_versions(package_id: UUID, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), _user=Depends(get_current_user)):
    get_or_404(db, Package, package_id, "Package")
    statement = select(PackageVersion).where(PackageVersion.package_id == package_id).order_by(PackageVersion.version)
    items, total = paginate(db, statement, page, page_size)
    return {"items": items, "page": page, "page_size": page_size, "total": total}


@router.get("/projects/{project_id}/dependencies", response_model=ProjectDependenciesResponse, tags=["Dependencies"])
def list_project_dependencies(project_id: UUID, db: Session = Depends(get_db), user=Depends(get_current_user)):
    get_accessible_project(db, project_id, user)
    rows = db.execute(select(Package.name, Package.ecosystem, PackageVersion.version, ProjectDependency.dependency_type, ProjectDependency.source, ProjectDependency.scan_id)
                      .join(PackageVersion, PackageVersion.package_version_id == ProjectDependency.package_version_id)
                      .join(Package, Package.package_id == PackageVersion.package_id)
                      .where(ProjectDependency.project_id == project_id)
                      .order_by(Package.name, PackageVersion.version)).all()
    return {"project_id": project_id, "dependencies": [DependencyResponse(package=r.name, ecosystem=r.ecosystem, version=r.version, dependency_type=r.dependency_type, source=r.source, scan_id=r.scan_id) for r in rows]}


@router.get("/projects/{project_id}/dependency-graph", response_model=DependencyGraphResponse, tags=["Dependencies"], summary="Return the stored project's recursive package graph")
def get_dependency_graph(project_id: UUID, db: Session = Depends(get_db), user=Depends(get_current_user)):
    get_accessible_project(db, project_id, user)
    nodes, edges = dependency_graph(db, project_id)
    return {"project_id": project_id, "nodes": nodes, "edges": edges}


@router.get("/vulnerabilities", response_model=PageOf[VulnerabilityResponse], tags=["Vulnerabilities"])
def list_vulnerabilities(severity: str | None = None, source: str | None = None, cve_id: str | None = None, package: str | None = None,
                         page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), _user=Depends(get_current_user)):
    statement = select(Vulnerability).distinct()
    if severity:
        statement = statement.where(Vulnerability.severity == severity.upper())
    if source:
        statement = statement.where(Vulnerability.source == source)
    if cve_id:
        statement = statement.where(Vulnerability.cve_id == cve_id)
    if package:
        statement = statement.join(VulnerabilityAffectedRange).join(Package).where(Package.name.ilike(f"%{package}%"))
    items, total = paginate(db, statement.order_by(Vulnerability.published_at.desc().nullslast()), page, page_size)
    return {"items": items, "page": page, "page_size": page_size, "total": total}


@router.get("/vulnerabilities/{vulnerability_id}", response_model=VulnerabilityResponse, tags=["Vulnerabilities"])
def get_vulnerability(vulnerability_id: UUID, db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return get_or_404(db, Vulnerability, vulnerability_id, "Vulnerability")


@router.get("/projects/{project_id}/vulnerabilities", response_model=PageOf[VulnerabilityResponse], tags=["Vulnerabilities"])
def project_vulnerabilities(project_id: UUID, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), user=Depends(get_current_user)):
    get_accessible_project(db, project_id, user)
    statement = select(Vulnerability).join(SecurityAlert).where(SecurityAlert.project_id == project_id).distinct().order_by(Vulnerability.published_at.desc().nullslast())
    items, total = paginate(db, statement, page, page_size)
    return {"items": items, "page": page, "page_size": page_size, "total": total}

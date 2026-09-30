from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.permissions import get_accessible_project
from app.db.dependencies import get_db
from app.models import User
from app.schemas.api import (
    ManifestIngestRequest, NLPConfirmRequest, NLPExtractRequest, NLPExtractResponse, ScanResponse
)
from app.services.ingestion import (
    extract_dependencies_from_nlp, ingest_parsed_dependencies,
    parse_package_json, parse_package_lock_json, parse_poetry_lock,
    parse_pyproject_toml, parse_requirements_txt, parse_pipfile
)
from app.services.vulnerability_sync import generate_recommendations, run_vulnerability_impact_analysis

router = APIRouter(tags=["Ingestion & NLP"])


@router.post("/projects/{project_id}/ingest-manifest", response_model=ScanResponse, status_code=201, tags=["Ingestion & NLP"])
def ingest_manifest(
    project_id: UUID,
    payload: ManifestIngestRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    get_accessible_project(db, project_id, user)
    m_type = payload.manifest_type

    if m_type == "requirements.txt":
        deps = parse_requirements_txt(payload.manifest_content)
    elif m_type == "package.json":
        deps = parse_package_json(payload.manifest_content)
    elif m_type == "package-lock.json":
        deps = parse_package_lock_json(payload.manifest_content)
    elif m_type == "npm-shrinkwrap.json":
        deps = parse_package_lock_json(payload.manifest_content)
    elif m_type == "pyproject.toml":
        deps = parse_pyproject_toml(payload.manifest_content)
    elif m_type == "poetry.lock":
        deps = parse_poetry_lock(payload.manifest_content)
    elif m_type == "Pipfile":
        deps = parse_pipfile(payload.manifest_content)
    else:
        raise HTTPException(400, f"Unsupported manifest type {m_type}")

    mongo_client = getattr(request.app.state, "mongo_client", None)
    dependency_source = "LOCKFILE" if m_type in {"package-lock.json", "npm-shrinkwrap.json", "poetry.lock"} else "MANIFEST"
    scan = ingest_parsed_dependencies(db, mongo_client, project_id, deps, source=dependency_source, commit_hash=payload.commit_hash, raw_manifest=payload.manifest_content, manifest_type=m_type)

    # Automatically trigger impact analysis and recommendation generation
    run_vulnerability_impact_analysis(db, project_id)
    generate_recommendations(db, project_id)

    db.flush()
    return scan


@router.post("/projects/nlp-extract", response_model=NLPExtractResponse, tags=["Ingestion & NLP"])
def nlp_extract(payload: NLPExtractRequest, _user: User = Depends(get_current_user)):
    extracted = extract_dependencies_from_nlp(payload.description_text)
    return {"extracted_packages": extracted}


@router.post("/projects/{project_id}/nlp-confirm", response_model=ScanResponse, status_code=201, tags=["Ingestion & NLP"])
def nlp_confirm(
    project_id: UUID,
    payload: NLPConfirmRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    get_accessible_project(db, project_id, user)
    deps = [
        {
            "name": pkg.name,
            "version": pkg.version,
            "ecosystem": pkg.ecosystem,
            "dependency_type": "DIRECT",
            "version_constraint": f"=={pkg.version}"
        }
        for pkg in payload.confirmed_packages
    ]

    mongo_client = getattr(request.app.state, "mongo_client", None)
    scan = ingest_parsed_dependencies(db, mongo_client, project_id, deps, source="MANUAL")

    run_vulnerability_impact_analysis(db, project_id)
    generate_recommendations(db, project_id)

    db.flush()
    return scan

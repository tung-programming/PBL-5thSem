import json
from typing import Any
import re
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Project, Repository
from app.services.ingestion import (
    ingest_parsed_dependencies, parse_package_json, parse_package_lock_json,
    parse_poetry_lock, parse_pyproject_toml, parse_requirements_txt, parse_pipfile
)
from app.services.vulnerability_sync import generate_recommendations, run_vulnerability_impact_analysis

GITHUB_RAW_BASE = "https://raw.githubusercontent.com"
GITHUB_API_BASE = "https://api.github.com"


def parse_github_url(url: str) -> tuple[str, str]:
    """
    Parses GitHub URL e.g. 'https://github.com/fastapi/fastapi' or 'github.com/owner/repo'
    returns (owner, repo).
    """
    clean_url = str(url).strip().rstrip("/")
    match = re.search(r"github\.com/([^/]+)/([^/]+)", clean_url)
    if not match:
        raise ValueError(f"Invalid GitHub repository URL: {url}")
    owner = match.group(1)
    repo = match.group(2).removesuffix(".git")
    return owner, repo


async def fetch_github_repository_info(owner: str, repo: str, token: str | None = None) -> dict[str, Any]:
    """
    Fetches repo metadata from GitHub REST API.
    """
    headers = {"Accept": "application/vnd.github.v3+json", "User-Agent": "SoftwareDependencyArchaeology/1.0"}
    if token:
        headers["Authorization"] = f"token {token}"

    async with httpx.AsyncClient(timeout=10.0) as client:
        res = await client.get(f"{GITHUB_API_BASE}/repos/{owner}/{repo}", headers=headers)
        if res.status_code == 404:
            raise ValueError(f"GitHub repository {owner}/{repo} not found")
        elif res.status_code != 200:
            raise ValueError(f"GitHub API error: {res.status_code} {res.text}")

        data = res.json()
        return {
            "owner": owner,
            "repo": repo,
            "name": data.get("name"),
            "full_name": data.get("full_name"),
            "description": data.get("description"),
            "default_branch": data.get("default_branch", "main"),
            "stargazers_count": data.get("stargazers_count", 0),
            "html_url": data.get("html_url")
        }


async def fetch_manifest_content_from_github(
    owner: str, repo: str, branch: str, file_path: str, token: str | None = None
) -> str | None:
    """
    Fetches raw manifest file content from GitHub raw content URL.
    """
    headers = {"User-Agent": "SoftwareDependencyArchaeology/1.0"}
    if token:
        headers["Authorization"] = f"token {token}"

    raw_url = f"{GITHUB_RAW_BASE}/{owner}/{repo}/{branch}/{file_path}"

    async with httpx.AsyncClient(timeout=10.0) as client:
        res = await client.get(raw_url, headers=headers)
        if res.status_code == 200:
            return res.text
        return None


async def fetch_github_commit_hash(owner: str, repo: str, branch: str, token: str | None = None) -> str | None:
    headers = {"Accept": "application/vnd.github.v3+json", "User-Agent": "SoftwareDependencyArchaeology/1.0"}
    if token:
        headers["Authorization"] = f"token {token}"
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(f"{GITHUB_API_BASE}/repos/{owner}/{repo}/commits/{branch}", headers=headers)
        if response.status_code == 404:
            raise ValueError(f"Branch {branch} was not found in {owner}/{repo}")
        response.raise_for_status()
        return response.json().get("sha")


async def fetch_user_repositories(token: str) -> list[dict[str, Any]]:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "SoftwareDependencyArchaeology/1.0", "Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(f"{GITHUB_API_BASE}/user/repos", params={"sort": "updated", "per_page": 100}, headers=headers)
        response.raise_for_status()
        return [{"full_name": repo["full_name"], "name": repo["name"], "html_url": repo["html_url"], "private": repo["private"], "default_branch": repo["default_branch"], "description": repo.get("description")} for repo in response.json()]


async def fetch_repository_branches(repository_url: str, token: str | None = None) -> list[dict[str, Any]]:
    owner, repo = parse_github_url(repository_url)
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "SoftwareDependencyArchaeology/1.0"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(f"{GITHUB_API_BASE}/repos/{owner}/{repo}/branches", params={"per_page": 100}, headers=headers)
        response.raise_for_status()
        return [{"name": branch["name"], "protected": branch.get("protected", False)} for branch in response.json()]


async def scan_and_import_github_repository(
    db: Session,
    mongo_client: Any,
    project_id: UUID,
    repository_url: str,
    branch: str | None = None,
    token: str | None = None
) -> dict[str, Any]:
    """
    Scans a GitHub repository, retrieves manifest files, parses dependencies,
    and updates PostgreSQL and MongoDB.
    """
    owner, repo_name = parse_github_url(repository_url)
    repo_info = await fetch_github_repository_info(owner, repo_name, token)

    target_branch = branch or repo_info["default_branch"]

    # Register/update Repository entity in PostgreSQL
    repo_entity = db.scalar(select(Repository).where(
        Repository.project_id == project_id,
        Repository.provider == "GITHUB",
        Repository.repository_url == repository_url
    ))

    if not repo_entity:
        repo_entity = Repository(
            project_id=project_id,
            provider="GITHUB",
            repository_url=repository_url,
            branch=target_branch,
            commit_hash=None
        )
        db.add(repo_entity)
        db.flush()
    else:
        repo_entity.branch = target_branch

    # Try fetching known manifest files in priority order
    manifests_to_check = [
        ("requirements.txt", "requirements.txt"),
        ("package.json", "package.json"),
        ("package-lock.json", "package-lock.json"),
        ("npm-shrinkwrap.json", "npm-shrinkwrap.json"),
        ("pyproject.toml", "pyproject.toml"),
        ("Pipfile", "Pipfile"),
        ("poetry.lock", "poetry.lock"),
    ]

    parsed_manifests: dict[str, list[dict[str, Any]]] = {}
    raw_manifests: dict[str, str] = {}
    found_manifests = []

    for filename, m_type in manifests_to_check:
        content = await fetch_manifest_content_from_github(owner, repo_name, target_branch, filename, token)
        if content:
            found_manifests.append(filename)
            raw_manifests[filename] = content
            if m_type == "requirements.txt":
                parsed = parse_requirements_txt(content)
            elif m_type == "package.json":
                parsed = parse_package_json(content)
            elif m_type == "package-lock.json":
                parsed = parse_package_lock_json(content)
            elif m_type == "npm-shrinkwrap.json":
                parsed = parse_package_lock_json(content)
            elif m_type == "pyproject.toml":
                parsed = parse_pyproject_toml(content)
            elif m_type == "poetry.lock":
                direct_source = raw_manifests.get("pyproject.toml")
                direct_names = None
                if direct_source:
                    direct_names = {item["name"].casefold() for item in parse_pyproject_toml(direct_source)}
                parsed = parse_poetry_lock(content, direct_names)
            elif m_type == "Pipfile":
                parsed = parse_pipfile(content)
            else:
                parsed = []
            parsed_manifests[filename] = parsed

    detected_dependencies: list[dict[str, Any]] = []
    if "requirements.txt" in parsed_manifests:
        detected_dependencies.extend(parsed_manifests["requirements.txt"])
    python_lock = parsed_manifests.get("poetry.lock")
    if python_lock is not None:
        direct_names = {item["name"].casefold() for item in parsed_manifests.get("requirements.txt", [])}
        if not direct_names and "pyproject.toml" in raw_manifests:
            direct_names = {item["name"].casefold() for item in parse_pyproject_toml(raw_manifests["pyproject.toml"])}
        detected_dependencies = [item for item in detected_dependencies if item.get("ecosystem") != "PyPI"]
        detected_dependencies.extend(parse_poetry_lock(raw_manifests["poetry.lock"], direct_names or None))
    elif "pyproject.toml" in parsed_manifests:
        detected_dependencies = [item for item in detected_dependencies if item.get("ecosystem") != "PyPI"]
        detected_dependencies.extend(parsed_manifests["pyproject.toml"])
    elif "Pipfile" in parsed_manifests:
        detected_dependencies = [item for item in detected_dependencies if item.get("ecosystem") != "PyPI"]
        detected_dependencies.extend(parsed_manifests["Pipfile"])

    npm_lock = parsed_manifests.get("npm-shrinkwrap.json") or parsed_manifests.get("package-lock.json")
    if npm_lock is not None:
        detected_dependencies = [item for item in detected_dependencies if item.get("ecosystem") != "npm"]
        detected_dependencies.extend(npm_lock)
    elif "package.json" in parsed_manifests:
        detected_dependencies.extend(parsed_manifests["package.json"])

    # Resolve the selected branch to an immutable commit for provenance.
    repo_entity.commit_hash = await fetch_github_commit_hash(owner, repo_name, target_branch, token)

    # Ingest dependencies
    scan = ingest_parsed_dependencies(
        db, mongo_client, project_id, detected_dependencies, source="GITHUB", commit_hash=repo_entity.commit_hash,
        raw_manifest=json.dumps(raw_manifests), manifest_type="github_manifests",
    )

    # Run impact analysis and recommendation generator
    alerts = run_vulnerability_impact_analysis(db, project_id)
    recs = generate_recommendations(db, project_id)

    db.flush()

    return {
        "project_id": str(project_id),
        "repository_url": repository_url,
        "owner": owner,
        "repo": repo_name,
        "branch": target_branch,
        "scan_id": str(scan.scan_id),
        "found_manifests": found_manifests,
        "dependency_count": len(detected_dependencies),
        "alerts_generated": len(alerts),
        "recommendations_generated": len(recs)
    }

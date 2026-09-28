import json
import re
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DependencyScan, Package, PackageVersion, ProjectDependency

# Common ecosystem packages dictionary to prevent extracting arbitrary English words in NLP
VERIFIED_PYPI_PACKAGES = {
    "fastapi", "pydantic", "pymongo", "requests", "flask", "django", "sqlalchemy",
    "uvicorn", "numpy", "pandas", "scipy", "scikit-learn", "torch", "transformers",
    "spacy", "celery", "redis", "httpx", "gunicorn", "pytest", "pillow", "alembic"
}
VERIFIED_NPM_PACKAGES = {
    "react", "vue", "express", "next", "lodash", "axios", "typescript",
    "tailwindcss", "webpack", "jest", "vite", "prisma", "graphql", "mongoose"
}


def normalize_package_name(name: str, ecosystem: str) -> str:
    cleaned = name.strip()
    if ecosystem.lower() == "pypi":
        return re.sub(r"[-_.]+", "-", cleaned).lower()
    elif ecosystem.lower() == "npm":
        return cleaned.lower()
    return cleaned


def extract_clean_version(specifier: str) -> str:
    """
    Extracts the clean version number from a version specifier or constraint string (e.g. '^4.18.2' -> '4.18.2').
    """
    if not specifier:
        return "1.0.0"
    match = re.search(r"(\d+\.\d+(?:\.\d+)?)", str(specifier))
    if match:
        return match.group(1)
    return "1.0.0"


def parse_requirements_txt(content: str) -> list[dict[str, Any]]:
    results = []
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        line = line.split("#")[0].strip()
        match = re.match(r"^([a-zA-Z0-9_\-\.]+)(?:\s*([~=><!]=?)\s*([a-zA-Z0-9_\-\.]+))?", line)
        if match:
            pkg_name = match.group(1)
            raw_ver = match.group(3) or ""
            clean_ver = extract_clean_version(raw_ver) if raw_ver else "1.0.0"
            results.append({
                "name": pkg_name,
                "version": clean_ver,
                "ecosystem": "PyPI",
                "dependency_type": "DIRECT",
                "version_constraint": line
            })
    return results


def parse_package_json(content: str | dict[str, Any]) -> list[dict[str, Any]]:
    data = json.loads(content) if isinstance(content, str) else content

    results = []
    deps = data.get("dependencies", {})
    dev_deps = data.get("devDependencies", {})

    for pkg_name, spec in deps.items():
        clean_ver = extract_clean_version(str(spec))
        results.append({
            "name": pkg_name,
            "version": clean_ver,
            "ecosystem": "npm",
            "dependency_type": "DIRECT",
            "version_constraint": str(spec)
        })

    for pkg_name, spec in dev_deps.items():
        clean_ver = extract_clean_version(str(spec))
        results.append({
            "name": pkg_name,
            "version": clean_ver,
            "ecosystem": "npm",
            # ProjectDependency records directness; the schema does not have a
            # separate runtime/development dimension.
            "dependency_type": "DIRECT",
            "version_constraint": str(spec)
        })

    return results


def parse_package_lock_json(content: str | dict[str, Any]) -> list[dict[str, Any]]:
    """
    Parses exact resolved versions from package-lock.json.
    """
    data = json.loads(content) if isinstance(content, str) else content
    results = []

    # Modern npm package-lock format (packages)
    packages_map = data.get("packages", {})
    if packages_map:
        for pkg_path, pkg_info in packages_map.items():
            if not pkg_path:  # Root package
                continue
            pkg_name = pkg_path.replace("node_modules/", "").split("node_modules/")[-1]
            resolved_version = pkg_info.get("version", "1.0.0")
            is_direct = pkg_name in (
                data.get("packages", {}).get("", {}).get("dependencies", {})
                | data.get("packages", {}).get("", {}).get("devDependencies", {})
                | data.get("packages", {}).get("", {}).get("optionalDependencies", {})
            )
            results.append({
                "name": pkg_name,
                "version": resolved_version,
                "ecosystem": "npm",
                "dependency_type": "DIRECT" if is_direct else "TRANSITIVE",
                "version_constraint": f"=={resolved_version}"
            })
    else:
        # Legacy npm format
        deps_map = data.get("dependencies", {})
        def visit(dependencies: dict[str, Any], direct: bool) -> None:
            for pkg_name, pkg_info in dependencies.items():
                resolved_version = pkg_info.get("version", "1.0.0")
                results.append({
                    "name": pkg_name,
                    "version": resolved_version,
                    "ecosystem": "npm",
                    "dependency_type": "DIRECT" if direct else "TRANSITIVE",
                    "version_constraint": f"=={resolved_version}"
                })
                visit(pkg_info.get("dependencies", {}), False)

        visit(deps_map, True)

    return results


def parse_pyproject_toml(content: str) -> list[dict[str, Any]]:
    results = []
    in_deps = False
    for line in content.splitlines():
        line = line.strip()
        if line.startswith("[") and "dependencies" in line.lower():
            in_deps = True
            continue
        elif line.startswith("["):
            in_deps = False

        if in_deps and "=" in line:
            parts = line.split("=", 1)
            name = parts[0].strip().strip('"\'')
            val = parts[1].strip().strip('"\'')
            if name.lower() != "python":
                clean_ver = extract_clean_version(val)
                results.append({
                    "name": name,
                    "version": clean_ver,
                    "ecosystem": "PyPI",
                    "dependency_type": "DIRECT",
                    "version_constraint": val
                })
    return results


def parse_poetry_lock(content: str) -> list[dict[str, Any]]:
    """
    Parses exact resolved versions from poetry.lock.
    """
    results = []
    current_name = None
    current_version = None

    for line in content.splitlines():
        line = line.strip()
        if line == "[[package]]":
            if current_name and current_version:
                results.append({
                    "name": current_name,
                    "version": current_version,
                    "ecosystem": "PyPI",
                    "dependency_type": "DIRECT",
                    "version_constraint": f"=={current_version}"
                })
            current_name = None
            current_version = None
        elif line.startswith("name = "):
            current_name = line.split("=", 1)[1].strip().strip('"\'')
        elif line.startswith("version = "):
            current_version = line.split("=", 1)[1].strip().strip('"\'')

    if current_name and current_version:
        results.append({
            "name": current_name,
            "version": current_version,
            "ecosystem": "PyPI",
            "dependency_type": "DIRECT",
            "version_constraint": f"=={current_version}"
        })

    return results


def extract_dependencies_from_nlp(text: str) -> list[dict[str, Any]]:
    """
    Extract package names and versions from natural language description.
    Requires strict pattern matching (Name + Version e.g., 'FastAPI 0.115') or verified package dictionary match.
    Prevents matching arbitrary text words as packages.
    """
    extracted = []
    found_names = set()

    # Pattern 1: Explicit Package Name + Version number (e.g. "requests 2.31" or "FastAPI==0.115")
    matches = re.findall(r"\b([a-zA-Z0-9_\-\.]+)\s*(?:==|>=|<=|=|v)?\s*([0-9]+\.[0-9]+(?:\.[0-9]+)?)\b", text)

    for name, ver in matches:
        lower_name = name.lower()
        # Verify it's either in verified list or valid identifier length with explicit version number
        if lower_name in VERIFIED_PYPI_PACKAGES or lower_name in VERIFIED_NPM_PACKAGES or len(name) >= 3:
            ecosystem = "npm" if lower_name in VERIFIED_NPM_PACKAGES else "PyPI"
            norm_name = normalize_package_name(name, ecosystem)
            if norm_name not in found_names:
                found_names.add(norm_name)
                extracted.append({
                    "name": name,
                    "normalized_name": norm_name,
                    "version": ver,
                    "ecosystem": ecosystem,
                    "confidence": 0.95 if (lower_name in VERIFIED_PYPI_PACKAGES or lower_name in VERIFIED_NPM_PACKAGES) else 0.80
                })

    # Pattern 2: Single word mentions ONLY if in verified package dictionary
    words = text.split()
    for word in words:
        clean_word = re.sub(r"[^\w\.-]", "", word)
        lower_word = clean_word.lower()
        if (lower_word in VERIFIED_PYPI_PACKAGES or lower_word in VERIFIED_NPM_PACKAGES) and lower_word not in found_names:
            ecosystem = "npm" if lower_word in VERIFIED_NPM_PACKAGES else "PyPI"
            norm_name = normalize_package_name(clean_word, ecosystem)
            found_names.add(norm_name)
            extracted.append({
                "name": clean_word,
                "normalized_name": norm_name,
                "version": "1.0.0",
                "ecosystem": ecosystem,
                "confidence": 0.85
            })

    return extracted


def ingest_parsed_dependencies(
    db: Session,
    mongo_client: Any,
    project_id: UUID,
    dependencies: list[dict[str, Any]],
    source: str = "MANIFEST",
    commit_hash: str | None = None
) -> DependencyScan:
    """
    Transactions: Inserts raw manifest to MongoDB (if available) and updates PostgreSQL Package, PackageVersion,
    ProjectDependency, and DependencyScan.
    """
    # 1. Create Scan record
    scan = DependencyScan(
        project_id=project_id,
        repository_commit=commit_hash,
        timestamp=datetime.now(timezone.utc),
        status="RUNNING",
        dependency_count=len(dependencies),
        vulnerability_count=0
    )
    db.add(scan)
    db.flush()

    # 2. Store raw document snapshot in MongoDB
    if mongo_client:
        try:
            mongo_db = mongo_client.archaeology_raw
            mongo_db.package_manifests.insert_one({
                "project_id": str(project_id),
                "scan_id": str(scan.scan_id),
                "source": source,
                "commit_hash": commit_hash,
                "dependencies": dependencies
            })
        except Exception:
            raise

    # 3. Process each dependency into PostgreSQL
    for item in dependencies:
        ecosystem = item.get("ecosystem", "PyPI")
        raw_name = item["name"]
        norm_name = normalize_package_name(raw_name, ecosystem)
        version_str = item.get("version", "1.0.0")
        dep_type = item.get("dependency_type", "DIRECT")

        canonical_id = f"{ecosystem.lower()}/{norm_name}"

        # Find or create Package
        package = db.scalar(select(Package).where(Package.canonical_identifier == canonical_id))
        if not package:
            package = Package(
                name=raw_name,
                ecosystem=ecosystem,
                canonical_identifier=canonical_id
            )
            db.add(package)
            db.flush()

        # Find or create PackageVersion
        pkg_ver = db.scalar(select(PackageVersion).where(
            PackageVersion.package_id == package.package_id,
            PackageVersion.version == version_str
        ))
        if not pkg_ver:
            pkg_ver = PackageVersion(
                package_id=package.package_id,
                version=version_str
            )
            db.add(pkg_ver)
            db.flush()

        # Check existing ProjectDependency for this project and version
        existing_proj_dep = db.scalar(select(ProjectDependency).where(
            ProjectDependency.project_id == project_id,
            ProjectDependency.package_version_id == pkg_ver.package_version_id,
            ProjectDependency.scan_id == scan.scan_id
        ))
        if not existing_proj_dep:
            proj_dep = ProjectDependency(
                project_id=project_id,
                package_version_id=pkg_ver.package_version_id,
                dependency_type=dep_type,
                source=source,
                scan_id=scan.scan_id
            )
            db.add(proj_dep)

    scan.status = "COMPLETED"
    db.flush()
    return scan

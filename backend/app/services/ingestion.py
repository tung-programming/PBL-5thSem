from typing import Any
import json
import re
from uuid import UUID

from packaging.version import InvalidVersion, Version
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DependencyScan, Package, PackageVersion, ProjectDependency


def normalize_package_name(name: str, ecosystem: str) -> str:
    cleaned = name.strip()
    if ecosystem.lower() == "pypi":
        return re.sub(r"[-_.]+", "-", cleaned).lower()
    elif ecosystem.lower() == "npm":
        return cleaned.lower()
    return cleaned


def parse_requirements_txt(content: str) -> list[dict[str, Any]]:
    results = []
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        # Strip comments
        line = line.split("#")[0].strip()
        # Regex matching name and optional version operator/version
        match = re.match(r"^([a-zA-Z0-9_\-\.]+)(?:\s*([~=><!]=?)\s*([a-zA-Z0-9_\-\.]+))?", line)
        if match:
            pkg_name = match.group(1)
            version = match.group(3) or "0.0.0"
            # Clean version
            version = re.sub(r"[^0-9a-zA-Z\.]", "", version) or "0.0.0"
            results.append({
                "name": pkg_name,
                "version": version,
                "ecosystem": "PyPI",
                "dependency_type": "DIRECT",
                "version_constraint": line
            })
    return results


def parse_package_json(content: str | dict[str, Any]) -> list[dict[str, Any]]:
    if isinstance(content, str):
        data = json.loads(content)
    else:
        data = content

    results = []
    deps = data.get("dependencies", {})
    dev_deps = data.get("devDependencies", {})

    for pkg_name, spec in deps.items():
        clean_version = re.sub(r"[^0-9\.]", "", str(spec)).strip() or "1.0.0"
        results.append({
            "name": pkg_name,
            "version": clean_version,
            "ecosystem": "npm",
            "dependency_type": "DIRECT",
            "version_constraint": str(spec)
        })

    for pkg_name, spec in dev_deps.items():
        clean_version = re.sub(r"[^0-9\.]", "", str(spec)).strip() or "1.0.0"
        results.append({
            "name": pkg_name,
            "version": clean_version,
            "ecosystem": "npm",
            "dependency_type": "TRANSITIVE" if "dev" in pkg_name else "DIRECT",
            "version_constraint": str(spec)
        })

    return results


def parse_pyproject_toml(content: str) -> list[dict[str, Any]]:
    results = []
    # Basic parsing for standard [tool.poetry.dependencies] or dependencies array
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
                clean_ver = re.sub(r"[^0-9\.]", "", val) or "0.1.0"
                results.append({
                    "name": name,
                    "version": clean_ver,
                    "ecosystem": "PyPI",
                    "dependency_type": "DIRECT",
                    "version_constraint": val
                })
    return results


def extract_dependencies_from_nlp(text: str) -> list[dict[str, Any]]:
    """
    Extract package names and versions from natural language description.
    Example: "I built a FastAPI backend using FastAPI 0.115, Pydantic 2.9, PyMongo 4.8 and requests 2.32."
    """
    extracted = []
    # Known common package patterns
    common_pypi = ["fastapi", "pydantic", "pymongo", "requests", "flask", "django", "sqlalchemy", "uvicorn", "numpy", "pandas", "scipy", "scikit-learn", "torch", "transformers", "spacy"]
    common_npm = ["react", "vue", "express", "next", "lodash", "axios", "typescript", "tailwindcss", "webpack"]

    words = text.split()
    # Pattern for Package Name + Version (e.g., "FastAPI 0.115" or "requests==2.32" or "Pydantic 2.9")
    matches = re.findall(r"([a-zA-Z0-9_\-\.]+)\s*(?:==|>=|<=|=|v)?\s*([0-9]+\.[0-9]+(?:\.[0-9]+)?)", text)
    
    found_names = set()
    for name, ver in matches:
        lower_name = name.lower()
        if lower_name in common_pypi or lower_name in common_npm or len(name) > 2:
            ecosystem = "npm" if lower_name in common_npm else "PyPI"
            norm_name = normalize_package_name(name, ecosystem)
            if norm_name not in found_names:
                found_names.add(norm_name)
                extracted.append({
                    "name": name,
                    "normalized_name": norm_name,
                    "version": ver,
                    "ecosystem": ecosystem,
                    "confidence": 0.95 if (lower_name in common_pypi or lower_name in common_npm) else 0.80
                })

    # Catch single package mentions without explicit version numbers
    for word in words:
        clean_word = re.sub(r"[^\w\.-]", "", word)
        lower_word = clean_word.lower()
        if (lower_word in common_pypi or lower_word in common_npm) and lower_word not in found_names:
            ecosystem = "npm" if lower_word in common_npm else "PyPI"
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
    Transactions: Inserts raw manifest to MongoDB and updates PostgreSQL Package, PackageVersion,
    ProjectDependency, and DependencyScan.
    """
    # 1. Create Scan record
    scan = DependencyScan(
        project_id=project_id,
        repository_commit=commit_hash,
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
                "dependencies": dependencies
            })
        except Exception:
            pass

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
            ProjectDependency.package_version_id == pkg_ver.package_version_id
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

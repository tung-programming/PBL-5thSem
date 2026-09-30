import json
import re
import tomllib
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Dependency, DependencyScan, Package, PackageVersion, ProjectDependency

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


def _manifest_version(constraint: str) -> str:
    """Do not treat a version range as an installed version."""
    exact = re.fullmatch(r"\s*(?:==|=)\s*([0-9][0-9A-Za-z.+!_-]*)\s*", constraint)
    return exact.group(1) if exact else "UNRESOLVED"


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
            clean_ver = _manifest_version(line[len(pkg_name):].strip()) if raw_ver else "UNRESOLVED"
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
        clean_ver = _manifest_version(str(spec))
        results.append({
            "name": pkg_name,
            "version": clean_ver,
            "ecosystem": "npm",
            "dependency_type": "DIRECT",
            "version_constraint": str(spec)
        })

    for pkg_name, spec in dev_deps.items():
        clean_ver = _manifest_version(str(spec))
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
        root_dependencies = (
            data.get("packages", {}).get("", {}).get("dependencies", {})
            | data.get("packages", {}).get("", {}).get("devDependencies", {})
            | data.get("packages", {}).get("", {}).get("optionalDependencies", {})
        )
        path_lookup = {path: info for path, info in packages_map.items() if path}
        for pkg_path, pkg_info in packages_map.items():
            if not pkg_path:  # Root package
                continue
            pkg_name = pkg_path.replace("node_modules/", "").split("node_modules/")[-1]
            resolved_version = pkg_info.get("version", "1.0.0")
            is_direct = pkg_name in root_dependencies
            parts = pkg_path.split("/")
            install_points = [i for i, part in enumerate(parts) if part == "node_modules"]
            parent_name = None
            parent_version = None
            if len(install_points) > 1:
                parent_start = install_points[-2]
                parent_name = parts[parent_start + 1]
                if parent_name.startswith("@") and parent_start + 2 < len(parts):
                    parent_name = f"{parent_name}/{parts[parent_start + 2]}"
                parent_path = "/".join(parts[:install_points[-1]])
                parent_version = path_lookup.get(parent_path, {}).get("version")
            item = {
                "name": pkg_name,
                "version": resolved_version,
                "ecosystem": "npm",
                "dependency_type": "DIRECT" if is_direct else "TRANSITIVE",
                "version_constraint": f"=={resolved_version}"
            }
            if parent_name:
                item["parent_name"] = parent_name
                item["parent_version"] = parent_version
            for child_name, constraint in pkg_info.get("dependencies", {}).items():
                item.setdefault("declared_dependencies", []).append({"name": child_name, "constraint": str(constraint)})
            results.append(item)
    else:
        # Legacy npm format
        deps_map = data.get("dependencies", {})
        def visit(dependencies: dict[str, Any], direct: bool, parent: dict[str, str] | None = None) -> None:
            for pkg_name, pkg_info in dependencies.items():
                resolved_version = pkg_info.get("version", "1.0.0")
                item = {
                    "name": pkg_name,
                    "version": resolved_version,
                    "ecosystem": "npm",
                    "dependency_type": "DIRECT" if direct else "TRANSITIVE",
                    "version_constraint": f"=={resolved_version}"
                }
                if parent:
                    item["parent_name"] = parent["name"]
                    item["parent_version"] = parent["version"]
                results.append(item)
                visit(pkg_info.get("dependencies", {}), False, {"name": pkg_name, "version": resolved_version})

        visit(deps_map, True)

    return results


def parse_pyproject_toml(content: str) -> list[dict[str, Any]]:
    data = tomllib.loads(content)
    results: list[dict[str, Any]] = []
    poetry_deps = data.get("tool", {}).get("poetry", {}).get("dependencies", {})
    for name, spec in poetry_deps.items():
        if name.casefold() == "python":
            continue
        constraint = str(spec.get("version", "*")) if isinstance(spec, dict) else str(spec)
        results.append({"name": name, "version": _manifest_version(constraint), "ecosystem": "PyPI", "dependency_type": "DIRECT", "version_constraint": constraint})
    for dependency in data.get("project", {}).get("dependencies", []):
        match = re.match(r"\s*([A-Za-z0-9_.-]+)", dependency)
        if not match:
            continue
        name = match.group(1)
        constraint = dependency[match.end():].split(";")[0].strip() or "*"
        results.append({"name": name, "version": _manifest_version(constraint), "ecosystem": "PyPI", "dependency_type": "DIRECT", "version_constraint": constraint})
    return results


def parse_poetry_lock(content: str, direct_packages: set[str] | None = None) -> list[dict[str, Any]]:
    """
    Parses exact resolved versions from poetry.lock.
    """
    data = tomllib.loads(content)
    results = []
    lock_packages = data.get("package", [])
    referenced = {normalize_package_name(child_name, "PyPI") for package in lock_packages for child_name in package.get("dependencies", {})}
    if direct_packages is None:
        direct_packages = {normalize_package_name(package.get("name", ""), "PyPI") for package in lock_packages} - referenced
    for package in lock_packages:
        name, version = package.get("name"), package.get("version")
        if not name or not version:
            continue
        direct = normalize_package_name(name, "PyPI") in direct_packages
        item = {"name": name, "version": version, "ecosystem": "PyPI", "dependency_type": "DIRECT" if direct else "TRANSITIVE", "version_constraint": f"=={version}"}
        for child_name, child_spec in package.get("dependencies", {}).items():
            constraint = child_spec.get("version", "*") if isinstance(child_spec, dict) else child_spec
            item.setdefault("declared_dependencies", []).append({"name": child_name, "constraint": str(constraint)})
        results.append(item)
    return results


def parse_pipfile(content: str) -> list[dict[str, Any]]:
    data = tomllib.loads(content)
    results = []
    for section in ("packages", "dev-packages"):
        for name, spec in data.get(section, {}).items():
            constraint = str(spec.get("version", "*")) if isinstance(spec, dict) else str(spec)
            results.append({"name": name, "version": _manifest_version(constraint), "ecosystem": "PyPI", "dependency_type": "DIRECT", "version_constraint": constraint})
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
    commit_hash: str | None = None,
    raw_manifest: str | None = None,
    manifest_type: str | None = None,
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
            mongo_db.package_manifests.update_one(
                {"project_id": str(project_id), "scan_id": str(scan.scan_id)},
                {"$set": {
                    "project_id": str(project_id), "scan_id": str(scan.scan_id),
                    "source": source, "commit_hash": commit_hash,
                    "manifest_type": manifest_type, "raw_content": raw_manifest,
                    "dependencies": dependencies, "stored_at": datetime.now(timezone.utc).isoformat(),
                }}, upsert=True,
            )
        except Exception:
            raise

    # Prefer direct declarations when multiple paths resolve to the same version.
    dependencies = sorted(dependencies, key=lambda item: item.get("dependency_type") != "DIRECT")
    package_versions: dict[tuple[str, str, str], PackageVersion] = {}

    # 3. Process each dependency into PostgreSQL
    for item in dependencies:
        ecosystem = item.get("ecosystem", "PyPI")
        raw_name = item["name"]
        norm_name = normalize_package_name(raw_name, ecosystem)
        version_str = item.get("version", "1.0.0")
        dep_type = item.get("dependency_type", "DIRECT")

        ecosystem_slug = {"pypi": "pypi", "npm": "npm"}.get(ecosystem.casefold(), ecosystem.casefold())
        canonical_id = f"pkg:{ecosystem_slug}/{norm_name}"

        # Find or create Package
        package = db.scalar(select(Package).where(Package.canonical_identifier == canonical_id))
        if package is None:
            # Earlier project snapshots used non-PURL identifiers. Match by
            # ecosystem/name before inserting to avoid colliding with those rows.
            package = db.scalar(select(Package).where(
                Package.ecosystem.ilike(ecosystem),
                Package.name.ilike(raw_name),
            ))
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
        package_versions[(ecosystem.casefold(), norm_name.casefold(), version_str)] = pkg_ver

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
        elif dep_type == "DIRECT" and existing_proj_dep.dependency_type != "DIRECT":
            existing_proj_dep.dependency_type = "DIRECT"

    # Lockfiles expose parent relationships. Persist them in the normalized
    # package graph so recursive graph and risk paths use observed edges.
    for item in dependencies:
        ecosystem = item.get("ecosystem", "PyPI")
        child_name = normalize_package_name(item["name"], ecosystem)
        child_version = str(item.get("version", "1.0.0"))
        parent_ver_for_declarations = package_versions.get((ecosystem.casefold(), child_name.casefold(), child_version))
        for declaration in item.get("declared_dependencies", []):
            target_name = normalize_package_name(str(declaration["name"]), ecosystem)
            candidates = [
                version for (candidate_ecosystem, candidate_name, _), version in package_versions.items()
                if candidate_ecosystem == ecosystem.casefold() and candidate_name == target_name
            ]
            if parent_ver_for_declarations and candidates:
                target_ver = candidates[0]
                constraint = str(declaration.get("constraint") or "*")
                existing_edge = db.scalar(select(Dependency).where(
                    Dependency.source_package_version_id == parent_ver_for_declarations.package_version_id,
                    Dependency.target_package_id == target_ver.package_id,
                    Dependency.version_constraint == constraint,
                ))
                if not existing_edge:
                    db.add(Dependency(source_package_version_id=parent_ver_for_declarations.package_version_id, target_package_id=target_ver.package_id, version_constraint=constraint, dependency_type="RUNTIME"))
        if item.get("parent_name") and item.get("parent_version"):
            parent_name = normalize_package_name(str(item["parent_name"]), ecosystem)
            parent_version = str(item["parent_version"])
            parent_ver = package_versions.get((ecosystem.casefold(), parent_name.casefold(), parent_version))
            child_ver = package_versions.get((ecosystem.casefold(), child_name.casefold(), child_version))
            if parent_ver and child_ver:
                constraint = str(item.get("version_constraint", f"=={child_version}"))
                edge = db.scalar(select(Dependency).where(
                    Dependency.source_package_version_id == parent_ver.package_version_id,
                    Dependency.target_package_id == child_ver.package_id,
                    Dependency.version_constraint == constraint,
                ))
                if not edge:
                    db.add(Dependency(source_package_version_id=parent_ver.package_version_id, target_package_id=child_ver.package_id, version_constraint=constraint, dependency_type="RUNTIME"))

    scan.status = "COMPLETED"
    db.flush()
    return scan

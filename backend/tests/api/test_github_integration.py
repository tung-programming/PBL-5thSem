from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
import pytest

from app.services.github import parse_github_url


def test_parse_github_url():
    owner, repo = parse_github_url("https://github.com/fastapi/fastapi")
    assert owner == "fastapi"
    assert repo == "fastapi"

    owner, repo = parse_github_url("http://github.com/pydantic/pydantic.git")
    assert owner == "pydantic"
    assert repo == "pydantic"

    with pytest.raises(ValueError):
        parse_github_url("https://invalid-url.com/something")


@pytest.mark.anyio
async def test_github_import_api(client: TestClient, auth_headers: dict):
    # 1. Create project
    res = client.post("/api/v1/projects", json={"name": "GitHub Project", "source_type": "GITHUB"}, headers=auth_headers)
    assert res.status_code == 201
    proj_id = res.json()["project_id"]

    # Mock fetch_manifest_content_from_github and fetch_github_repository_info
    mock_repo_info = {
        "owner": "fastapi",
        "repo": "fastapi",
        "name": "fastapi",
        "full_name": "fastapi/fastapi",
        "description": "FastAPI framework",
        "default_branch": "main",
        "stargazers_count": 70000,
        "html_url": "https://github.com/fastapi/fastapi"
    }

    async def mock_fetch_manifest(owner, repo, branch, file_path, token=None):
        if file_path == "requirements.txt":
            return "requests==2.31.0\npydantic==2.9.0"
        return None

    with patch("app.services.github.fetch_github_repository_info", new=AsyncMock(return_value=mock_repo_info)), \
         patch("app.services.github.fetch_manifest_content_from_github", new=AsyncMock(side_effect=mock_fetch_manifest)), \
         patch("app.services.github.fetch_github_commit_hash", new=AsyncMock(return_value="abc123")):

        res = client.post(
            f"/api/v1/github/projects/{proj_id}/import",
            json={"repository_url": "https://github.com/fastapi/fastapi", "branch": "main"},
            headers=auth_headers
        )

        assert res.status_code == 201
        data = res.json()
        assert data["owner"] == "fastapi"
        assert data["repo"] == "fastapi"
        assert data["dependency_count"] == 2
        assert "requirements.txt" in data["found_manifests"]

    # Verify repository registered in project
    res = client.get(f"/api/v1/projects/{proj_id}/repositories", headers=auth_headers)
    assert res.status_code == 200
    repos = res.json()["items"]
    assert len(repos) == 1
    assert repos[0]["provider"] == "GITHUB"

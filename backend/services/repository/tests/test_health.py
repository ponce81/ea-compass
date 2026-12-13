import pytest
from httpx import AsyncClient


async def test_health_returns_ok(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "repository", "env": "test"}


async def test_health_rejects_post(client: AsyncClient) -> None:
    response = await client.post("/health")

    assert response.status_code == 405


@pytest.mark.parametrize("path", ["/healthz", "/Health", "/does-not-exist"])
async def test_unknown_paths_return_404(client: AsyncClient, path: str) -> None:
    response = await client.get(path)

    assert response.status_code == 404

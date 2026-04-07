from __future__ import annotations

import asyncio
import os

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app, container
from app.models import JobStatus


def _request_payload() -> dict:
    return {
        "repo_url": "https://example.com/repo.git",
        "commit_hash": "abc123",
        "build_config": {"language": "node", "build_cmd": "npm run build"},
    }


async def _wait_for_terminal(job_id: str, timeout_seconds: float = 5.0) -> dict:
    deadline = asyncio.get_event_loop().time() + timeout_seconds
    while asyncio.get_event_loop().time() < deadline:
        snapshot = container.store.get(job_id)
        if snapshot is not None and snapshot.status in {JobStatus.SUCCESS, JobStatus.FAILED}:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                status_resp = await client.get(f"/status/{job_id}")
                return status_resp.json()
        next_job = await container.queue.get()
        await container.scheduler.process_once(next_job)
        await asyncio.sleep(0.01)
    raise AssertionError("Job did not reach terminal state in time")


@pytest.mark.asyncio
async def test_create_job_and_process_successfully() -> None:
    container.store.clear()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/build", json=_request_payload())
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "queued"
        assert body["job_id"]

        terminal = await _wait_for_terminal(body["job_id"])
        assert terminal["status"] == "success"
        assert terminal["artifact_hash"] is not None

        result_resp = await client.get(f"/result/{body['job_id']}")
        assert result_resp.status_code == 200
        result_body = result_resp.json()
        assert result_body["status"] == "success"
        assert isinstance(result_body["logs"], list)


@pytest.mark.asyncio
async def test_unknown_job_returns_404() -> None:
    container.store.clear()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/status/does-not-exist")
        assert response.status_code == 404


@pytest.mark.asyncio
async def test_retry_then_fail_when_worker_keeps_failing() -> None:
    container.store.clear()
    os.environ["HERMBUILD_FORCE_WORKER_FAIL"] = "1"
    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/build", json=_request_payload())
            assert response.status_code == 200
            job_id = response.json()["job_id"]
            terminal = await _wait_for_terminal(job_id, timeout_seconds=8.0)
            assert terminal["status"] == "failed"
            snapshot = container.store.get(job_id)
            assert snapshot is not None
            assert snapshot.retry_count == 3
    finally:
        os.environ.pop("HERMBUILD_FORCE_WORKER_FAIL", None)

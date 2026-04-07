from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import APIRouter, HTTPException

from app.models import BuildRequest, BuildResponse, ResultResponse, StatusResponse

if TYPE_CHECKING:
    from app.main import AppContainer


def build_router(container: "AppContainer") -> APIRouter:
    router = APIRouter()

    @router.post("/build", response_model=BuildResponse)
    async def create_build(request: BuildRequest) -> BuildResponse:
        job = container.create_job(request)
        await container.queue.put(job.job_id)
        return BuildResponse(job_id=job.job_id, status=job.status)

    @router.get("/status/{job_id}", response_model=StatusResponse)
    async def get_status(job_id: str) -> StatusResponse:
        job = container.store.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="job not found")
        return StatusResponse(
            job_id=job.job_id, status=job.status, artifact_hash=job.artifact_hash
        )

    @router.get("/result/{job_id}", response_model=ResultResponse)
    async def get_result(job_id: str) -> ResultResponse:
        job = container.store.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="job not found")
        return ResultResponse(
            job_id=job.job_id,
            status=job.status,
            artifact_hash=job.artifact_hash,
            logs=job.logs,
        )

    return router

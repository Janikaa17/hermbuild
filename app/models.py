from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class JobStatus(str, Enum):
    QUEUED = "queued"
    PREPARING = "preparing"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"


class BuildConfig(BaseModel):
    language: str = Field(..., min_length=1)
    build_cmd: str = Field(..., min_length=1)


class BuildRequest(BaseModel):
    repo_url: str = Field(..., min_length=1)
    commit_hash: str = Field(..., min_length=1)
    build_config: BuildConfig


class BuildResponse(BaseModel):
    job_id: str
    status: JobStatus


class StatusResponse(BaseModel):
    job_id: str
    status: JobStatus
    artifact_hash: Optional[str] = None


class ResultResponse(BaseModel):
    job_id: str
    status: JobStatus
    artifact_hash: Optional[str] = None
    logs: list[str] = Field(default_factory=list)


class BuildJob(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    job_id: str
    repo_url: str
    commit_hash: str
    build_config: BuildConfig
    status: JobStatus
    created_at: datetime
    source_bundle_path: Optional[str] = None
    dependency_bundle_path: Optional[str] = None
    source_hash: Optional[str] = None
    dependency_hash: Optional[str] = None
    artifact_hash: Optional[str] = None
    logs: list[str] = Field(default_factory=list)
    retry_count: int = 0

    @classmethod
    def from_request(cls, request: BuildRequest) -> "BuildJob":
        return cls(
            job_id=str(uuid4()),
            repo_url=request.repo_url,
            commit_hash=request.commit_hash,
            build_config=request.build_config,
            status=JobStatus.QUEUED,
            created_at=datetime.now(timezone.utc),
        )

    def apply_immutable_input_metadata(self, metadata: dict[str, Any]) -> None:
        if self.source_hash is not None or self.dependency_hash is not None:
            raise ValueError("Input hashes are immutable once set")
        self.source_bundle_path = str(metadata["source_bundle_path"])
        self.dependency_bundle_path = str(metadata["dependency_bundle_path"])
        self.source_hash = str(metadata["source_hash"])
        self.dependency_hash = str(metadata["dependency_hash"])

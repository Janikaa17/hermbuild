from __future__ import annotations

from copy import deepcopy
from threading import RLock
from typing import Optional

from app.models import BuildJob, JobStatus


class JobStore:
    def __init__(self) -> None:
        self._jobs: dict[str, BuildJob] = {}
        self._lock = RLock()

    def create(self, job: BuildJob) -> BuildJob:
        with self._lock:
            self._jobs[job.job_id] = job
            return deepcopy(job)

    def get(self, job_id: str) -> Optional[BuildJob]:
        with self._lock:
            job = self._jobs.get(job_id)
            return deepcopy(job) if job is not None else None

    def set_status(self, job_id: str, status: JobStatus) -> BuildJob:
        with self._lock:
            job = self._jobs[job_id]
            job.status = status
            return deepcopy(job)

    def increment_retry(self, job_id: str) -> BuildJob:
        with self._lock:
            job = self._jobs[job_id]
            job.retry_count += 1
            return deepcopy(job)

    def append_logs(self, job_id: str, lines: list[str]) -> BuildJob:
        with self._lock:
            job = self._jobs[job_id]
            job.logs.extend(lines)
            return deepcopy(job)

    def set_input_metadata(self, job_id: str, metadata: dict[str, str]) -> BuildJob:
        with self._lock:
            job = self._jobs[job_id]
            job.apply_immutable_input_metadata(metadata)
            return deepcopy(job)

    def set_artifact_hash(self, job_id: str, artifact_hash: str) -> BuildJob:
        with self._lock:
            job = self._jobs[job_id]
            job.artifact_hash = artifact_hash
            return deepcopy(job)

    def clear(self) -> None:
        with self._lock:
            self._jobs.clear()

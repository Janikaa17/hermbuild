from __future__ import annotations

import asyncio
from typing import Optional

from app.models import JobStatus
from app.module2_client import Module2Client
from app.queue import JobQueue
from app.store import JobStore
from app.worker import WorkerClient


class Scheduler:
    def __init__(
        self,
        store: JobStore,
        queue: JobQueue,
        module2: Module2Client,
        worker: WorkerClient,
        max_retries: int = 2,
    ) -> None:
        self.store = store
        self.queue = queue
        self.module2 = module2
        self.worker = worker
        self.max_retries = max_retries
        self._task: Optional[asyncio.Task] = None
        self._running = False

    async def start(self) -> None:
        if self._task is not None:
            return
        self._running = True
        self._task = asyncio.create_task(self._run_loop(), name="hermbuild-scheduler")

    async def stop(self) -> None:
        self._running = False
        if self._task is None:
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass
        self._task = None

    async def _run_loop(self) -> None:
        while self._running:
            job_id = await self.queue.get()
            await self.process_once(job_id)

    async def process_once(self, job_id: str) -> None:
        job = self.store.get(job_id)
        if job is None:
            return

        try:
            self.store.set_status(job_id, JobStatus.PREPARING)
            job = self.store.get(job_id)
            assert job is not None
            metadata = await self.module2.prepare_inputs(job)
            self.store.set_input_metadata(job_id, metadata)

            self.store.set_status(job_id, JobStatus.RUNNING)
            job = self.store.get(job_id)
            assert job is not None
            artifact_hash, logs = await self.worker.run(job)
            self.store.append_logs(job_id, logs)
            self.store.set_artifact_hash(job_id, artifact_hash)
            self.store.set_status(job_id, JobStatus.SUCCESS)
        except Exception as exc:
            self.store.append_logs(job_id, [f"error: {exc}"])
            snapshot = self.store.increment_retry(job_id)
            if snapshot.retry_count <= self.max_retries:
                self.store.set_status(job_id, JobStatus.QUEUED)
                await self.queue.put(job_id)
            else:
                self.store.set_status(job_id, JobStatus.FAILED)

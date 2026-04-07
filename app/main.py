from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import build_router
from app.models import BuildJob, BuildRequest
from app.module2_client import Module2Client
from app.queue import JobQueue
from app.scheduler import Scheduler
from app.store import JobStore
from app.worker import WorkerClient


class AppContainer:
    def __init__(self) -> None:
        self.store = JobStore()
        self.queue = JobQueue()
        self.module2 = Module2Client()
        self.worker = WorkerClient()
        self.scheduler = Scheduler(
            store=self.store,
            queue=self.queue,
            module2=self.module2,
            worker=self.worker,
            max_retries=2,
        )

    def create_job(self, request: BuildRequest) -> BuildJob:
        job = BuildJob.from_request(request)
        return self.store.create(job)


container = AppContainer()


@asynccontextmanager
async def lifespan(_: FastAPI):
    await container.scheduler.start()
    try:
        yield
    finally:
        await container.scheduler.stop()


app = FastAPI(title="HermBuild Orchestrator", lifespan=lifespan)
app.include_router(build_router(container))

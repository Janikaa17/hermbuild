from __future__ import annotations

import asyncio
import json
import os
import sys

from app.models import BuildJob


class WorkerError(RuntimeError):
    pass


class WorkerClient:
    async def run(self, job: BuildJob) -> tuple[str, list[str]]:
        if job.source_bundle_path is None or job.dependency_bundle_path is None:
            raise WorkerError("Missing prepared input bundle paths")
        if job.source_hash is None or job.dependency_hash is None:
            raise WorkerError("Missing prepared input hashes")

        env = os.environ.copy()
        env["TZ"] = "UTC"
        env["LANG"] = "C.UTF-8"
        env["LC_ALL"] = "C.UTF-8"
        env["HERMBUILD_BUILD_TIMESTAMP"] = "1700000000"

        command = [
            sys.executable,
            "-m",
            "app.worker_runner",
            "--source-bundle-path",
            job.source_bundle_path,
            "--dependency-bundle-path",
            job.dependency_bundle_path,
            "--source-hash",
            job.source_hash,
            "--dependency-hash",
            job.dependency_hash,
            "--build-config",
            job.build_config.model_dump_json(),
            "--job-id",
            job.job_id,
        ]

        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
        )
        stdout, stderr = await process.communicate()
        lines: list[str] = []
        if stdout:
            lines.extend(stdout.decode("utf-8").strip().splitlines())
        if stderr:
            lines.extend(stderr.decode("utf-8").strip().splitlines())
        lines = [line for line in lines if line]

        if process.returncode != 0:
            raise WorkerError(f"Worker failed with code {process.returncode}")
        if not lines:
            raise WorkerError("Worker produced no output")
        try:
            payload = json.loads(lines[-1])
            artifact_hash = payload["artifact_hash"]
        except (json.JSONDecodeError, KeyError) as exc:
            raise WorkerError("Invalid worker output payload") from exc

        return artifact_hash, lines

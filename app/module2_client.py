from __future__ import annotations

import hashlib

from app.models import BuildJob


class Module2Client:
    async def prepare_inputs(self, job: BuildJob) -> dict[str, str]:
        source_fingerprint = f"{job.repo_url}@{job.commit_hash}"
        dependency_fingerprint = f"{job.build_config.language}:{job.build_config.build_cmd}"
        return {
            "source_bundle_path": f"/tmp/hermbuild/{job.job_id}/source.bundle",
            "dependency_bundle_path": f"/tmp/hermbuild/{job.job_id}/deps.bundle",
            "source_hash": hashlib.sha256(source_fingerprint.encode("utf-8")).hexdigest(),
            "dependency_hash": hashlib.sha256(
                dependency_fingerprint.encode("utf-8")
            ).hexdigest(),
        }

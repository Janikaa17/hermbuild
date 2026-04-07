from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-bundle-path", required=True)
    parser.add_argument("--dependency-bundle-path", required=True)
    parser.add_argument("--source-hash", required=True)
    parser.add_argument("--dependency-hash", required=True)
    parser.add_argument("--build-config", required=True)
    parser.add_argument("--job-id", required=True)
    args = parser.parse_args()

    build_config = json.loads(args.build_config)
    if os.getenv("HERMBUILD_FORCE_WORKER_FAIL") == "1":
        print("worker: forced failure for testing")
        return 2

    deterministic_timestamp = os.getenv("HERMBUILD_BUILD_TIMESTAMP", "1700000000")
    fingerprint = "|".join(
        [
            args.job_id,
            args.source_bundle_path,
            args.dependency_bundle_path,
            args.source_hash,
            args.dependency_hash,
            build_config.get("language", ""),
            build_config.get("build_cmd", ""),
            deterministic_timestamp,
        ]
    )
    artifact_hash = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()
    result = {"artifact_hash": artifact_hash}
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())

# HermBuild Module 1 (Orchestrator)

Local MVP implementation of the HermBuild Orchestrator control plane.

## Features

- Async, job-based API:
  - `POST /build`
  - `GET /status/{job_id}`
  - `GET /result/{job_id}`
- In-memory thread-safe job store
- FIFO queue + background scheduler
- Module 2 integration contract (stubbed)
- Subprocess worker execution (TEE simulation)
- Retry on failure (`max_retries=2`, total attempts up to 3)
- Result aggregation with artifact hash and logs

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
```

## Run API

```bash
source .venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

## Smoke Test Locally

Create a build job:

```bash
curl -s -X POST http://127.0.0.1:8000/build \
  -H "Content-Type: application/json" \
  -d '{
    "repo_url":"https://example.com/repo.git",
    "commit_hash":"abc123",
    "build_config":{"language":"node","build_cmd":"npm run build"}
  }'
```

Poll status:

```bash
curl -s http://127.0.0.1:8000/status/<job_id>
```

Fetch result:

```bash
curl -s http://127.0.0.1:8000/result/<job_id>
```

## Run Tests

```bash
source .venv/bin/activate
pytest -q
```

## Notes on Trust Model

- Orchestrator is untrusted control plane.
- Input hashes (`source_hash`, `dependency_hash`) are treated as immutable once set.
- Worker computes deterministic artifact hash from prepared inputs and fixed execution env metadata.

# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

Environment setup:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
```

Run the API (FastAPI + uvicorn, port 8000):
```bash
uvicorn app.main:app --reload --port 8000
```

Run tests:
```bash
pytest -q                                    # all tests
pytest tests/test_orchestrator.py -q         # one file
pytest tests/test_orchestrator.py::test_create_job_and_process_successfully -q  # one test
```

`pytest.ini` sets `pythonpath = .` so tests import `app.*` directly from the repo root — run pytest from the repo root.

## Architecture

This is the HermBuild Module 1 (Orchestrator) MVP — an async, job-based control plane for remote builds. The flow is:

1. `POST /build` creates a `BuildJob` (status `queued`), stores it, and enqueues its `job_id`.
2. A background `Scheduler` task (started in the FastAPI `lifespan`) pulls job IDs off the queue and drives each through `preparing → running → success|failed`.
3. For each job the scheduler calls `Module2Client.prepare_inputs` (stubbed: produces deterministic `source_hash`/`dependency_hash` and bundle paths), then `WorkerClient.run` which executes `app.worker_runner` as a subprocess simulating a TEE build worker. The worker returns an `artifact_hash` computed deterministically from inputs + fixed env metadata (`TZ=UTC`, `LANG/LC_ALL=C.UTF-8`, `HERMBUILD_BUILD_TIMESTAMP=1700000000`).
4. On exception the scheduler increments `retry_count` and re-enqueues the job until `retry_count > max_retries` (default 2, so up to 3 total attempts), then marks `failed`.

### Wiring

Everything is constructed once in `app/main.py`'s module-level `AppContainer`, which owns `JobStore`, `JobQueue`, `Module2Client`, `WorkerClient`, and `Scheduler`. The API router in `app/api.py` is built by `build_router(container)` and closes over that container — API handlers mutate the store and enqueue via the container's components. Tests import `app.main.container` directly to inspect/manipulate store and scheduler state.

### Trust model (reflected in code, don't regress)

- `BuildJob.apply_immutable_input_metadata` raises if `source_hash` or `dependency_hash` is already set. Input hashes are immutable once assigned by Module 2.
- The worker's `artifact_hash` must stay deterministic: it derives only from job_id, bundle paths, input hashes, build config, and a fixed timestamp env var. Do not introduce nondeterministic inputs (wallclock time, random, network state, etc.) into `app/worker_runner.py`.
- `JobStore` is thread-safe via `RLock` and returns `deepcopy` snapshots, so callers cannot mutate stored jobs by reference. Preserve this when adding methods.

### Testing notes

- Tests use `httpx.ASGITransport` against the FastAPI app in-process; they do not rely on the `lifespan` scheduler — instead they call `container.scheduler.process_once(job_id)` manually via the `_wait_for_terminal` helper. This avoids races with the background task.
- `HERMBUILD_FORCE_WORKER_FAIL=1` makes `worker_runner` exit non-zero; used to exercise the retry-then-fail path.
- Tests call `container.store.clear()` at the start because the container is module-level singleton state that persists across tests.

### Directory layout

- `app/` — orchestrator package (FastAPI app + components described above).
- `tests/` — pytest suite.
- `input/` — standalone demo of the Module 2 input-preparation contract (`input_prep_demo.py`); unrelated to the running orchestrator, documents the Input-Prep ↔ TEE-Worker handoff.

## Session state (resume here)

Work in progress: building the real **Input Preparation module** (HermBuild Module 2). Orchestrator Module 1 is done; `app/module2_client.py` is currently a stub that returns fake `source_hash`/`dependency_hash`. `input/input_prep_demo.py` is a flow-only prototype — it fakes git checkout and fakes dep vendoring.

Goal of the new module: real git checkout at exact commit (strip `.git`), real Node.js dependency vendoring from `package-lock.json`, deterministic tarballs, hashes. Output must be compatible with the prototype's `manifest.json` schema so the TEE side does not have to change.

**Tentative plan (awaiting explicit user confirmation before coding):**

1. **Language: Python** — keep the stack consistent with the orchestrator.
2. **npm V1 strategy: option (B), npm cache snapshot.** Run `npm ci` with an isolated `NPM_CONFIG_CACHE`, tar the cache, ship it. TEE runs `npm ci --offline --cache=<deps>`. Rationale: matches the `install_command: "npm ci --offline"` already baked into `input_prep_demo.py`'s default build_config, cache is naturally keyed by integrity hashes so determinism is free, and it generalizes to a local registry later. Rejected alternative (A): tar `node_modules/` directly — simpler but couples the bundle to npm's internal layout.
3. **Layout: new top-level `input_prep/` package.** Modules: `git_fetch.py`, `npm_vendor.py`, `bundler.py` (reuse deterministic-tar logic from the prototype), `manifest.py`, `pipeline.py`, `cli.py`. Tests in `tests/test_input_prep.py`. Leave `input/input_prep_demo.py` in place as reference. Eventually `app/module2_client.py` calls into this package instead of stubbing.

**Where we paused:** user asked for a mental model of `npm ci` / npm build before committing to the plan. That explanation was delivered in the previous turn (registry → cache → `node_modules`, `package.json` vs `package-lock.json`, why `--offline` needs a pre-populated cache, why dep-install and `npm run build` are separate steps). User has not yet said "go" on the plan.

**Next action on resume:** re-confirm the plan above (especially option B vs A), then start implementing. Do NOT start writing code without that confirmation.

**User context:** learning npm internals as we go — was unfamiliar with the registry/cache/`node_modules` split before the last turn. Keep future explanations grounded with concrete examples rather than assuming npm fluency.


`Resume this session with:
claude --resume 6eec6ac7-e532-4ec3-ad35-857a4238d079`

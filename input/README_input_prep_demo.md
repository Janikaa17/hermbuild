# Simple HermBuild Input Preparation Demo

This demo is only for understanding the flow.
It does **not** perform real secure dependency vendoring yet.

## Expected input directory

```text
input/
  source/                # your source tree
  deps/                  # optional offline dependency files or cache
  build_config.json      # optional
  env_config.json        # optional
  commit.txt             # optional
  repo_url.txt           # optional
```

## Run

```bash
python3 input_prep_demo.py --input input --output output
```

## What it does

1. Creates deterministic `source.tar.gz` from `input/source`
2. Creates deterministic `deps.tar.gz` from `input/deps`
3. Computes hashes for both bundles
4. Writes `manifest.json`
5. Simulates a TEE worker verifying both hashes
6. Simulates build output with `artifact.txt`
7. Writes `attestation.json`

## Important simplifications

- No real git clone or checkout yet
- No real npm dependency resolution yet
- No real enclave or vsock yet
- No real build execution yet
- No real attestation hardware claims yet

The point is just to make the contract between Input Preparation and TEE Build Worker clear.

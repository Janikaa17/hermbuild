#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import tarfile
from pathlib import Path
from typing import Iterable

DEFAULT_EXCLUDES = {
    '.git',
    'node_modules',
    'dist',
    'build',
    '__pycache__',
    '.DS_Store',
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def normalize_tarinfo(ti: tarfile.TarInfo) -> tarfile.TarInfo:
    ti.uid = 0
    ti.gid = 0
    ti.uname = 'root'
    ti.gname = 'root'
    ti.mtime = 0
    return ti


def iter_files(root: Path, excludes: set[str]) -> Iterable[Path]:
    for path in sorted(root.rglob('*')):
        rel_parts = path.relative_to(root).parts
        if any(part in excludes for part in rel_parts):
            continue
        if path.is_file() or path.is_symlink():
            yield path


def make_deterministic_tar(source_dir: Path, tar_path: Path, excludes: set[str]) -> None:
    tar_path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tar_path, 'w:gz') as tar:
        for path in iter_files(source_dir, excludes):
            arcname = path.relative_to(source_dir).as_posix()
            tar.add(path, arcname=arcname, recursive=False, filter=normalize_tarinfo)


def load_json_if_exists(path: Path, default: dict) -> dict:
    if path.exists():
        with path.open('r', encoding='utf-8') as f:
            return json.load(f)
    return default


def read_text_if_exists(path: Path, default: str) -> str:
    if path.exists():
        return path.read_text(encoding='utf-8').strip()
    return default


def prepare_inputs(input_dir: Path, output_dir: Path) -> dict:
    source_dir = input_dir / 'source'
    deps_dir = input_dir / 'deps'
    build_config_path = input_dir / 'build_config.json'
    env_config_path = input_dir / 'env_config.json'
    commit_path = input_dir / 'commit.txt'
    repo_path = input_dir / 'repo_url.txt'

    if not source_dir.exists():
        raise FileNotFoundError(f'Missing source directory: {source_dir}')

    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    source_bundle = output_dir / 'source.tar.gz'
    deps_bundle = output_dir / 'deps.tar.gz'

    make_deterministic_tar(source_dir, source_bundle, DEFAULT_EXCLUDES)

    if deps_dir.exists():
        make_deterministic_tar(deps_dir, deps_bundle, set())
    else:
        empty_dir = output_dir / '_empty_deps'
        empty_dir.mkdir(exist_ok=True)
        make_deterministic_tar(empty_dir, deps_bundle, set())
        shutil.rmtree(empty_dir)

    build_config = load_json_if_exists(
        build_config_path,
        {
            'language': 'nodejs',
            'package_manager': 'npm',
            'node_version': '20.x',
            'install_command': 'npm ci --offline',
            'build_command': 'npm run build',
        },
    )
    env_config = load_json_if_exists(
        env_config_path,
        {
            'network': 'disabled',
            'timezone': 'UTC',
            'locale': 'C',
        },
    )

    manifest = {
        'schema_version': '1',
        'repo_url': read_text_if_exists(repo_path, 'local-demo-repo'),
        'commit_sha': read_text_if_exists(commit_path, 'demo-commit'),
        'source_bundle': {
            'file': source_bundle.name,
            'sha256': sha256_file(source_bundle),
        },
        'dependency_bundle': {
            'file': deps_bundle.name,
            'sha256': sha256_file(deps_bundle),
        },
        'build_config': build_config,
        'env_config': env_config,
    }

    manifest_path = output_dir / 'manifest.json'
    with manifest_path.open('w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2)

    print('[1] Input preparation complete')
    print(f'    source bundle: {source_bundle}')
    print(f'    deps bundle:   {deps_bundle}')
    print(f'    manifest:      {manifest_path}')

    return manifest


def tee_verify_and_build(output_dir: Path) -> dict:
    manifest_path = output_dir / 'manifest.json'
    with manifest_path.open('r', encoding='utf-8') as f:
        manifest = json.load(f)

    source_bundle = output_dir / manifest['source_bundle']['file']
    deps_bundle = output_dir / manifest['dependency_bundle']['file']

    actual_source_hash = sha256_file(source_bundle)
    actual_deps_hash = sha256_file(deps_bundle)

    if actual_source_hash != manifest['source_bundle']['sha256']:
        raise RuntimeError('TEE verification failed: source bundle hash mismatch')
    if actual_deps_hash != manifest['dependency_bundle']['sha256']:
        raise RuntimeError('TEE verification failed: dependency bundle hash mismatch')

    artifact_path = output_dir / 'artifact.txt'
    artifact_contents = {
        'status': 'build-simulated',
        'repo_url': manifest['repo_url'],
        'commit_sha': manifest['commit_sha'],
        'source_hash': actual_source_hash,
        'deps_hash': actual_deps_hash,
        'build_command': manifest['build_config']['build_command'],
        'env': manifest['env_config'],
    }
    artifact_path.write_text(json.dumps(artifact_contents, indent=2), encoding='utf-8')
    artifact_hash = sha256_file(artifact_path)

    attestation = {
        'verified': True,
        'source_hash': actual_source_hash,
        'deps_hash': actual_deps_hash,
        'artifact_file': artifact_path.name,
        'artifact_sha256': artifact_hash,
        'note': 'This is a demo attestation. Real TEE attestation would include PCR/measurement data.',
    }
    attestation_path = output_dir / 'attestation.json'
    attestation_path.write_text(json.dumps(attestation, indent=2), encoding='utf-8')

    print('[2] TEE verification passed')
    print(f'    artifact:    {artifact_path}')
    print(f'    attestation: {attestation_path}')

    return attestation


def main() -> None:
    parser = argparse.ArgumentParser(description='Simple HermBuild input-preparation flow demo')
    parser.add_argument('--input', default='input', help='Input directory. Default: ./input')
    parser.add_argument('--output', default='output', help='Output directory. Default: ./output')
    args = parser.parse_args()

    input_dir = Path(args.input).resolve()
    output_dir = Path(args.output).resolve()

    manifest = prepare_inputs(input_dir, output_dir)
    attestation = tee_verify_and_build(output_dir)

    print('[3] Summary')
    print(f"    commit:       {manifest['commit_sha']}")
    print(f"    source_hash:  {manifest['source_bundle']['sha256']}")
    print(f"    deps_hash:    {manifest['dependency_bundle']['sha256']}")
    print(f"    artifact_hash:{attestation['artifact_sha256']}")


if __name__ == '__main__':
    main()

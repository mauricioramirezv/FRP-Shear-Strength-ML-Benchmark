#!/usr/bin/env python3
"""Verify this delivery and its archived scientific evidence without refitting."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def checked_path(root: Path, value: str) -> Path:
    rel = PurePosixPath(value)
    if (not value or rel.is_absolute() or rel.as_posix() != value
            or any(p in {'.', '..', '.git'} for p in rel.parts)
            or '\\' in value or ':' in value):
        raise ValueError(f'Unsafe manifest path: {value!r}')
    candidate = root.joinpath(*rel.parts)
    for component in [candidate, *candidate.parents]:
        if component == root:
            break
        if component.is_symlink():
            raise ValueError(f'Symlink in manifest path: {value}')
    if not candidate.is_file():
        raise ValueError(f'Missing regular file: {value}')
    if not candidate.resolve().is_relative_to(root.resolve()):
        raise ValueError(f'Path escapes project: {value}')
    return candidate


def verify(root: Path = ROOT) -> dict:
    root = root.resolve()
    manifest = json.loads((root / 'package_manifest.json').read_text(encoding='utf-8'))
    if manifest.get('schema_version') != 1:
        raise ValueError('Unsupported delivery-manifest schema.')
    if (root / 'VERSION').read_text(encoding='utf-8').strip() != manifest['version']:
        raise ValueError('VERSION and package_manifest.json disagree.')
    names = set()
    parsed_python = parsed_json = 0
    for row in manifest['files']:
        name = row['path']
        if name.casefold() in names or name == 'package_manifest.json':
            raise ValueError(f'Duplicate/self-referential manifest path: {name}')
        names.add(name.casefold())
        path = checked_path(root, name)
        raw = path.read_bytes()
        if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
            raise ValueError(f'Delivery checksum/size mismatch: {name}')
        if path.suffix == '.py':
            ast.parse(raw.decode('utf-8'), filename=name)
            parsed_python += 1
        if path.suffix in {'.json', '.ipynb', '.code-workspace'}:
            json.loads(raw.decode('utf-8'))
            parsed_json += 1
    if not names:
        raise ValueError('Empty delivery manifest.')
    upstream = json.loads((root / 'provenance/UPSTREAM_SNAPSHOT.json').read_text(encoding='utf-8'))
    for row in upstream['files']:
        raw = checked_path(root, row['path']).read_bytes()
        git_hash = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        if (len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']
                or git_hash != row['git_blob_sha1']):
            raise ValueError(f'Historical snapshot changed: {row["repository_path"]}')
    env = os.environ.copy()
    env['PYTHONUTF8'] = '1'
    with tempfile.TemporaryDirectory(prefix='frp_integrity_') as tmp:
        destination = Path(tmp) / 'unwritten_destination'
        result = subprocess.run(
            [sys.executable, str(root / 'scientific_revision/restore_results.py'),
             '--destination', str(destination), '--check-only'],
            cwd=root, env=env, text=True, encoding='utf-8', capture_output=True)
        if result.returncode:
            raise ValueError('Scientific archive verification failed:\n' + result.stderr + result.stdout)
        science = json.loads(result.stdout)
        if destination.exists():
            raise ValueError('Unexpected write during check-only archive verification.')
    version = manifest['version']
    if not re.fullmatch(r'(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?', version):
        raise ValueError(f'Unexpected package version: {version}')
    return {
        'status': 'passed', 'package_version': version,
        'delivery_files_checked': len(names), 'historical_files_checked': len(upstream['files']),
        'python_sources_parsed': parsed_python, 'json_notebooks_parsed': parsed_json,
        'scientific_inventory': science, 'models_refitted': False,
        'scope': 'Manifested files only; unlisted local files are neither certified nor staged.'}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, help='Optional new report path outside the versioned payload.')
    args = parser.parse_args()
    try:
        report = verify()
        output = json.dumps(report, indent=2) + '\n'
        if args.report:
            if args.report.exists():
                raise ValueError(f'Report already exists: {args.report}')
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(output, encoding='utf-8')
        print(output, end='')
        return 0
    except (ValueError, OSError, KeyError, SyntaxError) as exc:
        print(f'Verification failed: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())

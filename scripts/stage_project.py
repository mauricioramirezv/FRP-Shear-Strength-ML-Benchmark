#!/usr/bin/env python3
"""Stage only verified delivery files on the intended branch; never commit or push."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

from verify_project import ROOT, verify


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(['git', '-C', str(ROOT), *args], capture_output=True,
                          text=True, encoding='utf-8', check=check)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', action='store_true', help='Actually stage the manifest paths; default prints a plan.')
    args = parser.parse_args()
    try:
        result = verify()
        manifest = json.loads((ROOT / 'package_manifest.json').read_text(encoding='utf-8'))
        if Path(git('rev-parse', '--show-toplevel').stdout.strip()).resolve() != ROOT:
            raise ValueError('Run from the prepared repository, not a nested non-repository package.')
        branch = git('branch', '--show-current').stdout.strip()
        if branch != manifest['branch']:
            raise ValueError(f'Expected branch {manifest["branch"]!r}; observed {branch!r}.')
        git('merge-base', '--is-ancestor', manifest['base_commit'], 'HEAD')
        allowed = {
            'https://github.com/mauricioramirezv/frp-shear-strength-ml-benchmark',
            'git@github.com:mauricioramirezv/frp-shear-strength-ml-benchmark',
            'ssh://git@github.com/mauricioramirezv/frp-shear-strength-ml-benchmark'}
        for options in [('remote', 'get-url', '--all', 'origin'),
                        ('remote', 'get-url', '--push', '--all', 'origin')]:
            origins = git(*options).stdout.splitlines()
            if len(origins) != 1 or origins[0].strip().rstrip('/').removesuffix('.git').casefold() not in allowed:
                raise ValueError('The origin fetch/push destination is not the intended repository.')
        if git('diff', '--cached', '--name-only').stdout.strip():
            raise ValueError('The index already has staged work; review it before running this helper.')
        paths = [row['path'] for row in manifest['files']] + ['package_manifest.json']
        if args.stage:
            for start in range(0, len(paths), 50):
                git('add', '--', *paths[start:start + 50])
        print(json.dumps({'action': 'staged' if args.stage else 'plan', 'branch': branch,
                          'manifest_paths': len(paths), 'verification': result['status'],
                          'remote_write': False, 'commit_created': False}, indent=2))
        return 0
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        detail = exc.stderr.strip() if isinstance(exc, subprocess.CalledProcessError) and exc.stderr else str(exc)
        print(f'Staging stopped: {detail}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())

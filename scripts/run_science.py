#!/usr/bin/env python3
"""Run the unchanged scientific tools with UTF-8 inherited by every child."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['restore', 'plan', 'prepare', 'smoke', 'reproduce'])
    parser.add_argument('--destination', required=True, type=Path, help='New output directory.')
    parser.add_argument('--jobs', type=int, default=4)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('--jobs must be positive.')
    dest = args.destination.expanduser().resolve()
    if args.action == 'restore':
        command = [sys.executable, str(ROOT / 'scientific_revision/restore_results.py'),
                   '--destination', str(dest)]
    else:
        command = [sys.executable, str(ROOT / 'scientific_revision/reproduce_all.py'),
                   '--destination', str(dest), '--jobs', str(args.jobs)]
        flags = {'plan': '--dry-run', 'prepare': '--prepare-only', 'smoke': '--smoke-test'}
        if args.action in flags:
            command.append(flags[args.action])
    env = os.environ.copy()
    env['PYTHONUTF8'] = '1'
    return subprocess.run(command, cwd=ROOT, env=env, check=False).returncode


if __name__ == '__main__':
    raise SystemExit(main())

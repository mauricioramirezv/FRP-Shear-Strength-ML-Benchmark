#!/usr/bin/env python3
"""Report the R1 scientific environment; install or modify nothing."""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--strict', action='store_true', help='Return exit code 1 on any pinned-version mismatch.')
    args = parser.parse_args()
    path = ROOT / 'scientific_revision/reproduce_all.py'
    spec = importlib.util.spec_from_file_location('frp_reproduction_driver', path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'Cannot load {path}')
    driver = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = driver
    sys.dont_write_bytecode = True
    spec.loader.exec_module(driver)
    result = driver.check_environment(False)
    result['dependencies_installed_by_this_command'] = False
    result['note'] = 'Opening, integrity verification and archive restoration need no scientific dependencies.'
    print(json.dumps(result, indent=2))
    return 1 if args.strict and result['mismatches'] else 0


if __name__ == '__main__':
    raise SystemExit(main())

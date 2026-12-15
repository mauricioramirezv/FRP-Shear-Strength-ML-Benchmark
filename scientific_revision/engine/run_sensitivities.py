"""Prespecified source-definition sensitivities; no base data are mutated.

Importing this helper or requesting --help does not start a training run. The
inventory is read from the declared protocol, not rewritten by the wrapper.
"""
from pathlib import Path
import argparse
import subprocess
import sys
import json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', type=int, default=4)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('--jobs must be positive')
    root = Path(__file__).resolve().parents[1]
    scenarios = json.loads((root/'protocol/sensitivity_inventory.json').read_text())
    (root/'outputs').mkdir(exist_ok=True)
    for scenario, file, tasks, targets in scenarios:
        log = root/'outputs'/(scenario+'.log')
        print('START', scenario, flush=True)
        with log.open('w') as stream:
            subprocess.run([sys.executable, '-u', str(root/'engine/run_models.py'),
                '--data', str(root/file), '--scenario', scenario, '--tasks', tasks,
                '--targets', targets, '--protocols', 'LOSO', '--jobs', str(args.jobs)],
                stdout=stream, stderr=subprocess.STDOUT, check=True)
        print('COMPLETE', scenario, flush=True)


if __name__ == '__main__':
    main()

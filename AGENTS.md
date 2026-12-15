# Paper Structures — project guidance

## Scope

This project supports FRP shear-strength research, SCI-26-3516.R1. Read `README.md`, `INICIO_CODEX.md`, `docs/KNOWN_LIMITATIONS.md` and the relevant scientific documentation. The user's current instruction defines authorized actions.

The delivery folder may have no `.git`. Use `scripts/prepare_git.py` to import it into a clone of the existing repository, preserving actual history. Continue work in the resulting clone. The proposed branch is recorded in `package_manifest.json`.

## Scientific invariants

- Preserve the frozen v1 workbook and historical notebooks/results. Workbook SHA-256: `6ecb4c23c3a989baf96afb0d6fa918860ad4685b6faa7e12e1b2b600d4d47e3a`.
- Preserve the archived R1 payload and its manifest. New experiments use new directories with their own inputs, protocol, environment, seeds and output hashes.
- Distinguish historical XGBoost v4, R1, the 331-row sensitivity compilation and later runs. Do not combine their scores or label sensitivity data as independently verified.
- Fit preprocessing/feature selection inside training folds and retain campaign grouping. Report unfavorable results and unresolved checks.
- Never invent results, primary-source checks, human review, remote publication, a DOI or editorial closure.
- Keep private editorial correspondence and third-party PDFs outside this scientific repository. The handoff grants no additional license.

## Commands

Run from the root:

```text
python scripts/verify_project.py
python scripts/check_environment.py
python -m unittest discover -s tests -v
python scripts/run_science.py plan --destination ../FRP_R1_plan
python scripts/run_science.py smoke --destination ../FRP_R1_smoke
```

Helpers use standard-library Python; Git tests also require Git. Scientific execution requires Python 3.12.16 and the exact R1 lock. The wrapper propagates UTF-8 to all child processes. Use the actual environment executable and do not silently loosen dependency versions.

Full reproduction: `python scripts/run_science.py reproduce --destination ../FRP_R1_new_run --jobs 4`. It refits models; the seven-stage smoke check does not. Output destinations must be fresh and separate from the scientific source.

## Changes and completion

Keep changes focused and reviewable. Preserve byte-sensitive evidence; `.gitattributes` disables newline conversion. A new package version updates `VERSION`, `CHANGELOG.md` and the delivery manifest deliberately. Do not rehash changed scientific evidence simply to hide a failed check.

Use the author's real configured Git identity and the task branch. Avoid history rewriting, force-push or overwriting existing work. Preparation scripts do not publish. When publication is requested, follow the specific repository, branch and scope in that request and `docs/GITHUB_WORKFLOW.md`.

Report changes, checks actually run, environment match, whether models were refitted and remote actions actually completed. Explain observed access/approval failures and do not route around them.

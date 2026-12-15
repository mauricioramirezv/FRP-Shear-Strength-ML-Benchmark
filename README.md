# FRP Shear Strength: Cross-Study Machine Learning Benchmark

Research code, data provenance and archived results for **Paper Structures / SCI-26-3516.R1**.

**Package:** `1.0.0-rc.1` · **Prepared:** 2026-12-14 · **Status:** local release candidate, with scientific limitations retained.

**Para empezar en español:** [INICIO_CODEX.md](INICIO_CODEX.md). Open this folder in VS Code with Codex, or open [FRP_Structures.code-workspace](FRP_Structures.code-workspace).

## Scientific scope

This project studies the FRP contribution to the shear resistance of reinforced-concrete beams using a frozen dataset of **53 specimens from eight experimental campaigns**. It compares study-aware and random validation, regression, failure-mode classification, clustering and mechanical reference models. The current R1 analysis is in `scientific_revision/`; the original notebooks and supplementary XGBoost v4 outputs remain historical evidence.

R1 contains 12 direct-model scenarios, 14 hybrid configurations plus nested selection, a 331-record sensitivity compilation, 1,999 restricted label permutations, campaign bootstrap inference, 108 clustering configurations, mixed-effects analyses and source-definition sensitivities. The 331-record compilation is not a newly verified experimental dataset. See the [scientific README](scientific_revision/README.md) and [reproduction guide](scientific_revision/REPRODUCTION.md).

This version does not certify that the manuscript is ready for submission. Unresolved S3/S5 source questions, Alzate/ACI example discrepancies and material-harmonization assumptions remain explicit in [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

## Start with verification

Python 3.10 or newer is sufficient for the project helpers and archive verification. They use only the standard library; Git is additionally needed for repository preparation and integration tests.

```bash
python scripts/verify_project.py
python scripts/check_environment.py
```

The first command checks the delivery manifest, historical file mappings, Python/JSON syntax and all 3,096 scientific inventory entries. The second reports whether the installed environment matches the scientific lock. An environment mismatch does not prevent opening the project or verifying/restoring archived results.

## Continue the existing Git history

Repository: [mauricioramirezv/FRP-Shear-Strength-ML-Benchmark](https://github.com/mauricioramirezv/FRP-Shear-Strength-ML-Benchmark).

Base: [`116a20521db577fdc87d6ed878247e02be8b9842`](https://github.com/mauricioramirezv/FRP-Shear-Strength-ML-Benchmark/commit/116a20521db577fdc87d6ed878247e02be8b9842).

The downloadable folder contains source files and an integrity manifest, without `.git`. The helper creates a normal clone and imports this payload:

```bash
python scripts/prepare_git.py --destination ../FRP-Shear-Strength-ML-Benchmark-git --plan
python scripts/prepare_git.py --destination ../FRP-Shear-Strength-ML-Benchmark-git
```

It checks the upstream base, creates `sci-r1-scientific-revision-2026-12-14` and leaves imported changes uncommitted. Open the resulting folder to continue work. For an existing clean clone, use `--existing PATH`. If upstream `main` has advanced, it stops before copying so the differences can be reviewed. See [GITHUB_WORKFLOW.md](docs/GITHUB_WORKFLOW.md). Preparation performs no push, commit, tag or release.

## Restore archived results

Summary CSVs are directly readable. Detailed results occupy 20 ZIP groups split into 28 chunks. The restorer checks and rejoins them in a new destination:

```bash
python scripts/run_science.py restore --destination ../FRP_R1_restored
```

Only the data-file locations in 12 restored run manifests are rebased, with an audit trail in `RESTORE_AUDIT.json`. Original archives and numerical values remain unchanged. Restoration does not refit models.

## Scientific environment

The reference execution used **Python 3.12.16** and the 19 exact versions in [requirements.lock.txt](scientific_revision/protocol/requirements.lock.txt). The recorded environment is [environment.json](scientific_revision/protocol/environment.json). The driver also checks the exact Python patch version.

Windows PowerShell, with the matching interpreter installed:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip install -r scientific_revision/protocol/requirements.lock.txt
.\.venv\Scripts\python.exe scripts/check_environment.py --strict
```

`py -3.12` selects an installed 3.12 interpreter; confirm that its patch version is **3.12.16**. On Linux/macOS, use the matching `python3.12` and `.venv/bin/python`. If an exact version is unavailable, record and resolve the discrepancy instead of silently relaxing the lock.

The root `requirements.txt` belongs to the historical notebooks and is preserved verbatim. Use the R1 lock for the current analysis. This delivery did not test a new installation from PyPI or native Windows execution.

## Run the current analysis

Use the Python executable from the matching environment:

```bash
python scripts/run_science.py plan --destination ../FRP_R1_new_run
python scripts/run_science.py smoke --destination ../FRP_R1_smoke
python scripts/run_science.py reproduce --destination ../FRP_R1_new_run --jobs 4
```

`plan` validates the environment and prints 31 stages. `smoke` executes seven data/mechanics checks. `reproduce` executes all scientific stages, including fitting and inference, and can take substantially longer. Each output destination must be new. The wrapper sets `PYTHONUTF8=1` for the driver and all child processes so that the original scientific code also handles UTF-8 on Windows.

Use `prepare` to copy source inputs and write the plan without running analyses. Private manuscript and reviewer-response generation is outside this public scientific package.

## Project map

| Path | Purpose |
| --- | --- |
| `INICIO_CODEX.md`, `PROMPT_CODEX.md` | Spanish setup and a task to paste into Codex. |
| `AGENTS.md` | Project guidance for coding agents. |
| `VERSION`, `CHANGELOG.md` | Package version and actual changes. |
| `docs/` | Version policy, GitHub workflow, scientific limits and original documentation copies. |
| `data/`, `notebooks/`, `results/`, `requirements.txt` | Historical research files, preserved byte for byte. |
| `scientific_revision/` | Current R1 source, audit, protocol, summary tables and full archived results. |
| `scripts/` | Git preparation, verification, environment report, execution wrapper and staging. |
| `tests/` | Focused tests for Git preparation and refusal to overwrite work. |
| `provenance/UPSTREAM_SNAPSHOT.json` | Mapping and hashes for the 13 original repository files. |
| `provenance/HANDOFF_VALIDATION.json` | Checks actually performed for this delivery. |
| `package_manifest.json` | SHA-256 and size of each delivery file except itself. |

## Version and verification status

Dataset **v1**, editorial **R1** and package **1.0.0-rc.1** are separate identifiers. The proposed tag is `v1.0.0-rc.1`; this delivery claims no new remote branch, tag, release or DOI. See [VERSIONING.md](docs/VERSIONING.md).

The handoff restored all scientific files, validated the 31-stage plan and ran seven inexpensive data/mechanics stages in the matching local environment. A fresh full ML refit, native Windows execution and a new dependency installation were not performed. The exact scope is recorded in [HANDOFF_VALIDATION.json](provenance/HANDOFF_VALIDATION.json).

`provenance/SHA256SUMS.txt` and `provenance/PUBLICATION_CHECKLIST.md` are unchanged historical records. Original README/ignore files are preserved under `docs/history/`. Use `verify_project.py` for this delivery; the historical checksum list refers to the previous README.

## Citation and reuse

Cite the accompanying manuscript, original experimental publications and exact commit/version used. The recovered repository has no license file; this package introduces no new reuse license. A pre-existing dataset DOI does not identify these new results. Record a new release DOI only after that exact version has been archived.

Private editorial correspondence, response letters and third-party PDFs are outside this package. Generated scientific figure PDFs remain in the scientific archive.

## Official references

- [Codex in an IDE](https://learn.chatgpt.com/docs/codex/ide)
- [Project instructions with AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
- [Git clone](https://git-scm.com/docs/git-clone)
- [Semantic Versioning](https://semver.org/spec/v2.0.0.html)

References checked on 2026-12-14.

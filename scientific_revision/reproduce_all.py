#!/usr/bin/env python3
"""Reproduce the reviewer-requested reanalysis in a new isolated directory.

Only source code, source data, fixed protocols, historical comparison inputs and
document source text are copied. Existing fitted models, predictions, metrics,
figures, caches, rendered documents and copyrighted article PDFs are excluded.

The default executes the complete scientific workflow. --documents additionally
builds the manuscript, supplement, marked Word file and paginated response.
--dry-run makes no files; --prepare-only only copies inputs; --smoke-test runs
data preparation and mechanics checks, without fitting ML or resampling.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import time


SOURCE = Path(__file__).resolve().parent
CODE_DIRECTORIES = ("data", "engine", "mechanics", "inference", "permutation")
INPUT_FILES = (
    "data/source/FRP_Dataset_v1_FINAL_VALIDATED_LOCKED.xlsx",
    "data/source/VIF_S5_historical.csv",
    "data/source/source_manifest.json",
    "data/source/README.md",
    "protocol/analysis_protocol.json",
    "protocol/sensitivity_inventory.json",
    "protocol/requirements.lock.txt",
    "protocol/environment.json",
    "inference/PROTOCOL_BEFORE_EXECUTION.md",
    "mechanics/historical_regression_metrics_reference.csv",
    "mechanics/historical_regression_metrics_reference.provenance.json",
    "mechanics/supplement_mechanics_equations.tex",
    "mechanics/ACI_historical_status.tex",
    "mechanics/S7_bibliography_correction.tex",
    "REPRODUCTION.md",
)
DOCUMENT_INPUT_FILES = (
    "protocol/documents.requirements.lock.txt",
    "data/source/reviewer_comments_original.csv",
    "data/source/CONTROL_ETAPA_3_original.md",
    "documents/source/manuscript.tex",
    "documents/source/references_shared.tex",
    "reviewer_response_draft.md",
)
DOCUMENT_SCRIPTS = {
    Path("data/build_reviewer_closure_matrix.py"),
    Path("inference/audit_document_inference.py"),
}
WORKBOOK_SHA256 = "6ecb4c23c3a989baf96afb0d6fa918860ad4685b6faa7e12e1b2b600d4d47e3a"


@dataclass(frozen=True)
class Step:
    name: str
    phase: str
    arguments: list[str]
    cheap_check: bool = False

    def argv(self, python: str, destination: Path) -> list[str]:
        # The first argument is always a bundled script. Data arguments are
        # relative to the isolated destination, which is also the subprocess cwd.
        return [python, "-u", str(destination / self.arguments[0]), *self.arguments[1:]]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def source_files(documents: bool = False) -> list[Path]:
    files = {Path("reproduce_all.py"), *(Path(p) for p in INPUT_FILES)}
    for directory in CODE_DIRECTORIES:
        files.update(p.relative_to(SOURCE) for p in (SOURCE / directory).glob("*.py"))
    files.difference_update(DOCUMENT_SCRIPTS)
    if documents:
        files.update(Path(p) for p in DOCUMENT_INPUT_FILES)
        files.update(DOCUMENT_SCRIPTS)
        files.update(p.relative_to(SOURCE) for p in (SOURCE / "documents").glob("*.py"))
    for relative in files:
        path = SOURCE / relative
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Required regular source file missing: {relative}")
        # This is an input whitelist, not a recursive copy of the working tree.
        if path.suffix.lower() == ".pdf" or any(x in relative.parts for x in ("outputs", "folds", "__pycache__")):
            raise ValueError(f"Output/protected source unexpectedly included: {relative}")
    workbook = SOURCE / "data/source/FRP_Dataset_v1_FINAL_VALIDATED_LOCKED.xlsx"
    if sha256(workbook) != WORKBOOK_SHA256:
        raise ValueError("The frozen input workbook does not match the audited SHA256.")
    return sorted(files)


def build_plan(jobs: int, documents: bool) -> list[Step]:
    steps = [
        Step("prepare_data", "data", ["data/prepare_revision_data.py", "--workbook",
             "data/source/FRP_Dataset_v1_FINAL_VALIDATED_LOCKED.xlsx", "--out", "data"], True),
        Step("exclusion_cohorts", "data", ["data/prepare_sensitivity_cohorts.py"], True),
        Step("mechanics", "mechanics", ["mechanics/mechanics_models.py"], True),
        Step("mechanics_raw_corrected", "mechanics", ["mechanics/raw_vs_verified_mechanics.py"], True),
        Step("source_definition_sensitivities", "mechanics", ["mechanics/harmonization_sensitivity.py"], True),
        Step("published_examples_source_checks", "mechanics", ["mechanics/primary_source_checks.py"], True),
        Step("independent_mechanics_check", "audit", ["data/independent_mechanics_check.py"], True),
    ]

    def model_step(name, data, tasks, targets, protocols):
        return Step(name, "models", ["engine/run_models.py", "--data", data, "--scenario", name,
            "--tasks", tasks, "--targets", targets, "--protocols", protocols, "--jobs", str(jobs)])

    steps.extend([
        model_step("verified53", "data/verified_53.csv", "regression,classification", "kN,dimensionless", "LOSO,random"),
        model_step("raw53", "data/raw_matched_53.csv", "regression,classification", "kN,dimensionless", "LOSO,random"),
        model_step("broad331", "data/broad_compilation_331.csv", "regression,classification", "kN", "LOSO,random"),
        model_step("verified_without_S8", "data/verified_without_S8.csv", "classification", "kN", "LOSO"),
        Step("hybrids_verified53", "hybrids", ["engine/run_hybrids.py", "--data", "data/verified_53.csv",
            "--scenario", "hybrids_verified53", "--jobs", str(jobs)]),
    ])
    inventory = json.loads((SOURCE / "protocol/sensitivity_inventory.json").read_text())
    if len(inventory) != 8 or len({row[0] for row in inventory}) != 8:
        raise ValueError("Expected exactly the eight declared sensitivity scenarios.")
    for name, data, tasks, targets in inventory:
        if Path(data).is_absolute() or ".." in Path(data).parts:
            raise ValueError(f"Sensitivity input must stay inside the isolated directory: {data}")
        steps.append(model_step(name, data, tasks, targets, "LOSO"))
    steps.extend([
        Step("restricted_permutation_1999", "permutation", ["permutation/restricted_logistic_permutation.py",
            "--data", "data/verified_53.csv", "--out", "permutation/final1999",
            "--permutations", "1999", "--jobs", str(jobs)]),
        Step("independent_direct_output_audit", "audit", ["data/audit_revision_outputs.py"]),
        Step("independent_hybrid_output_audit", "audit", ["data/audit_hybrid_outputs.py"]),
        Step("training_fold_vif", "audit", ["data/make_fold_vif.py"]),
        Step("clustering_108_configurations", "inference", ["inference/run_clustering.py", "--jobs", str(jobs)]),
        Step("mixed_effects", "inference", ["inference/run_mixed_effects.py"]),
        Step("campaign_bootstrap_and_model_comparisons", "inference", ["inference/summarize_revision.py",
            "--scenarios", "verified53", "raw53", "verified_without_S8", "broad331", "hybrids_verified53"]),
        Step("harmonization_inference", "inference", ["inference/harmonization_inference.py"]),
        Step("mechanics_provenance_inference", "inference", ["inference/mechanics_provenance_inference.py"]),
        Step("inference_figures", "figures", ["inference/make_inference_figures.py"]),
        Step("inference_report", "report", ["inference/build_inference_report.py"]),
    ])
    if documents:
        steps.extend([
            Step("manuscript_figures", "documents", ["documents/build_figures.py"]),
            Step("manuscript_markdown", "documents", ["documents/build_manuscript.py"]),
            Step("supplement_markdown", "documents", ["documents/build_supplement.py"]),
            Step("document_number_audit", "documents", ["inference/audit_document_inference.py"]),
            Step("reviewer_closure_matrix", "documents", ["data/build_reviewer_closure_matrix.py"]),
            Step("editable_word_and_latex", "documents", ["documents/format_documents.py"]),
            Step("render_main_supplement_marked", "documents", ["documents/render_documents.py"]),
            Step("reviewer_response_with_pages", "documents", ["documents/build_response.py", "--use-rendered-pages"]),
            Step("reviewer_response_word_latex", "documents", ["documents/build_response_docx.py"]),
            Step("render_reviewer_response", "documents", ["documents/render_documents.py", "--stems", "SCI_R1_Respuesta_Revisores"]),
        ])
    names = [s.name for s in steps]
    if len(names) != len(set(names)):
        raise ValueError("Duplicate stage identifiers in the reproduction plan.")
    for step in steps:
        if not (SOURCE / step.arguments[0]).is_file():
            raise ValueError(f"The requested pipeline is incomplete: missing {step.arguments[0]}")
    return steps


def check_environment(documents: bool) -> dict:
    expected_environment = json.loads((SOURCE / "protocol/environment.json").read_text())
    expected_python = expected_environment["python"].split()[0]
    mismatches = []
    if sys.version.split()[0] != expected_python:
        mismatches.append(f"Python {sys.version.split()[0]} != {expected_python}")
    lockfiles = [SOURCE / "protocol/requirements.lock.txt"]
    if documents:
        lockfiles.append(SOURCE / "protocol/documents.requirements.lock.txt")
    installed = {}
    for lock in lockfiles:
        for raw in lock.read_text().splitlines():
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            package, version = line.split("==", 1)
            try:
                actual = importlib.metadata.version(package)
            except importlib.metadata.PackageNotFoundError:
                actual = None
            installed[package] = actual
            if actual != version:
                mismatches.append(f"{package}: {actual!r} != {version!r}")
    tools = {}
    if documents:
        tools = {"pandoc": shutil.which("pandoc"),
                 "libreoffice": shutil.which("soffice") or shutil.which("libreoffice")}
        mismatches.extend(f"Missing external document tool: {name}" for name, path in tools.items() if not path)
    return {"python_executable": sys.executable, "python": sys.version, "installed_versions": installed,
            "external_tools": tools, "mismatches": mismatches, "matches_pinned_environment": not mismatches}


def copy_sources(destination: Path, files: list[Path], steps: list[Step], args, environment: dict) -> dict:
    destination.mkdir(parents=True, exist_ok=False)
    copied = []
    for relative in files:
        source, target = SOURCE / relative, destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        if sha256(target) != sha256(source):
            raise RuntimeError(f"Copy checksum mismatch: {relative}")
        copied.append({"path": str(relative), "bytes": target.stat().st_size, "sha256": sha256(target)})
    logdir = destination / "reproduction_logs"
    logdir.mkdir()
    manifest = {
        "created_utc": utcnow(), "source_root": str(SOURCE), "destination": str(destination),
        "source_policy": "Explicit input whitelist plus Python source files; no historical fit/output directories, no article PDFs.",
        "copied_inputs": copied, "environment": environment,
        "mode": "prepare_only" if args.prepare_only else "smoke_test" if args.smoke_test else "full",
        "documents_requested": args.documents,
        "steps": [asdict(s) | {"command": s.argv(sys.executable, destination)} for s in steps],
    }
    (destination / "reproduction_plan.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def execute(destination: Path, steps: list[Step], environment: dict, smoke: bool) -> None:
    selected = [step for step in steps if step.cheap_check] if smoke else steps
    logdir = destination / "reproduction_logs"
    env = os.environ.copy()
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        env[name] = "1"
    env["PYTHONHASHSEED"] = "0"
    env["MPLBACKEND"] = "Agg"
    # Keep plotting caches and LibreOffice profiles within the new directory.
    env["MPLCONFIGDIR"] = str(logdir / "matplotlib")
    report = {"started_utc": utcnow(), "mode": "smoke_test" if smoke else "full",
              "scientific_workflow_complete": False, "document_visual_review_completed": False,
              "environment": environment, "steps": []}
    report_path = destination / "reproduction_execution.json"

    def checkpoint():
        report_path.write_text(json.dumps(report, indent=2) + "\n")

    checkpoint()
    for index, step in enumerate(selected, 1):
        argv = step.argv(sys.executable, destination)
        log = logdir / f"{index:02d}_{step.name}.log"
        started = time.monotonic()
        print(f"[{index}/{len(selected)}] {step.name} (log: {log.name})", flush=True)
        item = {"name": step.name, "phase": step.phase, "command": argv,
                "log": str(log.relative_to(destination)), "started_utc": utcnow(), "status": "running"}
        report["steps"].append(item)
        checkpoint()
        try:
            with log.open("w") as stream:
                result = subprocess.run(argv, cwd=destination, env=env,
                                        stdout=stream, stderr=subprocess.STDOUT, check=False)
            item.update(returncode=result.returncode, elapsed_seconds=time.monotonic() - started,
                        status="completed" if result.returncode == 0 else "failed")
            checkpoint()
            if result.returncode != 0:
                tail = "\n".join(log.read_text(errors="replace").splitlines()[-18:])
                raise RuntimeError(f"Stage {step.name} failed. Files are preserved. See {log}\n{tail}")
        except BaseException:
            if item["status"] == "running":
                item.update(status="interrupted", elapsed_seconds=time.monotonic() - started)
            report["finished_utc"] = utcnow()
            checkpoint()
            raise
    report.update(finished_utc=utcnow(), scientific_workflow_complete=not smoke,
                  executed_steps=len(selected), expected_steps=len(steps),
                  machine_generated_documents_complete=not smoke and any(s.phase == "documents" for s in steps))
    checkpoint()
    print("Smoke checks completed; ML and inferential workflows were not rerun." if smoke
          else "Reproduction completed. Inspect logs, audits and any rendered documents before submission.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--destination", required=True, type=Path, help="New directory; an existing path is always rejected.")
    parser.add_argument("--jobs", type=int, default=4, help="Parallel workers, with one BLAS/OpenMP thread each (default: 4).")
    parser.add_argument("--documents", action="store_true", help="Also generate Word/LaTeX/PDF, figures, closure matrix and paginated response.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Validate sources/environment and print the plan without creating files or fitting models.")
    mode.add_argument("--prepare-only", action="store_true", help="Copy only reproducible inputs/code and the plan; run no analyses.")
    mode.add_argument("--smoke-test", action="store_true", help="Copy sources then run seven cheap data/mechanics checks only; no ML or resampling.")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be a positive integer.")
    if args.smoke_test and args.documents:
        parser.error("--smoke-test does not execute the document phase; omit --documents.")
    destination = args.destination.expanduser().resolve()
    if destination.exists():
        parser.error(f"Destination already exists; choose a new directory: {destination}")
    if destination == SOURCE or SOURCE in destination.parents or destination in SOURCE.parents:
        parser.error("Destination must be separate from the source tree, not inside it or one of its parents.")
    try:
        files = source_files(args.documents)
        steps = build_plan(args.jobs, args.documents)
        environment = check_environment(args.documents)
        if environment["mismatches"] and not args.prepare_only:
            raise ValueError("Pinned environment mismatch. No dependencies were installed:\n" +
                             "\n".join(environment["mismatches"]))
        if args.dry_run:
            print(f"Validated {len(files)} source/input files. Destination will be {destination}")
            print(f"Python: {sys.executable}; pinned environment matches: {environment['matches_pinned_environment']}")
            for i, step in enumerate(steps, 1):
                print(f"{i:02d}. [{step.phase}] {shlex.join(step.argv(sys.executable, destination))}")
            print("Dry run only: no files created, no ML fitted and no results copied.")
            return
        copy_sources(destination, files, steps, args, environment)
        if args.prepare_only:
            print(f"Prepared {len(files)} source/input files and reproduction_plan.json in {destination}; no analyses executed.")
            return
        execute(destination, steps, environment, args.smoke_test)
    except (ValueError, RuntimeError, OSError) as exc:
        parser.exit(1, str(exc) + "\n")


if __name__ == "__main__":
    main()

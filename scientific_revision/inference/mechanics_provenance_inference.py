#!/usr/bin/env python3
"""Paired campaign uncertainty for the audit effect on deterministic mechanics."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from campaign_inference import provenance_comparison


def as_long(frame):
    rows = []
    for candidate in ["ACI", "fib14", "ChenTeng", "Alzate"]:
        d = frame[["row_id", "study_id", "Vf_kN", candidate]].rename(
            columns={"Vf_kN": "y_true", candidate: "y_pred"})
        d["candidate"] = candidate
        # A common evaluation label aligns these fixed mechanics predictions
        # with the held-out ML predictions; no fitting is done for benchmarks.
        d["protocol"] = "LOSO"
        d["repeat"] = 0
        rows.append(d)
    return pd.concat(rows, ignore_index=True)


def main():
    root = Path(__file__).resolve().parent.parent
    source = root / "mechanics"
    out = root / "inference/model_inference/raw_corrected/mechanics"
    raw_file = source / "benchmarks_raw_matched_53.csv"
    verified_file = source / "benchmarks.csv"
    raw = pd.read_csv(raw_file)
    verified = pd.read_csv(verified_file)
    table = provenance_comparison(as_long(raw), as_long(verified),
                                  task="regression", output_dir=out)
    table["protocol"] = "deterministic benchmark on identical 53 rows"
    table.to_csv(out / "raw_corrected_paired_effect.csv", index=False)
    reference = pd.read_csv(source / "raw_vs_verified_mechanics_metrics.csv")
    # Source metrics contain independent full-precision calculations; the
    # campaign-bootstrap point metric is also checked directly from rows here.
    for _, row in table.iterrows():
        for df, value in [(raw, row.raw_metric), (verified, row.corrected_metric)]:
            ae = np.abs(df.Vf_kN - df[row.candidate])
            assert np.isclose(ae.mean(), value, rtol=1e-12, atol=1e-12)
    manifest = {
        "inputs": {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in [raw_file, verified_file]},
        "n_specimens": len(verified), "n_campaigns": verified.study_id.nunique(),
        "n_mechanics_models": 4,
        "source_metrics_rows": len(reference),
        "scope": "Audit-induced change, fixed benchmark predictions, exact paired campaign composition bootstrap",
        "point_metrics_independently_checked": True,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(table[["candidate", "raw_metric", "corrected_metric", "estimate",
                 "interval_low", "interval_high"]].to_string(index=False))


if __name__ == "__main__":
    main()

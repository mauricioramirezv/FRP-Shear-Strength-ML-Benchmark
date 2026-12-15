#!/usr/bin/env python3
"""Campaign-restricted randomization test of a prespecified small LOSO pipeline.

The tested pipeline is Logistic_small(WC, alpha_f_deg), with C chosen afresh
inside every outer training set from pooled GroupKFold validation predictions.
This is not a test of the winner among all classification families.
"""
from __future__ import annotations

import os
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import argparse
import hashlib
import json
import math
import platform
import time
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from joblib import Parallel, delayed
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score
from sklearn.model_selection import GroupKFold
from threadpoolctl import threadpool_limits


FIT_SEED = 20261001
DEFAULT_PERMUTATION_SEED = 20261214
C_GRID = [0.1, 1.0, 10.0]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode_training_only(train: pd.DataFrame, test: pd.DataFrame):
    # Independently written equivalent of engine.preprocess(..., 'small').
    a = train[["alpha_f_deg"]].to_numpy(float)
    b = test[["alpha_f_deg"]].to_numpy(float)
    median = np.nanmedian(a, axis=0)
    median = np.nan_to_num(median, nan=0.0)
    a = np.where(np.isnan(a), median, a)
    b = np.where(np.isnan(b), median, b)
    mean = a.mean(axis=0)
    sd = a.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    ca = np.column_stack([train.WC.eq(c).to_numpy(float) for c in ["U", "C"]])
    cb = np.column_stack([test.WC.eq(c).to_numpy(float) for c in ["U", "C"]])
    return np.column_stack([(a-mean)/sd, ca]), np.column_stack([(b-mean)/sd, cb])


def prepare_fold_cache(df: pd.DataFrame):
    groups = df.paper_ref.to_numpy()
    cache = []
    audits = []
    for group in sorted(np.unique(groups)):
        tr = np.flatnonzero(groups != group)
        te = np.flatnonzero(groups == group)
        train, test = df.iloc[tr], df.iloc[te]
        assert set(train.paper_ref).isdisjoint(test.paper_ref)
        a, b = encode_training_only(train, test)
        inner = []
        splitter = GroupKFold(n_splits=min(5, train.paper_ref.nunique()))
        for k, (itr, ite) in enumerate(splitter.split(train, groups=train.paper_ref)):
            itrain, itest = train.iloc[itr], train.iloc[ite]
            assert set(itrain.paper_ref).isdisjoint(itest.paper_ref)
            ia, ib = encode_training_only(itrain, itest)
            inner.append((itr, ite, ia, ib))
            audits.append({"outer_paper_ref": int(group), "level": "inner", "inner_fold": k,
                           "train_ids": json.dumps(itrain.row_id.tolist()), "test_ids": json.dumps(itest.row_id.tolist())})
        cache.append({"paper_ref": int(group), "tr": tr, "te": te, "a": a, "b": b, "inner": inner})
        audits.append({"outer_paper_ref": int(group), "level": "outer", "inner_fold": -1,
                       "train_ids": json.dumps(train.row_id.tolist()), "test_ids": json.dumps(test.row_id.tolist())})
    return cache, pd.DataFrame(audits)


def fit_small(a, b, y, c):
    if len(np.unique(y)) < 2:
        return np.full(len(b), int(y[0]), dtype=np.uint8)
    estimator = LogisticRegression(C=c, max_iter=5000, solver="liblinear", class_weight="balanced", random_state=FIT_SEED)
    estimator.fit(a, y)
    return estimator.predict(b).astype(np.uint8)


def evaluate(cache, y):
    pred = np.empty(len(y), dtype=np.uint8)
    chosen = []
    for fold in cache:
        yt = y[fold["tr"]]
        best_score = -np.inf
        best_c = None
        for c in C_GRID:
            pooled = np.empty(len(yt), dtype=np.uint8)
            for itr, ite, a, b in fold["inner"]:
                pooled[ite] = fit_small(a, b, yt[itr], c)
            score = float(balanced_accuracy_score(yt, pooled))
            # Identical deterministic first-grid-value tie rule to the engine.
            if score > best_score + 1e-12:
                best_score = score
                best_c = c
        pred[fold["te"]] = fit_small(fold["a"], fold["b"], yt, best_c)
        chosen.append({"paper_ref": fold["paper_ref"], "C": best_c, "inner_BA": best_score})
    return float(balanced_accuracy_score(y, pred)), pred, chosen


def permuted_evaluation(index, seed, cache, y, group_indices):
    rng = np.random.default_rng(np.random.SeedSequence([seed, index]))
    yp = y.copy()
    for ids in group_indices:
        yp[ids] = rng.permutation(y[ids])
        assert yp[ids].sum() == y[ids].sum()
    score, pred, chosen = evaluate(cache, yp)
    return {"permutation": index, "BA": score, "n_changed_labels": int(np.sum(yp != y)),
            "label_sha256": hashlib.sha256(yp.tobytes()).hexdigest(),
            "label_bits_hex": np.packbits(yp).tobytes().hex(),
            "prediction_bits_hex": np.packbits(pred).tobytes().hex(),
            "selected_C_by_paper_ref": json.dumps({r["paper_ref"]: r["C"] for r in chosen}, sort_keys=True)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--permutations", type=int, default=1999)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--seed", type=int, default=DEFAULT_PERMUTATION_SEED)
    p.add_argument("--batch-size", type=int, default=100)
    args = p.parse_args()
    assert args.permutations > 0 and args.batch_size > 0
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(args.data)
    assert len(df) == 53 and df.row_id.is_unique and df.paper_ref.nunique() == 8
    assert set(df.FM) == {"D", "R"} and set(df.WC) <= {"S", "U", "C"}
    y = (df.FM == "R").to_numpy(np.uint8)
    assert y.sum() == 13
    groups = df.paper_ref.to_numpy()
    group_indices = [np.flatnonzero(groups == g) for g in sorted(np.unique(groups))]
    group_counts = pd.DataFrame([{"paper_ref": int(g), "study_id": str(df.loc[df.paper_ref.eq(g), "study_id"].iloc[0]),
                                 "n": int(np.sum(groups == g)), "rupture": int(y[groups == g].sum()),
                                 "distinct_label_allocations": math.comb(int(np.sum(groups == g)), int(y[groups == g].sum()))}
                                for g in sorted(np.unique(groups))])
    conditional_space = math.prod(int(v) for v in group_counts.distinct_label_allocations)
    fixed_studies = group_counts.loc[group_counts.distinct_label_allocations.eq(1), "study_id"].tolist()
    protocol = {
        "data_sha256": sha256(args.data), "n": len(df), "row_order": df.row_id.tolist(),
        "pipeline": "Logistic_small(WC + fibre angle), prespecified family; no global candidate selection",
        "C_grid": C_GRID, "fit_seed": FIT_SEED, "permutation_seed": args.seed,
        "permutation_rng": "numpy default_rng(SeedSequence([permutation_seed, permutation_index])), indices 1..B",
        "restriction": "permute failure labels independently within each paper_ref, preserving each campaign's composition",
        "n_permutations": args.permutations, "outer": "leave one paper_ref out",
        "inner": "GroupKFold(min(5,n_training_campaigns)); pooled BA; C reselected for each permutation and outer fold",
        "preprocessing": "training-only angle mean/SD, fixed S/U/C vocabulary with S reference; cached because X is fixed and labels are never used",
        "class_weight": "balanced, recomputed for every model fit; constant predictor if training has one class",
        "statistic": "BA of concatenated outer held-out predictions",
        "p_value": "(1 + number of null BA >= observed BA - 1e-12)/(B + 1)",
        "single_class_studies_unchanged": fixed_studies,
        "conditional_label_allocations": conditional_space,
        "scope": "conditional association within campaigns for this small pipeline; not a test that the best of all classifiers generalizes beyond chance",
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__, "sklearn": sklearn.__version__},
    }
    protocol_path = out / "permutation_protocol.json"
    encoded = json.dumps(protocol, indent=2, ensure_ascii=False)
    if protocol_path.exists() and protocol_path.read_text() != encoded:
        raise ValueError("Output folder already has another protocol; use a separate output folder.")
    protocol_path.write_text(encoded)
    t0 = time.perf_counter()
    cache, audits = prepare_fold_cache(df)
    audits.to_csv(out / "fold_ids.csv", index=False)
    group_counts.to_csv(out / "campaign_label_composition.csv", index=False)
    with threadpool_limits(limits=1):
        observed_ba, observed_pred, observed_c = evaluate(cache, y)
    observed = df[["row_id", "paper_ref", "study_id", "WC", "alpha_f_deg"]].copy()
    observed["y_true"] = y
    observed["y_pred"] = observed_pred
    observed.to_csv(out / "observed_predictions.csv", index=False)
    pd.DataFrame(observed_c).to_csv(out / "observed_selected_C.csv", index=False)
    observed_seconds = time.perf_counter() - t0
    print(json.dumps({"observed_BA": observed_ba, "observed_seconds": observed_seconds, "permutations": args.permutations}), flush=True)
    nullpath = out / "restricted_null.csv"
    if nullpath.exists():
        null = pd.read_csv(nullpath)
        existing = set(null.permutation.tolist())
        assert null.permutation.is_unique and existing <= set(range(1, args.permutations+1))
        records = null.to_dict("records")
    else:
        existing = set()
        records = []
    indices = [i for i in range(1, args.permutations+1) if i not in existing]
    with threadpool_limits(limits=1), Parallel(n_jobs=args.jobs, backend="loky") as parallel:
        for start in range(0, len(indices), args.batch_size):
            batch = indices[start:start+args.batch_size]
            records.extend(parallel(delayed(permuted_evaluation)(i, args.seed, cache, y, group_indices) for i in batch))
            null = pd.DataFrame(records).sort_values("permutation")
            null.to_csv(nullpath, index=False)
            print(json.dumps({"completed": len(null), "requested": args.permutations, "elapsed_seconds": time.perf_counter()-t0}), flush=True)
    null = pd.DataFrame(records).sort_values("permutation")
    assert len(null) == args.permutations and null.permutation.is_unique
    exceed = int(np.sum(null.BA >= observed_ba - 1e-12))
    pv = (1 + exceed) / (1 + len(null))
    summary = {
        "status": "COMPLETE", "n_permutations": len(null), "observed_BA": observed_ba,
        "null_mean_BA": float(null.BA.mean()), "null_sd_BA": float(null.BA.std(ddof=1)) if len(null) > 1 else None,
        "null_q025_BA": float(null.BA.quantile(.025)), "null_q95_BA": float(null.BA.quantile(.95)),
        "null_q975_BA": float(null.BA.quantile(.975)), "exceedances_including_ties": exceed,
        "p_plus_one": pv, "minimum_attainable_p": 1/(len(null)+1),
        "distinct_permuted_label_vectors": int(null.label_sha256.nunique()),
        "conditional_label_space": conditional_space, "fixed_studies": fixed_studies,
        "observed_fit_and_cache_seconds": observed_seconds, "elapsed_seconds": time.perf_counter()-t0,
        "workers": args.jobs, "protocol_sha256": sha256(protocol_path), "script_sha256": sha256(Path(__file__)),
        "caution": "Randomization is conditional on campaign label composition; pure-class campaigns cannot exchange labels internally. This p-value concerns only the prespecified small logistic pipeline.",
    }
    (out / "permutation_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print(json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()

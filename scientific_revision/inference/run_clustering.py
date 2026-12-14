#!/usr/bin/env python3
"""Regenerate full clustering sensitivity and campaign-restricted associations."""
from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import os
import platform
import time
import warnings
from pathlib import Path

for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_var, "1")

import numpy as np
import pandas as pd
import scipy
import sklearn
from joblib import Parallel, delayed
from scipy.special import xlogy
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.metrics import (adjusted_mutual_info_score, adjusted_rand_score,
                             calinski_harabasz_score, davies_bouldin_score,
                             normalized_mutual_info_score, silhouette_score)
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from threadpoolctl import threadpool_limits

from features_x3 import (X1, X2_HISTORICAL, X3_DIMENSIONLESS,
                         X3_HISTORICAL, derive_x3)

SEED = 20261001
REPEATS = 100
FRACTION = 0.80
N_PERMUTATIONS = 19999
FEATURES = {"X1_full": X1, "X2_historical": X2_HISTORICAL,
            "X3_historical": X3_HISTORICAL,
            "X3_dimensionless": X3_DIMENSIONLESS}
ALGORITHMS = ["KMeans", "Agglomerative_Ward", "GMM"]


def make_preprocessor(cols):
    return ColumnTransformer([
        ("numeric", StandardScaler(), [c for c in cols if c != "WC"]),
        ("categorical", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["WC"])
    ], verbose_feature_names_out=False)


def fit_clusterer(algorithm, k, x, seed):
    if algorithm == "KMeans":
        model = KMeans(n_clusters=k, n_init=50, random_state=seed)
    elif algorithm == "Agglomerative_Ward":
        model = AgglomerativeClustering(n_clusters=k, linkage="ward")
    elif algorithm == "GMM":
        model = GaussianMixture(n_components=k, covariance_type="full", n_init=20,
                                reg_covar=1e-6, random_state=seed)
    else:
        raise ValueError(algorithm)
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        labels = model.fit_predict(x)
    return np.asarray(labels), [str(v.message) for v in w]


def evaluate_solution(feature_set, algorithm, k, x):
    start = time.perf_counter()
    row = {"feature_set": feature_set, "algorithm": algorithm, "k": k,
           "solution_id": f"{feature_set}__{algorithm}__k{k}"}
    with threadpool_limits(limits=1):
        try:
            labels, full_warnings = fit_clusterer(algorithm, k, x, SEED)
            counts = np.unique(labels, return_counts=True)[1]
            row.update({"silhouette": float(silhouette_score(x, labels)),
                        "davies_bouldin": float(davies_bouldin_score(x, labels)),
                        "calinski_harabasz": float(calinski_harabasz_score(x, labels)),
                        "min_cluster_size": int(counts.min()),
                        "max_cluster_size": int(counts.max()),
                        "n_clusters_observed": int(len(counts)),
                        "full_fit_warnings": " | ".join(sorted(set(full_warnings)))})
        except Exception as e:
            row.update({"status": "full_fit_failed", "error": repr(e),
                        "elapsed_seconds": time.perf_counter()-start})
            return row, None, []
        rng = np.random.default_rng(SEED)
        size = max(k+2, int(round(len(x)*FRACTION)))
        aris = []
        repeats = []
        for r in range(REPEATS):
            idx = np.sort(rng.choice(len(x), size=size, replace=False))
            repeat_row = {"solution_id": row["solution_id"], "repeat": r,
                          "seed": SEED+r+1, "subsample_n": size}
            try:
                sublabels, warn = fit_clusterer(algorithm, k, x[idx], SEED+r+1)
                if len(np.unique(sublabels)) < 2:
                    raise ValueError("Only one observed cluster")
                ari = float(adjusted_rand_score(labels[idx], sublabels))
                aris.append(ari)
                repeat_row.update({"ARI": ari, "status": "ok",
                                   "warnings": " | ".join(sorted(set(warn)))})
            except Exception as e:
                repeat_row.update({"ARI": np.nan, "status": "failed", "error": repr(e)})
            repeats.append(repeat_row)
        row.update({"stability_ARI_mean": float(np.mean(aris)) if aris else np.nan,
                    "stability_ARI_sd": float(np.std(aris, ddof=1)) if len(aris)>1 else np.nan,
                    "stability_valid_repeats": len(aris), "status": "ok",
                    "elapsed_seconds": time.perf_counter()-start})
        return row, labels, repeats


def rank_scope(evaluation, scope, features, kmax):
    sub = evaluation.loc[evaluation.feature_set.isin(features) &
                         evaluation.k.le(kmax) & evaluation.status.eq("ok")].copy()
    for metric, ascending in [("silhouette", False), ("davies_bouldin", True),
                              ("calinski_harabasz", False), ("stability_ARI_mean", False)]:
        sub["rank_"+metric] = sub[metric].rank(method="min", ascending=ascending)
    sub["aggregate_rank"] = sub[["rank_"+m for m in
        ["silhouette", "davies_bouldin", "calinski_harabasz", "stability_ARI_mean"]]].mean(axis=1)
    sub["fragile_small_cluster"] = sub.min_cluster_size.lt(3)
    sub["scope"] = scope
    sub["k_range"] = f"2-{kmax}"
    eligible = sub.loc[~sub.fragile_small_cluster & sub.stability_valid_repeats.gt(0)]
    if eligible.empty:
        raise ValueError(f"No eligible solution for {scope}, k<= {kmax}")
    selected = []
    for criterion, sort_cols, asc in [
        ("historical_composite_rank", ["aggregate_rank", "silhouette", "stability_ARI_mean", "solution_id"], [True, False, False, True]),
        ("silhouette_sensitivity", ["silhouette", "stability_ARI_mean", "solution_id"], [False, False, True])]:
        first = eligible.sort_values(sort_cols, ascending=asc).iloc[0].to_dict()
        first["selection_criterion"] = criterion
        selected.append(first)
    return sub, selected


def entropy_counts(counts):
    p = np.asarray(counts, dtype=float)/np.sum(counts)
    return -np.sum(xlogy(p, p))


def mutual_info_binary(labels, binary_rows):
    """Vector MI(labels, binary outcome) in nats for rows of permutations."""
    binary_rows = np.atleast_2d(binary_rows)
    n = len(labels)
    n1 = binary_rows.sum(axis=1).astype(float)
    n0 = n-n1
    ans = np.zeros(len(binary_rows), dtype=float)
    for lab in np.unique(labels):
        mask = labels == lab
        size = mask.sum()
        c1 = binary_rows[:, mask].sum(axis=1).astype(float)
        c0 = size-c1
        for cell, cy in [(c1, n1), (c0, n0)]:
            ratio = np.divide(cell*n, size*cy, out=np.ones_like(cell), where=cy>0)
            ans += xlogy(cell/n, ratio)
    return ans


def conditional_mutual_info(labels, y_rows, studies):
    y_rows = np.atleast_2d(y_rows)
    result = np.zeros(len(y_rows), dtype=float)
    for study in np.unique(studies):
        idx = np.flatnonzero(studies == study)
        result += (len(idx)/len(labels))*mutual_info_binary(labels[idx], y_rows[:, idx])
    return result


def holm(values):
    a = np.asarray(values, dtype=float)
    order = np.argsort(a)
    adj = np.minimum(1, np.maximum.accumulate(a[order]*(len(a)-np.arange(len(a)))))
    result = np.empty(len(a)); result[order] = adj
    return result


def cache_specification(data_path):
    """Reject stale fitted checkpoints if data, descriptors, code or versions change."""
    fitting_source="\n".join(inspect.getsource(f) for f in
                             [make_preprocessor,fit_clusterer,evaluate_solution])
    return {"input_sha256":hashlib.sha256(Path(data_path).read_bytes()).hexdigest(),
            "descriptors_sha256":hashlib.sha256((Path(__file__).parent/"features_x3.py").read_bytes()).hexdigest(),
            "fitting_code_sha256":hashlib.sha256(fitting_source.encode()).hexdigest(),
            "features":FEATURES,"seed":SEED,"stability_repeats":REPEATS,"fraction":FRACTION,
            "numpy":np.__version__,"scipy":scipy.__version__,"sklearn":sklearn.__version__}


def restricted_associations(data, selected, assignments, out):
    y = data.FM.eq("R").astype(int).to_numpy()
    study = data.study_id.astype(str).to_numpy()
    y_perm = np.tile(y, (N_PERMUTATIONS, 1)).astype(np.int8)
    rng = np.random.default_rng(SEED+71)
    for g in np.unique(study):
        idx = np.flatnonzero(study == g)
        y_perm[:, idx] = rng.permuted(y_perm[:, idx], axis=1)
        assert np.all(y_perm[:, idx].sum(axis=1) == y[idx].sum())
    unique_selected = selected.drop_duplicates("solution_id")
    rows, null_rows = [], []
    for sid in unique_selected.solution_id:
        cluster = assignments.loc[assignments.solution_id.eq(sid)].set_index("row_id").loc[data.row_id, "cluster"].to_numpy()
        nmi = normalized_mutual_info_score(cluster, y)
        mi_null = mutual_info_binary(cluster, y_perm)
        den = .5*(entropy_counts(np.unique(cluster, return_counts=True)[1])+entropy_counts(np.bincount(y)))
        nmi_null = mi_null/den
        cmi = float(conditional_mutual_info(cluster, y, study)[0])
        cmi_null = conditional_mutual_info(cluster, y_perm, study)
        # Verify the vectorized MI calculation against the primary library function.
        for i in [0,1,2,17,N_PERMUTATIONS-1]:
            assert np.isclose(nmi_null[i], normalized_mutual_info_score(cluster, y_perm[i]), atol=1e-12)
        rows.append({"solution_id": sid, "NMI_failure": nmi,
                     "AMI_failure": adjusted_mutual_info_score(cluster,y),
                     "ARI_failure": adjusted_rand_score(cluster,y),
                     "CMI_failure_given_campaign_nats": cmi,
                     "NMI_campaign_descriptive": normalized_mutual_info_score(cluster,study),
                     "AMI_campaign_descriptive": adjusted_mutual_info_score(cluster,study),
                     "ARI_campaign_descriptive": adjusted_rand_score(cluster,study),
                     "NMI_failure_p_within_campaign": (1+np.sum(nmi_null>=nmi-1e-12))/(N_PERMUTATIONS+1),
                     "CMI_failure_p_within_campaign": (1+np.sum(cmi_null>=cmi-1e-12))/(N_PERMUTATIONS+1),
                     "NMI_null_mean": float(nmi_null.mean()),
                     "CMI_null_mean": float(cmi_null.mean()),
                     "NMI_null_q95": float(np.quantile(nmi_null,.95)),
                     "CMI_null_q95": float(np.quantile(cmi_null,.95)),
                     "n_permutations": N_PERMUTATIONS, "permutation_seed": SEED+71})
        null_rows.append(pd.DataFrame({"solution_id":sid,"permutation":np.arange(1,N_PERMUTATIONS+1),
                                      "NMI_failure":nmi_null,"CMI_failure_given_campaign_nats":cmi_null}))
    assoc=pd.DataFrame(rows)
    assoc["NMI_p_Holm_selected_solutions"] = holm(assoc.NMI_failure_p_within_campaign)
    assoc["CMI_p_Holm_selected_solutions"] = holm(assoc.CMI_failure_p_within_campaign)
    assoc.to_csv(out/"clustering_restricted_associations.csv",index=False)
    pd.concat(null_rows,ignore_index=True).to_csv(out/"clustering_permutation_null.csv.gz",index=False,compression="gzip")
    return selected.merge(assoc,on="solution_id",validate="many_to_one")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--data",type=Path,default=Path(__file__).resolve().parent.parent/"data/verified_53.csv")
    parser.add_argument("--out",type=Path,default=Path(__file__).resolve().parent/"clustering")
    parser.add_argument("--jobs",type=int,default=2)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    start=time.perf_counter()
    data=derive_x3(pd.read_csv(args.data))
    assert len(data)==53 and data.study_id.nunique()==8 and data.row_id.is_unique
    matrix={}
    prep_rows=[]
    for fs, cols in FEATURES.items():
        assert not set(cols)&{"FM","Vf_kN","V_kN","paper_ref","study_id","row_id","normalized_Vf_scaled"}
        prep=make_preprocessor(cols)
        matrix[fs]=np.asarray(prep.fit_transform(data[cols]),dtype=float)
        numeric=[c for c in cols if c!="WC"]
        scaler=prep.named_transformers_["numeric"]
        for name,mean,scale in zip(numeric,scaler.mean_,scaler.scale_):
            prep_rows.append({"feature_set":fs,"feature":name,"mean":mean,"scale":scale})
    pd.DataFrame(prep_rows).to_csv(args.out/"clustering_scalers.csv",index=False)
    data[["row_id","study_id"]+list(dict.fromkeys(X3_HISTORICAL+X3_DIMENSIONLESS))].to_csv(args.out/"X3_descriptors.csv",index=False)
    tasks=[(fs,alg,k) for fs in FEATURES for alg in ALGORITHMS for k in range(2,11)]
    checkpoint=args.out/"solution_checkpoints"
    checkpoint.mkdir(exist_ok=True)
    cache_meta=checkpoint/"cache_manifest.json"
    current_spec=cache_specification(args.data)
    if cache_meta.exists():
        if json.loads(cache_meta.read_text())!=current_spec:
            raise ValueError("Checkpoint provenance differs. Choose a fresh --out directory.")
    elif any(checkpoint.glob("*.json")):
        raise ValueError("Existing checkpoints lack provenance. Choose a fresh --out directory.")
    else:
        cache_meta.write_text(json.dumps(current_spec,indent=2))
    def run_task(fs,alg,k):
        p=checkpoint/f"{fs}__{alg}__k{k}.json"
        if p.exists():
            saved=json.loads(p.read_text())
            return saved["row"],np.asarray(saved["labels"]) if saved["labels"] is not None else None,saved["stability"]
        row,labels,reps=evaluate_solution(fs,alg,k,matrix[fs])
        p.write_text(json.dumps({"row":row,"labels":labels.tolist() if labels is not None else None,"stability":reps},indent=2))
        print(f"Completed {row['solution_id']} {row['status']}, {row['elapsed_seconds']:.1f}s",flush=True)
        return row,labels,reps
    results=Parallel(n_jobs=args.jobs,backend="loky")(delayed(run_task)(fs,alg,k) for fs,alg,k in tasks)
    eval_rows, assign_rows, stab_rows=[],[],[]
    for row,labels,reps in results:
        eval_rows.append(row);stab_rows.extend(reps)
        if labels is not None:
            for i,lab in enumerate(labels):
                assign_rows.append({"solution_id":row["solution_id"],"feature_set":row["feature_set"],
                    "algorithm":row["algorithm"],"k":row["k"],"row_id":data.iloc[i].row_id,
                    "study_id":data.iloc[i].study_id,"FM":data.iloc[i].FM,"WC":data.iloc[i].WC,"cluster":int(lab)})
    evaluation=pd.DataFrame(eval_rows);assignments=pd.DataFrame(assign_rows)
    evaluation.to_csv(args.out/"clustering_all_solutions.csv",index=False)
    assignments.to_csv(args.out/"clustering_all_assignments.csv",index=False)
    pd.DataFrame(stab_rows).to_csv(args.out/"clustering_stability_repeats.csv",index=False)
    assert len(evaluation)==108 and evaluation.solution_id.nunique()==108
    ranks=[]; selected=[]
    scopes={fs:[fs] for fs in FEATURES}
    scopes["legacy_X1_X2_pooled"]=["X1_full","X2_historical"]
    for scope, fs in scopes.items():
        for kmax in [6,10]:
            ranked, chosen=rank_scope(evaluation,scope,fs,kmax)
            ranks.append(ranked);selected.extend(chosen)
    pd.concat(ranks,ignore_index=True).to_csv(args.out/"clustering_all_rankings.csv",index=False)
    selected=pd.DataFrame(selected)
    selected=restricted_associations(data,selected,assignments,args.out)
    selected.to_csv(args.out/"clustering_selected_solutions.csv",index=False)
    primary=selected.loc[selected.scope.eq("X3_dimensionless") & selected.k_range.eq("2-6") &
                         selected.selection_criterion.eq("historical_composite_rank")].iloc[0]
    ps=assignments.loc[assignments.solution_id.eq(primary.solution_id)].copy()
    for col in ["FM","WC","study_id"]:
        pd.crosstab(ps.cluster,ps[col]).to_csv(args.out/f"primary_X3_cluster_by_{col}.csv")
    with threadpool_limits(limits=1):
        pca=PCA(n_components=2)
        coords=pca.fit_transform(matrix["X3_dimensionless"])
    ps=ps.set_index("row_id").loc[data.row_id].reset_index()
    ps["PC1"]=coords[:,0];ps["PC2"]=coords[:,1]
    ps.to_csv(args.out/"primary_X3_PCA.csv",index=False)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    marks={"S1":"o","S2":"s","S3":"^","S4":"D","S5":"v","S6":"P","S7":"X","S8":"*"}
    fig,axs=plt.subplots(1,2,figsize=(11,4.8),layout="constrained")
    for g in sorted(ps.study_id.unique()):
        v=ps.loc[ps.study_id.eq(g)]
        kwargs={"facecolors":"none","edgecolors":"black"} if g=="S4" else {}
        axs[0].scatter(v.PC1,v.PC2,marker=marks[g],s=85 if g=="S8" else 50,label=g,alpha=.85,**kwargs)
    axs[0].legend(ncol=2,fontsize=8);axs[0].set_title("Campaign identity (descriptive)")
    for c in sorted(ps.cluster.unique()):
        v=ps.loc[ps.cluster.eq(c)]
        axs[1].scatter(v.PC1,v.PC2,s=50,label=f"C{c}",alpha=.85)
    axs[1].legend(ncol=2,fontsize=8);axs[1].set_title(f"{primary.algorithm}; k={int(primary.k)}")
    for ax in axs:
        ax.set_xlabel(f"PC1 ({pca.explained_variance_ratio_[0]:.1%})")
        ax.set_ylabel(f"PC2 ({pca.explained_variance_ratio_[1]:.1%})")
    fig.suptitle("X3 dimensionless: original search range k=2–6")
    fig.savefig(args.out/"clustering_X3_PCA.png",dpi=250)
    fig.savefig(args.out/"clustering_X3_PCA.pdf")
    plt.close(fig)
    manifest={"revision_date":"2026-12-14","input":str(args.data),
        "input_sha256":hashlib.sha256(args.data.read_bytes()).hexdigest(),
        "protocol_sha256":hashlib.sha256((Path(__file__).parent/"PROTOCOL_BEFORE_EXECUTION.md").read_bytes()).hexdigest(),
        "python":platform.python_version(),"numpy":np.__version__,"pandas":pd.__version__,
        "scipy":scipy.__version__,"sklearn":sklearn.__version__,"seed":SEED,
        "stability_repeats":REPEATS,"permutations":N_PERMUTATIONS,
        "n_solutions":len(evaluation),"n_complete_solutions":int(evaluation.status.eq("ok").sum()),
        "n_unique_selected_solutions":int(selected.solution_id.nunique()),
        "elapsed_seconds":time.perf_counter()-start,
        "primary_X3_dimensionless_solution":primary.to_dict(),
        "notes":["All clustering candidates retained; no failure-mode-guided selection.",
                 "Campaign associations are descriptive; failure-mode tests permute labels within campaign.",
                 "Legacy X2 is a fixed unsupervised sensitivity set; does not implement supervised X2 selection."]}
    (args.out/"clustering_run_manifest.json").write_text(json.dumps(manifest,indent=2,default=str))
    print(selected[["scope","k_range","selection_criterion","solution_id","silhouette",
                    "NMI_failure_p_within_campaign","CMI_failure_p_within_campaign"]].to_string(index=False),flush=True)


if __name__=="__main__":
    main()

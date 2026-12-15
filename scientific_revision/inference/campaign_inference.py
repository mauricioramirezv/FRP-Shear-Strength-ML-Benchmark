#!/usr/bin/env python3
"""Paired campaign-composition sensitivity from fixed archived predictions.

Input long schema: candidate, protocol ('LOSO'/'random'), repeat, row_id,
study_id, y_true, y_pred.  Optional context keys scenario, task and target are
handled by the CLI. Regression y values must be in the intended reporting
units (the revision model engine exports inverse-transformed kN predictions).

All 6,435 distinct multiplicity vectors are enumerated for 8 campaigns with
their MULTINOMIAL probabilities.  Uniform weights on the vectors are wrong.
The resulting intervals concern fixed-prediction test-set composition only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import gammaln

SEED = 20261001


def _compositions(total: int, parts: int, prefix=()):
    if parts == 1:
        yield prefix+(total,)
    else:
        for first in range(total+1):
            yield from _compositions(total-first,parts-1,prefix+(first,))


@dataclass
class CampaignWeights:
    campaigns: np.ndarray
    weights: np.ndarray
    probabilities: np.ndarray
    method: str
    seed: int

    @classmethod
    def make(cls, campaigns, max_exact_vectors=200_000, monte_carlo_repeats=20_000, seed=SEED+89):
        campaigns=np.asarray(sorted(pd.unique(np.asarray(campaigns))),dtype=str)
        g=len(campaigns)
        if g<2:
            raise ValueError("At least two campaigns required")
        n_vectors=math.comb(2*g-1,g-1)
        if n_vectors<=max_exact_vectors:
            weights=np.asarray(list(_compositions(g,g)),dtype=np.int16)
            logp=gammaln(g+1)-gammaln(weights+1).sum(axis=1)-g*np.log(g)
            probabilities=np.exp(logp)
            assert len(weights)==n_vectors
            assert np.isclose(probabilities.sum(),1,atol=1e-12)
            probabilities=probabilities/probabilities.sum()
            method="exact_multinomial_campaign_multiplicities"
        else:
            rng=np.random.default_rng(seed)
            weights=rng.multinomial(g,np.full(g,1/g),size=monte_carlo_repeats).astype(np.int16)
            probabilities=np.full(monte_carlo_repeats,1/monte_carlo_repeats)
            method="monte_carlo_campaign_bootstrap"
        assert np.all(weights.sum(axis=1)==g)
        return cls(campaigns,weights,probabilities,method,seed)

    @property
    def point_weights(self):
        return np.ones((1,len(self.campaigns)))

    @property
    def omitted_campaign_weights(self):
        g=len(self.campaigns)
        return np.ones((g,g))-np.eye(g)

    def save(self, path):
        table=pd.DataFrame(self.weights,columns=self.campaigns)
        table.insert(0,"probability",self.probabilities)
        table.insert(0,"resample_id",np.arange(len(table)))
        table.to_csv(path,index=False)


def weighted_quantile(values, probabilities, quantiles=(.025,.975)):
    values=np.asarray(values,dtype=float)
    probabilities=np.asarray(probabilities,dtype=float)
    good=np.isfinite(values)&np.isfinite(probabilities)&(probabilities>0)
    if not good.any():
        return np.full(len(quantiles),np.nan)
    order=np.argsort(values[good],kind="stable")
    v=values[good][order];p=probabilities[good][order]
    cumulative=np.cumsum(p)/p.sum()
    indexes=np.searchsorted(cumulative,np.asarray(quantiles),side="left")
    return v[np.minimum(indexes,len(v)-1)]


def summarize_draws(draws, weights: CampaignWeights, point, jackknife=None):
    lo,hi=weighted_quantile(draws,weights.probabilities)
    valid=np.isfinite(draws)
    result={"estimate":float(point),"interval_low":float(lo),"interval_high":float(hi),
            "defined_probability":float(weights.probabilities[valid].sum()),
            "undefined_probability":float(weights.probabilities[~valid].sum()),
            "n_defined_vectors":int(valid.sum()),"n_vectors":int(len(draws)),
            "n_campaigns":int(len(weights.campaigns)),"resampling_method":weights.method}
    if jackknife is not None:
        j=np.asarray(jackknife,dtype=float)
        result["omitted_campaign_min"]=float(np.nanmin(j)) if np.isfinite(j).any() else np.nan
        result["omitted_campaign_max"]=float(np.nanmax(j)) if np.isfinite(j).any() else np.nan
        result["omitted_campaign_defined"]=int(np.isfinite(j).sum())
    return result


def _metric_vectors(group, weights, campaigns, task):
    """Return metric per resample, averaging per-repeat METRICS (not preds)."""
    if "repeat" not in group:
        group=group.assign(repeat=0)
    result=[]
    campaign_index={s:i for i,s in enumerate(campaigns)}
    for repeat,sub in group.groupby("repeat",sort=True,dropna=False):
        if sub.row_id.duplicated().any():
            raise ValueError(f"Duplicate predictions for repeat {repeat}")
        studies=sub.study_id.astype(str).map(campaign_index)
        if studies.isna().any():
            raise ValueError("Unknown campaign")
        index=studies.to_numpy(dtype=int)
        y=sub.y_true.to_numpy(dtype=float);p=sub.y_pred.to_numpy(dtype=float)
        if not np.isfinite(y).all() or not np.isfinite(p).all():
            raise ValueError("Non-finite prediction/outcome")
        g=len(campaigns)
        if task=="regression":
            abs_sum=np.bincount(index,weights=np.abs(y-p),minlength=g)
            n=np.bincount(index,minlength=g)
            numerator=weights@abs_sum;denominator=weights@n
            metric=np.divide(numerator,denominator,out=np.full(len(weights),np.nan),where=denominator>0)
        elif task=="classification":
            if not set(y).issubset({0,1}) or not set(p).issubset({0,1}):
                raise ValueError("Classification requires hard binary 0=D/1=R labels")
            pos=np.bincount(index,weights=y==1,minlength=g)
            neg=np.bincount(index,weights=y==0,minlength=g)
            tp=np.bincount(index,weights=(y==1)&(p==1),minlength=g)
            tn=np.bincount(index,weights=(y==0)&(p==0),minlength=g)
            wp=weights@pos;wn=weights@neg
            with np.errstate(divide="ignore",invalid="ignore"):
                metric=.5*((weights@tp)/wp+(weights@tn)/wn)
            metric[(wp==0)|(wn==0)]=np.nan
        else:
            raise ValueError(task)
        result.append(metric)
    if not result:
        raise ValueError("No repeat predictions")
    # Ordinary mean: a resample missing a class is undefined, not silently scored
    # using whichever repeat happened to return a finite estimate.
    return np.mean(result,axis=0)


def validate_long_predictions(predictions):
    required={"candidate","protocol","repeat","row_id","study_id","y_true","y_pred"}
    missing=required-set(predictions.columns)
    if missing:
        raise ValueError(f"Missing fields {sorted(missing)}")
    p=predictions.copy()
    p["protocol"]=p.protocol.astype(str).str.lower()
    if not set(p.protocol).issubset({"loso","random"}):
        raise ValueError(f"Unexpected protocols {p.protocol.unique()}")
    if p.duplicated(["candidate","protocol","repeat","row_id"]).any():
        raise ValueError("Duplicate long prediction key")
    per_row=p.groupby("row_id",dropna=False)
    if per_row.study_id.nunique().max()!=1 or per_row.y_true.nunique().max()!=1:
        raise ValueError("Outcome or campaign differs across candidates/protocols")
    base_ids=set(p.row_id)
    for key,sub in p.groupby(["candidate","protocol","repeat"],dropna=False):
        if set(sub.row_id)!=base_ids:
            raise ValueError(f"Incomplete prediction coverage for {key}")
    return p


def protocol_comparison(predictions, task="regression", dummy_candidate=None,
                        median_candidates=None, output_dir=None):
    """Paired random-vs-LOSO and dummy-adjusted gaps, shared campaign draws.

    Returns dict with candidate, median, point tables and resampling metadata.
    Only candidates with both protocols contribute; candidates with just LOSO
    (e.g. a learned wrapping rule) remain eligible for fixed comparisons.
    """
    p=validate_long_predictions(predictions)
    weights=CampaignWeights.make(p.study_id.astype(str))
    all_weights=np.vstack([weights.point_weights,weights.omitted_campaign_weights,weights.weights])
    n_head=1+len(weights.campaigns)
    candidates=[]; metric_map={}
    for candidate,sub in p.groupby("candidate",sort=True):
        if set(sub.protocol)!={"loso","random"}:
            continue
        metric_map[candidate]={}
        for protocol in ["loso","random"]:
            metric_map[candidate][protocol]=_metric_vectors(sub.loc[sub.protocol.eq(protocol)],all_weights,weights.campaigns,task)
        candidates.append(candidate)
    if not candidates:
        raise ValueError("No paired candidates")
    dummy_names=[c for c in candidates if "dummy" in c.lower()]
    if dummy_candidate is None and dummy_names:
        dummy_candidate=dummy_names[0]
    if dummy_candidate is not None and dummy_candidate not in metric_map:
        raise ValueError(f"Unknown dummy candidate {dummy_candidate}")
    signs=1 if task=="regression" else -1
    gaps={c:signs*(m["loso"]-m["random"]) for c,m in metric_map.items()}
    dummy_gap=gaps[dummy_candidate] if dummy_candidate is not None else None
    metric_name="MAE" if task=="regression" else "balanced_accuracy"
    rows=[];points=[]
    for c in candidates:
        gap=gaps[c]
        row={"candidate":c,"metric":metric_name,"contrast":"protocol_optimism",
             "sign_definition":"LOSO-minus-random" if task=="regression" else "random-minus-LOSO",
             "dummy_candidate":dummy_candidate, "random_repeats":p.loc[p.candidate.eq(c)&p.protocol.eq("random"),"repeat"].nunique(),
             **summarize_draws(gap[n_head:],weights,gap[0],gap[1:n_head])}
        row["LOSO_metric"]=float(metric_map[c]["loso"][0]);row["random_metric"]=float(metric_map[c]["random"][0])
        rows.append(row)
        points.append({"candidate":c,"metric":metric_name,"LOSO":row["LOSO_metric"],"random":row["random_metric"],"protocol_gap":gap[0]})
        if dummy_gap is not None:
            adj=gap-dummy_gap
            rows.append({"candidate":c,"metric":metric_name,"contrast":"protocol_optimism_minus_dummy_gap",
                "sign_definition":row["sign_definition"]+"; candidate gap minus dummy gap",
                "dummy_candidate":dummy_candidate,"random_repeats":row["random_repeats"],
                **summarize_draws(adj[n_head:],weights,adj[0],adj[1:n_head])})
    if median_candidates is None:
        fixed=[c for c in candidates if not any(t in c.lower() for t in ["dummy","rule","selected","selection","nested"])]
    else:
        fixed=list(median_candidates)
        if not set(fixed).issubset(gaps):
            raise ValueError("Unknown requested median candidate")
    median_rows=[]
    scopes={"non_dummy_fixed_candidates":fixed,
            "fixed_candidates_including_dummy":fixed+dummy_names}
    for scope,cs in scopes.items():
        cs=list(dict.fromkeys(cs))
        if not cs:
            continue
        med=np.median(np.vstack([gaps[c] for c in cs]),axis=0)
        median_rows.append({"scope":scope,"candidate_count":len(cs),"candidates":";".join(cs),
            "metric":metric_name,"contrast":"median_protocol_optimism",
            **summarize_draws(med[n_head:],weights,med[0],med[1:n_head])})
        if dummy_gap is not None:
            adjusted=med-dummy_gap
            median_rows.append({"scope":scope,"candidate_count":len(cs),"candidates":";".join(cs),
                "metric":metric_name,"contrast":"median_protocol_optimism_minus_dummy_gap",
                **summarize_draws(adjusted[n_head:],weights,adjusted[0],adjusted[1:n_head])})
    result={"candidates":pd.DataFrame(rows),"medians":pd.DataFrame(median_rows),
            "points":pd.DataFrame(points),"weights":weights,
            "metadata":{"task":task,"metric":metric_name,"dummy_candidate":dummy_candidate,
                "n_campaigns":len(weights.campaigns),"n_specimens":p.row_id.nunique(),
                "method":weights.method,"n_resampling_vectors":len(weights.weights),
                "resample_probability_sum":float(weights.probabilities.sum()),
                "seed":weights.seed,"scope":"fixed-prediction campaign composition, not refitting variability",
                "quantiles":[.025,.975],"point_metric":"pooled specimens; random metrics averaged over repeats",
                "interval_interpretation":"sensitivity interval; not calibrated with only eight campaigns"}}
    if output_dir:
        out=Path(output_dir);out.mkdir(parents=True,exist_ok=True)
        for k in ["candidates","medians","points"]:
            result[k].to_csv(out/f"protocol_{k}.csv",index=False)
        weights.save(out/"campaign_resampling_weights.csv")
        (out/"protocol_inference_metadata.json").write_text(json.dumps(result["metadata"],indent=2))
    return result


def paired_fixed_comparisons(predictions, task="regression", reference=None, output_dir=None):
    """All candidates versus reference, matching exact rows/studies/outcomes.

    One prediction per row and candidate.  Positive MAE difference means the
    candidate is worse; positive BA difference means the candidate is better.
    """
    p=predictions.copy()
    if "repeat" not in p:p["repeat"]=0
    if "protocol" not in p:p["protocol"]="loso"
    p=validate_long_predictions(p)
    if p.protocol.nunique()!=1 or p.repeat.nunique()!=1:
        raise ValueError("Fixed paired comparisons require one protocol/repeat")
    candidates=sorted(p.candidate.unique())
    if reference not in candidates:
        raise ValueError(f"Reference {reference} absent")
    weights=CampaignWeights.make(p.study_id.astype(str))
    all_weights=np.vstack([weights.point_weights,weights.omitted_campaign_weights,weights.weights])
    n_head=1+len(weights.campaigns)
    values={c:_metric_vectors(p.loc[p.candidate.eq(c)],all_weights,weights.campaigns,task) for c in candidates}
    rows=[]
    for c in candidates:
        diff=values[c]-values[reference]
        rows.append({"candidate":c,"reference":reference,"metric":"MAE" if task=="regression" else "balanced_accuracy",
            "candidate_point":values[c][0],"reference_point":values[reference][0],"contrast":"candidate-minus-reference",
            **summarize_draws(diff[n_head:],weights,diff[0],diff[1:n_head])})
    result=pd.DataFrame(rows)
    if output_dir:
        out=Path(output_dir);out.mkdir(parents=True,exist_ok=True)
        result.to_csv(out/"paired_fixed_comparisons.csv",index=False)
        weights.save(out/"campaign_resampling_weights.csv")
    return result


def provenance_comparison(raw, corrected, task="regression", output_dir=None):
    """Paired metric changes from raw to corrected inputs on identical IDs."""
    raw=validate_long_predictions(raw);corrected=validate_long_predictions(corrected)
    key=["candidate","protocol","repeat","row_id"]
    r=raw.set_index(key).sort_index();c=corrected.set_index(key).sort_index()
    if not r.index.equals(c.index):
        raise ValueError("Raw and corrected predictions do not cover the same keys")
    for col in ["study_id","y_true"]:
        if not np.array_equal(r[col].to_numpy(),c[col].to_numpy()):
            raise ValueError(f"Different {col} for raw/corrected")
    w=CampaignWeights.make(raw.study_id.astype(str))
    aw=np.vstack([w.point_weights,w.omitted_campaign_weights,w.weights]);n_head=1+len(w.campaigns)
    rows=[]
    for (candidate,protocol),sub in raw.groupby(["candidate","protocol"],sort=True):
        other=corrected.loc[corrected.candidate.eq(candidate)&corrected.protocol.eq(protocol)]
        original=_metric_vectors(sub,aw,w.campaigns,task)
        verified=_metric_vectors(other,aw,w.campaigns,task)
        difference=verified-original
        rows.append({"candidate":candidate,"protocol":protocol,"metric":"MAE" if task=="regression" else "balanced_accuracy",
            "raw_metric":original[0],"corrected_metric":verified[0],"contrast":"corrected-minus-raw",
            **summarize_draws(difference[n_head:],w,difference[0],difference[1:n_head])})
    result=pd.DataFrame(rows)
    ascending=task=="regression"
    result["raw_metric_rank"]=result.groupby("protocol").raw_metric.rank(method="min",ascending=ascending)
    result["corrected_metric_rank"]=result.groupby("protocol").corrected_metric.rank(method="min",ascending=ascending)
    result["rank_change"]=result.corrected_metric_rank-result.raw_metric_rank
    if output_dir:
        out=Path(output_dir);out.mkdir(parents=True,exist_ok=True)
        result.to_csv(out/"raw_corrected_paired_effect.csv",index=False)
        w.save(out/"campaign_resampling_weights.csv")
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--predictions",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    data=pd.read_csv(args.predictions)
    context=[c for c in ["scenario","data_version","task","target"] if c in data]
    if "task" not in data:raise ValueError("CLI requires task column")
    outputs=[]
    for key,sub in data.groupby(context,dropna=False,sort=True):
        if not isinstance(key,tuple):key=(key,)
        meta=dict(zip(context,key))
        task=meta["task"]
        if task not in {"regression","classification"}:raise ValueError(f"Task {task}")
        folder="__".join(str(v).replace("/","_") for v in key)
        result=protocol_comparison(sub,task=task,output_dir=args.out/folder)
        item={**meta,**result["metadata"],"output_folder":folder}
        outputs.append(item)
        print(json.dumps(item),flush=True)
    manifest={"input":str(args.predictions),"input_sha256":hashlib.sha256(args.predictions.read_bytes()).hexdigest(),"groups":outputs}
    (args.out/"inference_manifest.json").write_text(json.dumps(manifest,indent=2))


if __name__=="__main__":main()

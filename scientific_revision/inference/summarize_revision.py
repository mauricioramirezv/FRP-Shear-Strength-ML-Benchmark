#!/usr/bin/env python3
"""Create manuscript-facing uncertainty tables from completed model outputs."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from campaign_inference import (CampaignWeights, _metric_vectors, protocol_comparison,
    provenance_comparison, paired_fixed_comparisons, summarize_draws)


def add_mechanics(reg, mechanics):
    fields=["row_id","study_id","y_true","y_pred","candidate","protocol","repeat"]
    p=reg[fields].copy()
    additions=[]
    for model in ["ACI","fib14","ChenTeng","Alzate"]:
        m=mechanics[["row_id","study_id","Vf_kN",model]].rename(columns={"Vf_kN":"y_true",model:"y_pred"})
        m["candidate"]=model;m["protocol"]="LOSO";m["repeat"]=0
        additions.append(m[fields])
    return pd.concat([p]+additions,ignore_index=True)


def absolute_metric_intervals(pred, task, out):
    w=CampaignWeights.make(pred.study_id.astype(str))
    aw=np.vstack([w.point_weights,w.omitted_campaign_weights,w.weights]);head=1+len(w.campaigns)
    rows=[]
    for c,sub in pred.groupby("candidate",sort=True):
        m=_metric_vectors(sub,aw,w.campaigns,task)
        rows.append({"candidate":c,"metric":"MAE" if task=="regression" else "balanced_accuracy",
            **summarize_draws(m[head:],w,m[0],m[1:head])})
    results=pd.DataFrame(rows)
    Path(out).parent.mkdir(parents=True,exist_ok=True)
    results.to_csv(out,index=False)
    return results


def macro_campaign_mae(pred, reference, out):
    """Equal-campaign MAE; each campaign contributes one error mean."""
    w=CampaignWeights.make(pred.study_id.astype(str))
    aw=np.vstack([w.point_weights,w.omitted_campaign_weights,w.weights]);head=1+len(w.campaigns)
    means={}
    for candidate,sub in pred.groupby("candidate",sort=True):
        sub=sub.copy();sub["ae"]=np.abs(sub.y_true-sub.y_pred)
        by=sub.groupby("study_id").ae.mean().reindex(w.campaigns)
        if by.isna().any():raise ValueError(f"Missing campaign for {candidate}")
        means[candidate]=(aw@by.to_numpy())/aw.sum(axis=1)
    rows=[]
    for c,m in means.items():
        rows.append({"candidate":c,"metric":"macro_campaign_MAE","contrast":"absolute_metric",
            **summarize_draws(m[head:],w,m[0],m[1:head])})
        diff=m-means[reference]
        rows.append({"candidate":c,"metric":"macro_campaign_MAE","reference":reference,
            "contrast":"candidate-minus-reference",
            **summarize_draws(diff[head:],w,diff[0],diff[1:head])})
    result=pd.DataFrame(rows);result.to_csv(out,index=False)
    return result


def run_scenario(base, scenario, out):
    source=base/"outputs"/scenario
    if not (source/"run_manifest.json").exists():
        raise FileNotFoundError(f"Scenario {scenario} lacks completed run manifest")
    pred=pd.read_csv(source/"predictions.csv")
    summary=pd.read_csv(source/"metrics_summary.csv")
    full=[];medians=[]
    for (task,target),sub in pred.groupby(["task","target"],sort=True):
        if set(sub.protocol.str.lower()) != {"loso","random"}:
            continue
        result=protocol_comparison(sub,task=task,output_dir=out/scenario/f"{task}__{target}")
        for frame in [result["candidates"],result["medians"]]:
            frame.insert(0,"target",target);frame.insert(0,"task",task);frame.insert(0,"scenario",scenario)
        full.append(result["candidates"]);medians.append(result["medians"])
        # Independently computed campaign-sum point metrics must match the
        # model engine's specimen-level per-repeat metric calculation.
        metric="MAE" if task=="regression" else "BA"
        for _,r in result["points"].iterrows():
            for protocol,value in [("LOSO",r.LOSO),("random",r.random)]:
                ref=summary.loc[summary.task.eq(task)&summary.target.eq(target)&
                    summary.protocol.eq(protocol)&summary.candidate.eq(r.candidate),metric]
                assert len(ref)==1 and np.isclose(float(ref.iloc[0]),value,rtol=1e-11,atol=1e-11), (scenario,task,target,r.candidate,protocol,ref,value)
    if full:
        pd.concat(full,ignore_index=True).to_csv(out/f"{scenario}_protocol_candidates.csv",index=False)
        pd.concat(medians,ignore_index=True).to_csv(out/f"{scenario}_protocol_medians.csv",index=False)
    cls=pred.loc[pred.task.eq("classification")&pred.protocol.eq("LOSO")]
    if len(cls):
        clsout=out/scenario/"classification_comparisons";clsout.mkdir(parents=True,exist_ok=True)
        absolute_metric_intervals(cls,"classification",clsout/"LOSO_BA_intervals.csv")
        refs=[c for c in ["Logistic_small__small","Rule_training_only","Rule_fixed_exploratory","NestedSelection"] if c in set(cls.candidate)]
        for ref in refs:
            paired_fixed_comparisons(cls,task="classification",reference=ref,
                output_dir=clsout/f"versus_{ref}")
        if scenario=="verified53":
            # Evaluation-only omission is explicitly distinguished from the
            # separately refitted verified_without_S8 scenario.
            filtered=cls.loc[~cls.study_id.eq("S8")]
            absolute_metric_intervals(filtered,"classification",clsout/"evaluation_only_without_S8_BA.csv")
            paired_fixed_comparisons(filtered,task="classification",reference="Logistic_small__small",
                output_dir=clsout/"evaluation_only_without_S8_vs_small_logistic")
    if scenario=="verified53":
        mech=pd.read_csv(base/"mechanics/benchmarks.csv")
        for target in ["kN","dimensionless"]:
            reg=pred.loc[pred.task.eq("regression")&pred.target.eq(target)&pred.protocol.eq("LOSO")]
            if reg.empty:continue
            p=add_mechanics(reg,mech)
            dest=out/scenario/f"regression_{target}_mechanics";dest.mkdir(parents=True,exist_ok=True)
            absolute_metric_intervals(p,"regression",dest/"LOSO_MAE_intervals.csv")
            macro_campaign_mae(p,"ChenTeng",dest/"LOSO_macro_campaign_MAE_intervals.csv")
            for ref in ["ChenTeng","Alzate","RandomForest__X1","NestedSelection","Dummy__X1"]:
                paired_fixed_comparisons(p,task="regression",reference=ref,output_dir=dest/f"versus_{ref}")
            # Dimensionless error based on common physical scale, evaluated on
            # the SAME out-of-campaign predictions without refitting.
            scales=reg[["row_id","physical_scale"]].drop_duplicates()
            if scales.row_id.duplicated().any():raise ValueError("Physical scale differs across candidates")
            p_scaled=p.merge(scales,on="row_id",validate="many_to_one")
            p_scaled["y_true"]=p_scaled.y_true/p_scaled.physical_scale
            p_scaled["y_pred"]=p_scaled.y_pred/p_scaled.physical_scale
            absolute_metric_intervals(p_scaled,"regression",dest/"LOSO_dimensionless_MAE_intervals.csv")
            paired_fixed_comparisons(p_scaled,task="regression",reference="ChenTeng",output_dir=dest/"dimensionless_errors_vs_ChenTeng")
    if scenario=="hybrids_verified53":
        reference=pd.read_csv(base/"outputs/verified53/predictions.csv")
        reference=reference.loc[reference.task.eq("regression")&reference.target.eq("kN")&reference.protocol.eq("LOSO")]
        p=add_mechanics(reference,pd.read_csv(base/"mechanics/benchmarks.csv"))
        cols=["row_id","study_id","y_true","y_pred","candidate","protocol","repeat"]
        p=pd.concat([p,pred[cols]],ignore_index=True)
        dest=out/scenario/"all_hybrid_comparisons";dest.mkdir(parents=True,exist_ok=True)
        absolute_metric_intervals(p,"regression",dest/"LOSO_MAE_intervals.csv")
        macro_campaign_mae(p,"ChenTeng",dest/"LOSO_macro_campaign_MAE_intervals.csv")
        for ref in ["ChenTeng","Alzate","RandomForest__X1","NestedSelection","HybridNestedSelection"]:
            paired_fixed_comparisons(p,task="regression",reference=ref,output_dir=dest/f"versus_{ref}")
    return pred


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--scenarios",nargs="+",default=["verified53","raw53","verified_without_S8","broad331"])
    parser.add_argument("--out",type=Path,default=Path(__file__).resolve().parent/"model_inference")
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    predictions={}
    with threadpool_limits(limits=1):
        for scenario in args.scenarios:
            predictions[scenario]=run_scenario(args.root,scenario,args.out)
            print(f"Completed inference: {scenario}",flush=True)
    if {"verified53","raw53"}.issubset(predictions):
        all_effect=[]
        for (task,target),verified in predictions["verified53"].groupby(["task","target"]):
            raw=predictions["raw53"].loc[predictions["raw53"].task.eq(task)&predictions["raw53"].target.eq(target)]
            if raw.empty:continue
            table=provenance_comparison(raw,verified,task=task,
                output_dir=args.out/"raw_corrected"/f"{task}__{target}")
            table.insert(0,"target",target);table.insert(0,"task",task);all_effect.append(table)
        pd.concat(all_effect,ignore_index=True).to_csv(args.out/"raw_corrected_effect_all.csv",index=False)
        # Preserve the historical regression mean-rank rule for the raw/corrected
        # comparison; outer rankings remain descriptive and are never used to
        # choose a model for an outer test campaign.
        ranking_tables=[]
        for scenario in ["raw53","verified53"]:
            m=pd.read_csv(args.root/"outputs"/scenario/"metrics_summary.csv")
            m=m.loc[~m.candidate.str.contains("Nested|Rule",regex=True)].copy()
            for (task,target,protocol),sub in m.groupby(["task","target","protocol"]):
                sub=sub.copy()
                if task=="regression":
                    sub["rank_MAE"]=sub.MAE.rank(method="min")
                    sub["rank_RMSE"]=sub.RMSE.rank(method="min")
                    sub["rank_R2"]=sub.R2.rank(method="min",ascending=False)
                    sub["descriptive_rank_score"]=sub[["rank_MAE","rank_RMSE","rank_R2"]].mean(axis=1)
                    sub["ranking_rule"]="mean ranks of MAE, RMSE, -R2"
                else:
                    sub["descriptive_rank_score"]=sub.BA.rank(method="min",ascending=False)
                    sub["ranking_rule"]="balanced accuracy rank"
                sub["descriptive_rank"]=sub.descriptive_rank_score.rank(method="min")
                ranking_tables.append(sub)
        all_rankings=pd.concat(ranking_tables,ignore_index=True)
        all_rankings.to_csv(args.out/"raw_corrected_all_rankings.csv",index=False)
        keys=["task","target","protocol","candidate","ranking_rule"]
        raw_rank=all_rankings.loc[all_rankings.scenario.eq("raw53"),keys+["descriptive_rank","descriptive_rank_score"]]
        corrected_rank=all_rankings.loc[all_rankings.scenario.eq("verified53"),keys+["descriptive_rank","descriptive_rank_score"]]
        changes=raw_rank.merge(corrected_rank,on=keys,suffixes=("_raw","_corrected"),validate="one_to_one")
        changes["rank_change_corrected_minus_raw"]=changes.descriptive_rank_corrected-changes.descriptive_rank_raw
        changes.to_csv(args.out/"raw_corrected_rank_changes.csv",index=False)
    (args.out/"completed_scenarios.json").write_text(json.dumps({"scenarios":args.scenarios,
        "point_metrics_independently_checked_against_engine":True,
        "sampling_scope":"fixed predictions, campaign composition only",
        "evaluation_only_S8_omission_distinguished_from_full_refitting":True},indent=2))


if __name__=="__main__":main()

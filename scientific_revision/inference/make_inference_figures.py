#!/usr/bin/env python3
"""Exact-data interval plots for the new fixed-prediction campaign analysis."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE=Path(__file__).resolve().parent


def label(candidate):
    replacements={"RandomForest":"RF","GradientBoosting":"GB","ElasticNet":"Elastic net",
                  "Logistic_small__small":"Logistic (WC, angle)","__X2_fold":"–X2 within folds",
                  "__X1":"–X1","SVR_RBF":"SVR","SVM_RBF":"SVM","NestedSelection":"Nested selection"}
    for source,target in replacements.items():candidate=candidate.replace(source,target)
    return candidate


def draw_panel(ax, data, names, xlabel, title):
    data=data.set_index("candidate").loc[names]
    point=data.estimate.to_numpy()
    low=data.interval_low.to_numpy();high=data.interval_high.to_numpy()
    y=np.arange(len(data))
    ax.hlines(y,low,high,color="#4d687a",lw=1.5)
    ax.scatter(point,y,s=30,color="#1c4b68",zorder=3)
    ax.axvline(0,color="black",ls="--",lw=.8)
    ax.set_yticks(y,labels=[label(c) for c in names],fontsize=9)
    ax.invert_yaxis();ax.set_xlabel(xlabel);ax.set_title(title,fontsize=11)
    ax.grid(axis="x",alpha=.15)
    ax.spines[["top","right"]].set_visible(False)


def main():
    d=pd.read_csv(BASE/"model_inference/verified53_protocol_candidates.csv")
    out=BASE/"figures";out.mkdir(exist_ok=True)
    reg=d.loc[d.task.eq("regression")&d.target.eq("kN")]
    names=sorted(c for c in reg.candidate.unique() if c!="NestedSelection")
    fig,axs=plt.subplots(1,2,figsize=(13,8.8),layout="constrained")
    draw_panel(axs[0],reg.loc[reg.contrast.eq("protocol_optimism")],names,
               "MAE LOSO − MAE random (kN)","(a) Protocol difference")
    draw_panel(axs[1],reg.loc[reg.contrast.eq("protocol_optimism_minus_dummy_gap")],names,
               "Model difference − dummy difference (kN)","(b) Difference relative to dummy")
    fig.suptitle("Regression: paired campaign-composition intervals",fontsize=14)
    fig.savefig(out/"regression_protocol_intervals.png",dpi=250)
    fig.savefig(out/"regression_protocol_intervals.pdf");plt.close(fig)
    cls=d.loc[d.task.eq("classification")&d.contrast.eq("protocol_optimism")]
    names=sorted(c for c in cls.candidate.unique() if not any(t in c for t in ["Rule","Nested"]))
    fig,ax=plt.subplots(figsize=(8,6.8),layout="constrained")
    draw_panel(ax,cls,names,"Balanced accuracy random − LOSO",
               "Classification: paired campaign-composition intervals")
    fig.savefig(out/"classification_protocol_intervals.png",dpi=250)
    fig.savefig(out/"classification_protocol_intervals.pdf");plt.close(fig)
    pd.DataFrame({"figure":["regression_protocol_intervals","classification_protocol_intervals"],
        "source":["model_inference/verified53_protocol_candidates.csv"]*2,
        "interval":["2.5th–97.5th quantiles of exact, multinomial-weighted campaign bootstrap"]*2,
        "interpretation":["Fixed-prediction evaluation-set composition only; not calibrated confidence intervals with eight campaigns."]*2}).to_csv(out/"figure_provenance.csv",index=False)


if __name__=="__main__":main()

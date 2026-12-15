#!/usr/bin/env python3
"""Design-adjusted campaign ICC of mechanics log-ratio errors.

No pseudo-count is added to zero predictions. Each benchmark has its own
strictly-positive prediction subset, reported with IDs and campaign counts.
Unadjusted and adjusted REML models use exactly that same subset.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels
import statsmodels.formula.api as smf
from threadpoolctl import threadpool_limits


def anova_icc(y, groups):
    d=pd.DataFrame({"y":np.asarray(y),"g":np.asarray(groups)})
    s=d.groupby("g").y.agg(["count","mean"])
    n=len(d);g=len(s)
    if g<2 or n<=g:return np.nan
    grand=d.y.mean()
    msb=float((s["count"]*(s["mean"]-grand)**2).sum()/(g-1))
    joined=d.join(s["mean"],on="g")
    msw=float(((joined.y-joined["mean"])**2).sum()/(n-g))
    n0=float((n-(s["count"]**2).sum()/n)/(g-1))
    return (msb-msw)/(msb+(n0-1)*msw)


def fit_reml(d, formula):
    attempts=[];valid=[]
    for opt in ["lbfgs","bfgs","powell"]:
        info={"optimizer":opt,"formula":formula,"reml":True}
        try:
            model=smf.mixedlm(formula,d,groups=d.study_id,re_formula="1")
            rank=int(np.linalg.matrix_rank(model.exog))
            info.update({"fixed_design_rank":rank,"fixed_design_columns":model.exog.shape[1]})
            if rank<model.exog.shape[1]:
                raise ValueError("Fixed-effect design rank deficient")
            with warnings.catch_warnings(record=True) as ww:
                warnings.simplefilter("always")
                result=model.fit(reml=True,method=opt,maxiter=2000,disp=False)
            tau=float(result.cov_re.iloc[0,0]);sigma=float(result.scale)
            info.update({"converged":bool(result.converged),"log_likelihood":float(result.llf),
                         "campaign_variance":tau,"residual_variance":sigma,
                         "warnings":sorted(set(str(w.message) for w in ww))})
            if result.converged and np.isfinite(result.llf) and tau>=0 and sigma>0:
                valid.append((float(result.llf),result,info))
        except Exception as e:
            info.update({"converged":False,"error":repr(e)})
        attempts.append(info)
    if not valid:
        return None,None,attempts
    # Choose the largest finite restricted likelihood on the SAME fixed design.
    # This avoids retaining a spurious infinite boundary likelihood from lbfgs.
    valid.sort(key=lambda x:x[0],reverse=True)
    _,fit,info=valid[0]
    return fit,info,attempts


def run(data, benchmarks, models, out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    if not data.row_id.is_unique or not benchmarks.row_id.is_unique:
        raise ValueError("Duplicate row IDs")
    if set(data.row_id)!=set(benchmarks.row_id):
        raise ValueError("Data and mechanics IDs differ")
    d=data[["row_id","study_id","Vf_kN","WC","d_mm","a_d"]].merge(
        benchmarks[["row_id"]+models],on="row_id",validate="one_to_one")
    summaries=[];coefs=[];exclusions=[];residuals=[];all_attempts=[];counts=[]
    with threadpool_limits(limits=1):
        for model in models:
            good=np.isfinite(d.Vf_kN)&np.isfinite(d[model])&d.Vf_kN.gt(0)&d[model].gt(0)
            for _,r in d.loc[~good].iterrows():
                exclusions.append({"model":model,"row_id":r.row_id,"study_id":r.study_id,
                    "Vf_kN":r.Vf_kN,"prediction_kN":r[model],
                    "reason":"nonpositive_or_nonfinite_outcome_or_prediction"})
            v=d.loc[good].copy()
            v["log_error"]=np.log(v.Vf_kN/v[model])
            logd=np.log(v.d_mm)
            logd_mean=logd.mean();logd_sd=logd.std(ddof=0)
            ad_mean=v.a_d.mean();ad_sd=v.a_d.std(ddof=0)
            v["log_d_z"]=(logd-logd_mean)/logd_sd
            v["a_d_z"]=(v.a_d-ad_mean)/ad_sd
            for study,sub in d.groupby("study_id",sort=True):
                counts.append({"model":model,"study_id":study,"n_total":len(sub),
                    "n_used":int((good & d.study_id.eq(study)).sum()),
                    "n_excluded":int((~good & d.study_id.eq(study)).sum())})
            anova=anova_icc(v.log_error,v.study_id)
            estimates={}
            for specification,formula in [("unadjusted","log_error ~ 1"),
                    ("design_adjusted","log_error ~ C(WC) + log_d_z + a_d_z")]:
                fit,info,attempts=fit_reml(v,formula)
                all_attempts.extend({"model":model,"specification":specification,**a} for a in attempts)
                row={"model":model,"specification":specification,"n_used":len(v),
                    "n_campaigns_used":v.study_id.nunique(),"campaigns_used":";".join(sorted(v.study_id.unique())),
                    "n_excluded":int((~good).sum()),"formula":formula,"estimation":"REML",
                    "anova_unadjusted_ICC_same_subset":anova,
                    "log_d_centre":logd_mean,"log_d_scale":logd_sd,
                    "a_d_centre":ad_mean,"a_d_scale":ad_sd}
                if fit is None:
                    row.update({"status":"no_converged_finite_fit","ICC":np.nan})
                else:
                    tau=info["campaign_variance"];sigma=info["residual_variance"]
                    icc=tau/(tau+sigma)
                    estimates[specification]=icc
                    boundary=tau <= 1e-8*(tau+sigma)
                    row.update({"status":"converged_boundary" if boundary else "converged",
                        "campaign_variance":tau,"residual_variance":sigma,"ICC":icc,
                        "optimizer":info["optimizer"],"log_likelihood":info["log_likelihood"],
                        "fixed_design_rank":info["fixed_design_rank"],
                        "fixed_design_columns":info["fixed_design_columns"],
                        "fit_warnings":" | ".join(info["warnings"]),"boundary_fit":boundary})
                    for name,val in fit.fe_params.items():
                        coefs.append({"model":model,"specification":specification,"term":name,
                            "estimate":float(val),"model_based_SE_descriptive":float(fit.bse_fe[name]),
                            "notes":"No small-campaign calibrated coefficient p-values are claimed."})
                    fixed=np.asarray(fit.model.exog)@np.asarray(fit.fe_params)
                    try:
                        randoms={str(g):float(effect.iloc[0]) for g,effect in fit.random_effects.items()}
                    except Exception:
                        randoms={}
                    for i,(_,r) in enumerate(v.iterrows()):
                        residuals.append({"model":model,"specification":specification,
                            "row_id":r.row_id,"study_id":r.study_id,"observed_kN":r.Vf_kN,
                            "prediction_kN":r[model],"log_error":r.log_error,
                            "fixed_fitted_log_error":fixed[i],"fixed_adjusted_log_error":r.log_error-fixed[i],
                            "random_intercept_BLUP":randoms.get(str(r.study_id),np.nan)})
                summaries.append(row)
            if len(estimates)==2:
                for row in summaries[-2:]:
                    row["adjusted_minus_unadjusted_REML_ICC"]=estimates["design_adjusted"]-estimates["unadjusted"]
    pd.DataFrame(summaries).to_csv(out/"mixed_effects_ICC.csv",index=False)
    pd.DataFrame(coefs).to_csv(out/"mixed_effects_fixed_coefficients.csv",index=False)
    pd.DataFrame(exclusions,columns=["model","row_id","study_id","Vf_kN","prediction_kN","reason"]).to_csv(out/"mixed_effects_excluded_records.csv",index=False)
    pd.DataFrame(residuals).to_csv(out/"mixed_effects_log_errors.csv",index=False)
    pd.DataFrame(counts).to_csv(out/"mixed_effects_campaign_counts.csv",index=False)
    (out/"mixed_effects_optimizer_attempts.json").write_text(json.dumps(all_attempts,indent=2))
    return pd.DataFrame(summaries)


def main():
    base=Path(__file__).resolve().parent.parent
    parser=argparse.ArgumentParser()
    parser.add_argument("--data",type=Path,default=base/"data/verified_53.csv")
    parser.add_argument("--mechanics",type=Path,default=base/"mechanics/benchmarks.csv")
    parser.add_argument("--out",type=Path,default=Path(__file__).resolve().parent/"mixed_effects")
    parser.add_argument("--models",nargs="+",default=["ACI","fib14","ChenTeng","Alzate"])
    a=parser.parse_args()
    results=run(pd.read_csv(a.data),pd.read_csv(a.mechanics),a.models,a.out)
    metadata={"python":platform.python_version(),"statsmodels":statsmodels.__version__,
        "numpy":np.__version__,"pandas":pd.__version__,
        "data_sha256":hashlib.sha256(a.data.read_bytes()).hexdigest(),
        "mechanics_sha256":hashlib.sha256(a.mechanics.read_bytes()).hexdigest(),
        "outcome":"natural log of observed/predicted Vf, strictly positive predictions only",
        "fit":"campaign random intercept; REML; separate benchmark-specific positive subsets",
        "adjustment":"categorical WC, centred/scaled log(d), centred/scaled a/d",
        "limitations":["Only six independent campaigns remain for ACI after excluding zero predictions; eight remain for the other benchmarks.",
            "Design and campaign are strongly confounded; conditional ICC is descriptive, not causal.",
            "No pseudo-count added to zero mechanics predictions; their omission is explicitly recorded.",
            "Mechanics implementation/source checks are recorded separately by the mechanics audit."]}
    (a.out/"mixed_effects_manifest.json").write_text(json.dumps(metadata,indent=2))
    print(results[["model","specification","n_used","n_campaigns_used","ICC","status"]].to_string(index=False),flush=True)


if __name__=="__main__":main()

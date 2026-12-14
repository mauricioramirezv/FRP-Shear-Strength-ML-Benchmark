#!/usr/bin/env python3
"""Input-definition sensitivity: campaign eta-squared and adjusted log-error ICC.

Keep assumed cube factors explicitly labelled as assumed sensitivities. Reuse
the source-audit scenario files without overwriting the frozen data.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import pandas as pd
from run_mixed_effects import run
from features_x3 import derive_x3, X1, X3_DIMENSIONLESS

BASE=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(BASE/"mechanics"))
from mechanics_models import predictions

SCENARIOS=["frozen_as_reported","S8_cube_factor_75_ASSUMED",
    "S8_cube_factor_80_ASSUMED","S8_cube_factor_85_ASSUMED",
    "S5_source_sensitivity","S5_source_and_S8_factor80_ASSUMED",
    "FRP_1mm_equivalent_resultant_representation"]


def eta_squared(values,groups):
    d=pd.DataFrame({"v":pd.to_numeric(values,errors="coerce"),"g":groups}).dropna()
    grand=d.v.mean();total=float(((d.v-grand)**2).sum())
    if total<=0:return np.nan,len(d),d.g.nunique()
    stats=d.groupby("g").v.agg(["count","mean"])
    between=float((stats["count"]*(stats["mean"]-grand)**2).sum())
    return between/total,len(d),d.g.nunique()


def main():
    out=Path(__file__).resolve().parent/"harmonization"
    out.mkdir(parents=True,exist_ok=True)
    iccs=[];eta=[];files=[]
    archived=pd.read_csv(BASE/"mechanics/harmonization_mechanics_predictions.csv")
    for scenario in SCENARIOS:
        src=BASE/"mechanics"/f"{scenario}.csv"
        data=pd.read_csv(src);mech=predictions(data)
        files.append({"scenario":scenario,"data_file":str(src),"sha256":hashlib.sha256(src.read_bytes()).hexdigest(),
                      "assumed_cube_factor":"ASSUMED" in scenario})
        data=derive_x3(data)
        cols=list(dict.fromkeys([c for c in X1 if c!="WC"]+[c for c in X3_DIMENSIONLESS if c!="WC"]))
        data["FRP_axial_rigidity_rho_E_MPa"]=(data.rho_fv/100)*data.Ef_GPa*1000
        cols.append("FRP_axial_rigidity_rho_E_MPa")
        for c in cols:
            val,n,g=eta_squared(data[c],data.study_id)
            eta.append({"scenario":scenario,"quantity":c,"n":n,"campaign_count":g,"eta_squared_campaign":val,
                        "quantity_type":"input_descriptor","assumed_cube_factor":"ASSUMED" in scenario})
        for model in ["ACI","fib14","ChenTeng","Alzate"]:
            ref=archived.loc[archived.scenario.eq(scenario)&archived.model.eq(model)].set_index("row_id")
            got=mech.set_index("row_id")[model]
            if not np.allclose(got.loc[ref.index],ref.prediction_kN,rtol=1e-12,atol=1e-12):
                raise AssertionError(f"Scenario predictions do not match archived mechanics: {scenario} {model}")
            positive=mech[model].gt(0)&mech.Vf_kN.gt(0)
            e=np.log(mech.loc[positive,"Vf_kN"]/mech.loc[positive,model])
            val,n,g=eta_squared(e,mech.loc[positive,"study_id"])
            eta.append({"scenario":scenario,"quantity":model+"_signed_log_error","n":n,"campaign_count":g,
                "eta_squared_campaign":val,"quantity_type":"unadjusted_log_error","assumed_cube_factor":"ASSUMED" in scenario})
        result=run(data,mech,["ACI","fib14","ChenTeng","Alzate"],out/scenario)
        result.insert(0,"scenario",scenario);result["assumed_cube_factor"]="ASSUMED" in scenario
        iccs.append(result)
        print(f"Completed harmonization inference: {scenario}",flush=True)
    all_eta=pd.DataFrame(eta)
    original_eta=pd.read_csv(BASE/"mechanics/harmonization_between_campaign_eta_squared.csv")
    common=all_eta.merge(original_eta,on=["scenario","quantity"],suffixes=("_new","_mechanics"),validate="one_to_one")
    if not np.allclose(common.eta_squared_campaign_new,common.eta_squared_campaign_mechanics,
                       rtol=1e-11,atol=1e-11,equal_nan=True):
        raise AssertionError("Independent eta-squared reconstruction does not match mechanics audit")
    all_eta.to_csv(out/"input_and_log_error_eta_squared.csv",index=False)
    all_icc=pd.concat(iccs,ignore_index=True)
    all_icc.to_csv(out/"all_scenario_adjusted_ICC.csv",index=False)
    base=all_icc.loc[all_icc.scenario.eq("frozen_as_reported"),["model","specification","ICC"]].rename(columns={"ICC":"frozen_ICC"})
    delta=all_icc.merge(base,on=["model","specification"],validate="many_to_one")
    delta["ICC_change_from_frozen"]=delta.ICC-delta.frozen_ICC
    delta.to_csv(out/"ICC_change_from_frozen.csv",index=False)
    (out/"harmonization_inference_manifest.json").write_text(json.dumps({"sources":files,
        "mechanics_prediction_reconstruction_passed":True,"independent_eta_squared_checks":len(common),
        "eta_squared_note":"fraction of total specimen-level sum of squares explained by campaign; distinct from a random-effect ICC",
        "assumed_factor_note":"Scenarios containing ASSUMED are sensitivity analyses, not asserted measured cylinder strengths.",
        "model_note":"Random-intercept REML with WC, log(d), a/d; benchmark-specific positive-prediction subsets."},indent=2))


if __name__=="__main__":main()

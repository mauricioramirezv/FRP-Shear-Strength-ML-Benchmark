"""Paired audit effect for the four fixed mechanics implementations.

Same 53 row identifiers, same equations, unchanged outcomes. The historical raw
compilation is never altered. All ranks are descriptive within these four models.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from mechanics_models import predictions, metrics

HERE=Path(__file__).resolve().parent
MODELS=['ACI','fib14','ChenTeng','Alzate']

def main():
    raw=pd.read_csv(HERE.parent/'data/raw_matched_53.csv').set_index('row_id')
    verified=pd.read_csv(HERE.parent/'data/verified_53.csv').set_index('row_id')
    if raw.index.duplicated().any() or verified.index.duplicated().any():
        raise ValueError('Expected unique specimen IDs.')
    if set(raw.index)!=set(verified.index):raise ValueError('Matched cohorts differ.')
    raw=raw.loc[verified.index].reset_index();verified=verified.reset_index()
    if not np.array_equal(raw.Vf_kN,verified.Vf_kN):raise ValueError('Outcomes changed.')
    pr=predictions(raw);pv=predictions(verified)
    pr.to_csv(HERE/'benchmarks_raw_matched_53.csv',index=False)
    rows=[];paired=[]
    for model in MODELS:
        r=metrics(raw.Vf_kN,pr[model]);v=metrics(verified.Vf_kN,pv[model])
        rows.append(dict(model=model,raw_MAE_kN=r['MAE_kN'],verified_MAE_kN=v['MAE_kN'],
            delta_MAE_verified_minus_raw_kN=v['MAE_kN']-r['MAE_kN'],
            raw_RMSE_kN=r['RMSE_kN'],verified_RMSE_kN=v['RMSE_kN'],
            raw_R2_kN=r['R2_kN'],verified_R2_kN=v['R2_kN'],
            prediction_changed_count=int(np.sum(~np.isclose(pr[model],pv[model],rtol=0,atol=1e-10)))))
        for i in range(len(raw)):
            paired.append(dict(row_id=raw.row_id.iloc[i],study_id=raw.study_id.iloc[i],model=model,
                Vf_kN=raw.Vf_kN.iloc[i],raw_prediction_kN=pr[model].iloc[i],
                verified_prediction_kN=pv[model].iloc[i],
                delta_absolute_error_verified_minus_raw_kN=abs(pv[model].iloc[i]-raw.Vf_kN.iloc[i])-abs(pr[model].iloc[i]-raw.Vf_kN.iloc[i])))
    out=pd.DataFrame(rows)
    out['raw_rank']=out.raw_MAE_kN.rank(method='min').astype(int)
    out['verified_rank']=out.verified_MAE_kN.rank(method='min').astype(int)
    out['rank_change_verified_minus_raw']=out.verified_rank-out.raw_rank
    out.to_csv(HERE/'raw_vs_verified_mechanics_metrics.csv',index=False)
    pd.DataFrame(paired).to_csv(HERE/'raw_vs_verified_mechanics_paired.csv',index=False)
    print(out.to_string(index=False))

if __name__=='__main__':main()

#!/usr/bin/env python3
"""Independent inventory/selection/metric and median-residual hybrid audit."""
from pathlib import Path
import hashlib,json
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]


def main():
    folder=ROOT/'outputs/hybrids_verified53'
    data=pd.read_csv(ROOT/'data/verified_53.csv').set_index('row_id',drop=False)
    x=pd.read_csv(folder/'hybrid_inputs_and_factors.csv').set_index('row_id',drop=False)
    p=pd.read_csv(folder/'predictions.csv')
    s=pd.read_csv(folder/'selection.csv')
    t=pd.read_csv(folder/'tuning.csv')
    m=pd.read_csv(folder/'metrics_summary.csv').set_index('candidate')
    manifest=json.loads((folder/'run_manifest.json').read_text())
    assert manifest['data_sha256']==hashlib.sha256((ROOT/'data/verified_53.csv').read_bytes()).hexdigest()
    approaches=['effective_strain','ChenTeng','Alzate']
    names=['Ridge','ElasticNet','RandomForest','GradientBoosting']
    candidates={f'{a}__{n}__X3_dimensionless' for a in approaches for n in names}
    candidates|={f'{a}__Dummy__X3_dimensionless' for a in ['ChenTeng','Alzate']}
    assert len(candidates)==14 and set(p.candidate)==candidates|{'HybridNestedSelection'}
    assert len(p)==795 and not p.duplicated(['candidate','row_id']).any()
    assert len(list((folder/'folds').glob('*.done.json')))==8
    checked_controls=0
    for candidate,g in p.groupby('candidate'):
        assert len(g)==53 and set(g.row_id)==set(data.index)
        yy=g.y_true.to_numpy();pp=g.y_pred.to_numpy()
        assert np.isfinite(pp).all() and (pp>0).all()
        mm=m.loc[candidate]
        assert abs(float(np.mean(np.abs(pp-yy)))-mm.MAE)<1e-9
        assert abs(float(np.mean(np.abs(np.log(pp/yy))))-mm.MAE_logratio)<1e-12
    for fold,group in p.groupby('fold'):
        assert group.paper_ref.nunique()==1
        study=int(group.paper_ref.iloc[0]);training=x[x.paper_ref!=study]
        assert set(training.paper_ref).isdisjoint(group.paper_ref)
        chosen_scores=[]
        sf=s[s.fold==fold];tf=t[t.fold==fold]
        assert len(sf)==14 and set(sf.candidate)==candidates
        for _,r in sf.iterrows():
            approach,model,_=r.candidate.split('__')
            tt=tf[(tf.approach==approach)&(tf.model==model)]
            assert abs(r.inner_MAE_logratio-tt.inner_MAE_logratio.min())<1e-10
            rr=tt[tt.params==r.params]
            assert len(rr)==1 and abs(r.inner_MAE_logratio-rr.iloc[0].inner_MAE_logratio)<1e-10
            chosen_scores.append((r.inner_MAE_logratio,r.candidate))
            if model=='Dummy':
                offset=float(np.median(np.log(training.Vf_kN/training['factor_'+approach])))
                gp=group[group.candidate==r.candidate].set_index('row_id')
                expected=x.loc[gp.index,'factor_'+approach]*np.exp(offset)
                assert np.allclose(gp.y_pred,expected,rtol=1e-12,atol=1e-10)
                checked_controls+=len(gp)
        chosen=min(chosen_scores)[1]
        gn=group[group.candidate=='HybridNestedSelection'].set_index('row_id').sort_index()
        gc=group[group.candidate==chosen].set_index('row_id').sort_index()
        assert (gn.selected_candidate==chosen).all() and np.array_equal(gn.y_pred,gc.y_pred)
    report={'all_checks_passed':True,'n_new_named_candidates':14,'n_with_nested_selection':15,
            'n_predictions':795,'n_outer_campaigns':8,'n_median_residual_predictions_independently_recomputed':checked_controls,
            'input_sha256':manifest['data_sha256'],'predictions_sha256':hashlib.sha256((folder/'predictions.csv').read_bytes()).hexdigest(),
            'code_sha256':hashlib.sha256((ROOT/'engine/run_hybrids.py').read_bytes()).hexdigest(),
            'scope':'Checks complete new inventory, group holdouts, selected inner score, predictions and metrics; not recovery of unknown historical configurations.'}
    (ROOT/'data/audit/independent_hybrid_output_audit.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()

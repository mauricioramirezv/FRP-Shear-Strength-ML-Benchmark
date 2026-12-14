"""Complete new hybrid inventory: 12 regressors + 2 residual-median controls.

The historical inventory is not inferred. This revision enumerates all four
documented learner families crossed with three targets before fitting.
"""
import os
os.environ.setdefault('OMP_NUM_THREADS','1')
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import sys, argparse, json, hashlib, time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.model_selection import ParameterGrid
from joblib import Parallel, delayed
from threadpoolctl import threadpool_limits

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'engine'))
sys.path.insert(0,str(ROOT/'mechanics'))
sys.path.insert(0,str(ROOT/'inference'))
from run_models import REG_GRIDS, SEED, preprocess, fit_predict, outer_splits, inner_splits, metrics, scale_target
from mechanics_models import predictions as mechanics_predictions
from features_x3 import derive_x3, X3_DIMENSIONLESS

def prepare(df):
    x=derive_x3(df)
    for c in X3_DIMENSIONLESS:
        if c!='WC': x['x3_'+c]=x[c].to_numpy(float)
    pred=mechanics_predictions(x).set_index('row_id')
    x['factor_ChenTeng']=x.row_id.map(pred.ChenTeng)
    x['factor_Alzate']=x.row_id.map(pred.Alzate)
    beta=np.deg2rad(x.alpha_f_deg)
    x['factor_effective_strain']=(x.rho_fv/100*x.bw_mm*(x.Ef_GPa*1000)*0.9*x.d_mm*(np.sin(beta)+np.cos(beta))/1000)
    for c in ['factor_ChenTeng','factor_Alzate','factor_effective_strain']:
        assert np.isfinite(x[c]).all() and (x[c]>0).all()
    return x

def one_fold(x,repeat,fold,tr,te,folder,scenario):
    folder=Path(folder); marker=folder/f'fold_{fold}.done.json'
    if marker.exists(): return json.loads(marker.read_text())
    train=x.iloc[tr].reset_index(drop=True);test=x.iloc[te].reset_index(drop=True)
    assert not set(train.paper_ref)&set(test.paper_ref)
    splits=inner_splits(train,'regression','LOSO',SEED)
    outer=preprocess(train,test,'X3_dimensionless')
    inner=[preprocess(train.iloc[a],train.iloc[b],'X3_dimensionless') for a,b in splits]
    all_predictions={};selections=[];tuning=[];scores=[]
    for approach in ['effective_strain','ChenTeng','Alzate']:
        factor='factor_'+approach
        yt=np.log(train.Vf_kN.to_numpy(float)/train[factor].to_numpy(float))
        names=['Ridge','ElasticNet','RandomForest','GradientBoosting']+([] if approach=='effective_strain' else ['Dummy'])
        for name in names:
            best=None
            for params in ParameterGrid(REG_GRIDS[name]):
                pool=np.full(len(train),np.nan)
                for j,(a,b) in enumerate(splits): pool[b]=fit_predict('regression',name,params,inner[j],yt[a])[0]
                score=float(np.mean(np.abs(yt-pool)))
                tuning.append({'approach':approach,'model':name,'params':json.dumps(params,sort_keys=True),'inner_MAE_logratio':score,'fold':fold})
                if best is None or score<best[0]-1e-12: best=(score,params)
            log_pred=fit_predict('regression',name,best[1],outer,yt)[0]
            p=test[factor].to_numpy(float)*np.exp(log_pred)
            assert np.isfinite(p).all() and (p>0).all()
            candidate=f'{approach}__{name}__X3_dimensionless'
            all_predictions[candidate]=p;scores.append((best[0],candidate))
            selections.append({'candidate':candidate,'params':json.dumps(best[1],sort_keys=True),'inner_MAE_logratio':best[0],'fold':fold})
    chosen=min(scores)[1]
    all_predictions['HybridNestedSelection']=all_predictions[chosen].copy()
    rows=[]
    for candidate,pred in all_predictions.items():
        for j,pr in enumerate(pred):
            row=test.iloc[j]
            rows.append({'scenario':scenario,'task':'regression','target':'hybrid_log','protocol':'LOSO','repeat':0,'fold':fold,
                'candidate':candidate,'row_id':row.row_id,'study_id':row.study_id,'paper_ref':row.paper_ref,
                'y_true':row.Vf_kN,'y_pred':float(pr),'physical_scale':float(row.bw_mm*row.d_mm*row.fc_MPa/1000),
                'target_scale':1.,'WC':row.WC,'a_d':row.a_d,'selected_candidate':chosen if candidate=='HybridNestedSelection' else candidate})
    pd.DataFrame(rows).to_csv(folder/f'fold_{fold}.predictions.csv',index=False)
    pd.DataFrame(selections).to_csv(folder/f'fold_{fold}.selection.csv',index=False)
    pd.DataFrame(tuning).to_csv(folder/f'fold_{fold}.tuning.csv',index=False)
    info={'fold':fold,'n_train':len(train),'n_test':len(test),'selected':chosen,'candidate_count':14}
    marker.write_text(json.dumps(info));print(json.dumps(info),flush=True);return info

def main(args):
    out=ROOT/'outputs'/args.scenario;folds=out/'folds';folds.mkdir(parents=True,exist_ok=True)
    protocol={'inventory':'Ridge,ElasticNet,RandomForest,GradientBoosting x effective_strain/ChenTeng_logratio/Alzate_logratio; two median-residual controls',
        'n_candidates':14,'feature_set':'X3_dimensionless; all predictors are functions of pre-test inputs only',
        'tuning':'pooled inner mean absolute log ratio; all three targets have the same logprediction-error interpretation',
        'grids':{k:REG_GRIDS[k] for k in ['Ridge','ElasticNet','RandomForest','GradientBoosting','Dummy']},
        'validation':'8 outer LOSO, inner grouped5, all transformations training-only',
        'selection':'HybridNestedSelection chooses among 14 candidates inside each outer training fold; separate from direct-regression selection',
        'interpretation':'entire newly declared revision inventory, not reconstruction of the unknown historical number; no row selected for publication by its outer score'}
    (out/'hybrid_protocol.json').write_text(json.dumps(protocol,indent=2))
    df=pd.read_csv(args.data);x=prepare(df);x.to_csv(out/'hybrid_inputs_and_factors.csv',index=False)
    t=time.time()
    with threadpool_limits(limits=1):
        result=Parallel(n_jobs=args.jobs)(delayed(one_fold)(x,r,f,tr,te,folds,args.scenario) for r,f,tr,te in outer_splits(x,'regression','LOSO'))
    for kind in ['predictions','selection','tuning']:
        d=pd.concat([pd.read_csv(p) for p in sorted(folds.glob('*.'+kind+'.csv'))],ignore_index=True)
        d.to_csv(out/(kind+'.csv'),index=False)
    d=pd.read_csv(out/'predictions.csv')
    assert len(d)==53*15 and not d.duplicated(['candidate','row_id']).any()
    summary=[]
    for candidate,g in d.groupby('candidate'):
        m=metrics(g);m['MAE_logratio']=float(np.mean(np.abs(np.log(g.y_pred/g.y_true))))
        summary.append({'candidate':candidate,**m})
    pd.DataFrame(summary).to_csv(out/'metrics_summary.csv',index=False)
    (out/'run_manifest.json').write_text(json.dumps({'data_sha256':hashlib.sha256(Path(args.data).read_bytes()).hexdigest(),'n':len(df),
        'n_predictions':len(d),'elapsed_seconds':time.time()-t,'outer_folds':result},indent=2))
    print('COMPLETED hybrid inventory',len(summary),'rows including nested selection',flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--data',required=True);ap.add_argument('--scenario',default='hybrids_verified53');ap.add_argument('--jobs',type=int,default=4)
    main(ap.parse_args())

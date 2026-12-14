"""Unified, auditable reviewer-requested reanalysis. No source workbook is mutated.

All choices below are fixed before execution. Every fitted transformation uses
only the applicable training split. Model-family selection uses inner scores.
"""
from __future__ import annotations
import os
os.environ.setdefault('OMP_NUM_THREADS', '1')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('MKL_NUM_THREADS', '1')
import argparse, hashlib, itertools, json, time, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from threadpoolctl import threadpool_limits
from sklearn.model_selection import GroupKFold, RepeatedKFold, RepeatedStratifiedKFold, KFold, StratifiedKFold, ParameterGrid
from sklearn.linear_model import LinearRegression, Ridge, Lasso, ElasticNet, LogisticRegression
from sklearn.dummy import DummyRegressor, DummyClassifier
from sklearn.svm import SVR, SVC
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.neighbors import KNeighborsClassifier
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor, RandomForestClassifier
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score, balanced_accuracy_score, f1_score, matthews_corrcoef
from xgboost import XGBRegressor, XGBClassifier

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261001
NUMERIC = ['bw_mm','d_mm','df_mm','a_d','fc_MPa','fsy_MPa','rho_s','fvy_MPa','rho_sv','tf_mm','wf_mm','sf_mm','ffu_MPa','Ef_GPa','rho_fv','alpha_f_deg']
X1 = NUMERIC + ['WC']
PRIORITY = ['bw_mm','df_mm','a_d','fc_MPa','rho_fv','Ef_GPa','alpha_f_deg','rho_sv','fvy_MPa','rho_s','fsy_MPa','ffu_MPa','d_mm','tf_mm','wf_mm','sf_mm']
REG_GRIDS = {
    'Dummy': {}, 'Linear': {}, 'Ridge': {'alpha':[0.1,1.,10.,100.]},
    'Lasso': {'alpha':[0.001,0.01,0.1,1.]},
    'ElasticNet': {'alpha':[0.001,0.01,0.1], 'l1_ratio':[0.2,0.5,0.8]},
    'SVR_RBF': {'C':[1.,10.,100.], 'epsilon':[0.01,0.1], 'gamma':['scale',0.1]},
    'RandomForest': {'max_depth':[None,3], 'min_samples_leaf':[1,2,4]},
    'GradientBoosting': {'max_depth':[1,2], 'learning_rate':[0.03,0.1], 'min_samples_leaf':[1,3]},
    'XGBoost': {'max_depth':[2,3], 'learning_rate':[0.03,0.1], 'subsample':[0.8,1.]}
}
CLS_GRIDS = {
    'Dummy': {}, 'LDA': {'shrinkage':['auto',0.1,0.5]},
    'SVM_RBF': {'C':[0.5,1.,5.], 'gamma':['scale',0.1]},
    'KNN': {'n_neighbors':[3,5,7], 'weights':['uniform','distance']},
    'RandomForest': {'max_depth':[None,3], 'min_samples_leaf':[1,2,4]},
    'XGBoost': {'max_depth':[2,3], 'learning_rate':[0.03,0.1], 'subsample':[0.8,1.]},
    'Logistic_small': {'C':[0.1,1.,10.]}
}

def write_protocol():
    protocol = {
        'seed':SEED, 'release':'SCI-R1-unified-2026-12-14',
        'regression_grids':REG_GRIDS,'classification_grids':CLS_GRIDS,
        'trees':{'RandomForest':200,'GradientBoosting':100,'XGBoost':200},
        'RF_max_features_regression':0.7,'RF_max_features_classification':'sqrt',
        'xgboost_colsample_bytree':1.0,
        'regression_target_standardization':'mean and population SD of each training split, all algorithms; reversed before scoring',
        'dimensionless_target':'1000*Vf_kN/(bw_mm*d_mm*fc_MPa); denominator in N, so ratio is dimensionless',
        'target_tuning':'pooled inner MAE in the target space being trained; outer predictions also reconstructed in kN',
        'classification_tuning':'balanced accuracy from pooled inner validation predictions; one-class training uses a constant training-class prediction',
        'regression_candidates':'9 algorithms x (X1,X2_fold), including two identical dummy references; 18 named candidates',
        'classification_candidates':'6 algorithms x (X1,X2_fold), plus Logistic_small(WC,alpha_f_deg); 13 candidates',
        'categorical_encoding':'predefined physical vocabulary S/U/C, S reference; numeric imputation/scaling fitted within each training split',
        'X2_fold':{'correlation_threshold':0.90,'VIF_threshold':10.0,'priority':PRIORITY,'selection_uses_y':False,
            'algorithm':'drop training constants; greedy absolute-Pearson pruning in fixed physical priority; iterative largest VIF deletion with deterministic priority tie-break; retain WC'},
        'outer_LOSO':'each paper_ref withheld once',
        'outer_random':'RepeatedKFold or RepeatedStratifiedKFold, 5 folds x 5 repeats',
        'inner_LOSO':'GroupKFold(min(5,number of training campaigns))',
        'inner_random':'4-fold KFold or StratifiedKFold, training-only; splits frozen for all candidates',
        'selection':'per outer fold, choose candidate with best pooled inner score; no outer outcomes used',
        'wrapping_rule':'enumerate the 8 binary mappings of S/U/C, maximize training BA; ties prefer fewer rupture categories, then lexicographic mapping; separately retain historical fixed rule as exploratory',
        'scope':'new uniformly implemented reanalysis with compact fully enumerated grids, not a replication of historical exhaustive grids; no grid is changed after seeing outcomes'
    }
    p=ROOT/'protocol'/'analysis_protocol.json'
    body=json.dumps(protocol,indent=2)
    if p.exists() and p.read_text()!=body:
        raise RuntimeError('Protocol differs from frozen protocol; create a documented revision instead of silent replacement.')
    p.write_text(body)
    return hashlib.sha256(body.encode()).hexdigest()

def vif_values(frame):
    a=np.asarray(frame,float)
    a=(a-a.mean(0))/np.where(a.std(0)>1e-15,a.std(0),1.)
    result=[]
    for j in range(a.shape[1]):
        others=np.delete(a,j,axis=1)
        if others.shape[1]==0: result.append(1.); continue
        fitted=others@np.linalg.lstsq(others,a[:,j],rcond=None)[0]
        remaining=np.sum((a[:,j]-fitted)**2)/max(np.sum(a[:,j]**2),1e-30)
        result.append(1/max(remaining,1e-14))
    return np.asarray(result)

def select_features(train, feature_set):
    if feature_set=='small': return ['alpha_f_deg']
    if feature_set=='X1': return list(NUMERIC)
    if feature_set.startswith('X3'): return [c for c in train.columns if c.startswith('x3_')]
    if feature_set!='X2_fold': raise ValueError(feature_set)
    a=train[PRIORITY].astype(float)
    a=a.fillna(a.median()).fillna(0.)
    selected=[]
    for c in PRIORITY:
        if a[c].std(ddof=0)<=1e-12*max(1.,abs(a[c].mean())): continue
        if any(abs(np.corrcoef(a[c],a[k])[0,1])>0.90 for k in selected): continue
        selected.append(c)
    while len(selected)>1:
        vals=vif_values(a[selected])
        if vals.max()<=10.: break
        candidates=np.flatnonzero(np.isclose(vals,vals.max(),rtol=1e-8))
        j=max(candidates,key=lambda k:PRIORITY.index(selected[k]))
        selected.pop(int(j))
    if not selected: raise ValueError('No nonconstant numeric features in training fold')
    return selected

def preprocess(train,test,feature_set):
    cols=select_features(train,feature_set)
    a=train[cols].to_numpy(float); b=test[cols].to_numpy(float)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',RuntimeWarning); med=np.nanmedian(a,axis=0)
    med=np.nan_to_num(med,nan=0.)
    a=np.where(np.isnan(a),med,a); b=np.where(np.isnan(b),med,b)
    avg=a.mean(0); sd=a.std(0); sd=np.where(sd>1e-12,sd,1.)
    ca=np.column_stack([train.WC.eq(c).to_numpy(float) for c in ['U','C']])
    cb=np.column_stack([test.WC.eq(c).to_numpy(float) for c in ['U','C']])
    return {'raw_train':np.column_stack([a,ca]),'raw_test':np.column_stack([b,cb]),
            'scaled_train':np.column_stack([(a-avg)/sd,ca]),'scaled_test':np.column_stack([(b-avg)/sd,cb]),
            'features':cols+['WC_U','WC_C'],'mean':avg.tolist(),'sd':sd.tolist(),'median':med.tolist()}

def make_model(task,name,params,y):
    if task=='regression':
        models={
            'Dummy':lambda:DummyRegressor(strategy='median'),
            'Linear':lambda:LinearRegression(),
            'Ridge':lambda:Ridge(**params),
            'Lasso':lambda:Lasso(**params,max_iter=50000,random_state=SEED),
            'ElasticNet':lambda:ElasticNet(**params,max_iter=50000,random_state=SEED),
            'SVR_RBF':lambda:SVR(kernel='rbf',**params),
            'RandomForest':lambda:RandomForestRegressor(n_estimators=200,max_features=0.7,random_state=SEED,n_jobs=1,**params),
            'GradientBoosting':lambda:GradientBoostingRegressor(n_estimators=100,random_state=SEED,**params),
            'XGBoost':lambda:XGBRegressor(n_estimators=200,objective='reg:squarederror',colsample_bytree=1.,random_state=SEED,n_jobs=1,verbosity=0,**params)
        }
    else:
        if len(np.unique(y))<2: return DummyClassifier(strategy='most_frequent')
        models={
            'Dummy':lambda:DummyClassifier(strategy='prior'),
            'Logistic_small':lambda:LogisticRegression(max_iter=5000,solver='liblinear',class_weight='balanced',random_state=SEED,**params),
            'LDA':lambda:LinearDiscriminantAnalysis(solver='lsqr',**params),
            'SVM_RBF':lambda:SVC(kernel='rbf',class_weight='balanced',random_state=SEED,**params),
            'KNN':lambda:KNeighborsClassifier(**{**params,'n_neighbors':min(params['n_neighbors'],len(y))}),
            'RandomForest':lambda:RandomForestClassifier(n_estimators=200,class_weight='balanced',random_state=SEED,n_jobs=1,**params),
            'XGBoost':lambda:XGBClassifier(n_estimators=200,objective='binary:logistic',eval_metric='logloss',colsample_bytree=1.,
                scale_pos_weight=float(np.sum(y==0)/np.sum(y==1)),random_state=SEED,n_jobs=1,verbosity=0,**params)
        }
    return models[name]()

def fit_predict(task,name,params,prep,y):
    kind='raw' if name in ['RandomForest','GradientBoosting','XGBoost','Dummy'] else 'scaled'
    a,b=prep[kind+'_train'],prep[kind+'_test']
    if task=='regression':
        ym=float(np.mean(y)); ys=float(np.std(y)); ys=ys if ys>1e-15 else 1.
        yy=(y-ym)/ys
    else: ym=0.;ys=1.;yy=y
    estimator=make_model(task,name,params,yy)
    with warnings.catch_warnings(record=True) as ws:
        warnings.simplefilter('always')
        estimator.fit(a,yy)
        pred=np.asarray(estimator.predict(b),float)*ys+ym
    if not np.isfinite(pred).all(): raise ValueError(f'Nonfinite prediction {task}/{name}/{params}')
    return pred, sorted({type(w.message).__name__ for w in ws})

def scale_target(frame,target):
    if target=='kN': return np.ones(len(frame))
    if target=='dimensionless':
        denominator=frame.bw_mm.to_numpy(float)*frame.d_mm.to_numpy(float)*frame.fc_MPa.to_numpy(float)/1000.
        if not (denominator>0).all(): raise ValueError('Dimensionless denominator must be positive')
        return denominator
    raise ValueError(target)

def outer_splits(df,task,protocol):
    y=(df.FM=='R').to_numpy(int)
    if protocol=='LOSO':
        for fold,g in enumerate(sorted(df.paper_ref.unique())):
            te=np.flatnonzero(df.paper_ref.to_numpy()==g); tr=np.flatnonzero(df.paper_ref.to_numpy()!=g)
            yield 0,fold,tr,te
    else:
        splitter=(RepeatedKFold(n_splits=5,n_repeats=5,random_state=SEED) if task=='regression' else RepeatedStratifiedKFold(n_splits=5,n_repeats=5,random_state=SEED))
        for j,(tr,te) in enumerate(splitter.split(df,y)): yield j//5,j%5,tr,te

def inner_splits(frame,task,protocol,seed):
    if protocol=='LOSO':
        splitter=GroupKFold(n_splits=min(5,frame.paper_ref.nunique()))
        return list(splitter.split(frame,groups=frame.paper_ref))
    if task=='classification':
        y=(frame.FM=='R').to_numpy(int)
        counts=np.bincount(y,minlength=2); smallest=int(counts.min())
        if smallest>=2:
            return list(StratifiedKFold(n_splits=min(4,smallest),shuffle=True,random_state=seed).split(frame,y))
    return list(KFold(n_splits=4,shuffle=True,random_state=seed).split(frame))

def cls_metrics(y,p):
    two=len(np.unique(y))==2
    return {'BA':float(balanced_accuracy_score(y,p)) if two else np.nan,
            'macro_F1':float(f1_score(y,p,labels=[0,1],average='macro',zero_division=0)),
            'MCC':float(matthews_corrcoef(y,p)) if two else np.nan,'accuracy':float(np.mean(y==p)),
            'n':len(y),'n_rupture':int(np.sum(y==1))}

def metrics(frame):
    y=frame.y_true.to_numpy(float); p=frame.y_pred.to_numpy(float)
    if frame.task.iloc[0]=='classification': return cls_metrics(y,p)
    scale=frame.target_scale.to_numpy(float)
    den=np.abs(y)+np.abs(p)
    ae=np.abs(y-p)
    return {'MAE':float(ae.mean()),'RMSE':float(np.sqrt(mean_squared_error(y,p))),
            'R2':float(r2_score(y,p)) if len(y)>1 else np.nan,
            'MAE_dimensionless':float(np.mean(ae/frame.physical_scale.to_numpy(float))),
            'sMAPE_pct':float(np.mean(np.divide(2*ae,den,out=np.zeros_like(ae),where=den>0))*100),
            'macro_campaign_MAE':float(pd.DataFrame({'a':ae,'g':frame.study_id.to_numpy()}).groupby('g').a.mean().mean()),
            'target_space_MAE':float(np.mean(ae/scale)), 'n':len(y),'n_nonpositive_predictions':int(np.sum(p<=0))}

def fit_outer(df,scenario,task,target,protocol,repeat,fold,tr,te,outdir,models=None):
    outdir=Path(outdir)
    key=f'{task}_{target}_{protocol}_r{repeat}_f{fold}'
    marker=outdir/(key+'.done.json')
    if marker.exists(): return {'key':key,'resumed':True}
    train=df.iloc[tr].reset_index(drop=True); test=df.iloc[te].reset_index(drop=True)
    assert not set(train.row_id)&set(test.row_id)
    if protocol=='LOSO': assert not set(train.paper_ref)&set(test.paper_ref)
    inners=inner_splits(train,task,protocol,SEED+repeat*10+fold)
    grids=REG_GRIDS if task=='regression' else CLS_GRIDS
    if models: grids={k:v for k,v in grids.items() if k in models}
    candidates=[(fs,name) for fs in ['X1','X2_fold'] for name in grids if name!='Logistic_small']
    if task=='classification' and 'Logistic_small' in grids: candidates.append(('small','Logistic_small'))
    yt=(train.Vf_kN.to_numpy(float)/scale_target(train,target) if task=='regression' else (train.FM=='R').to_numpy(int))
    rows=[]; selections=[]; tuning=[]; audits=[]; candidate_scores=[]; candidate_predictions={}
    prep_cache={}
    for fs in sorted({fs for fs,_ in candidates}):
        outer=preprocess(train,test,fs)
        inn=[]
        for i,(itr,ite) in enumerate(inners):
            if protocol=='LOSO': assert not set(train.iloc[itr].paper_ref)&set(train.iloc[ite].paper_ref)
            d=preprocess(train.iloc[itr],train.iloc[ite],fs);inn.append(d)
            audits.append({'level':'inner','inner_fold':i,'feature_set':fs,'features':json.dumps(d['features']),
                'train_ids':json.dumps(train.iloc[itr].row_id.tolist()),'test_ids':json.dumps(train.iloc[ite].row_id.tolist()),
                'mean':json.dumps(d['mean']),'sd':json.dumps(d['sd'])})
        prep_cache[fs]=(outer,inn)
        audits.append({'level':'outer','inner_fold':-1,'feature_set':fs,'features':json.dumps(outer['features']),
                'train_ids':json.dumps(train.row_id.tolist()),'test_ids':json.dumps(test.row_id.tolist()),
                'mean':json.dumps(outer['mean']),'sd':json.dumps(outer['sd'])})
    for fs,name in candidates:
        outer,inn=prep_cache[fs]
        best=None
        for idx,params in enumerate(ParameterGrid(grids[name])):
            pool=np.full(len(train),np.nan);warns=set()
            for i,(itr,ite) in enumerate(inners):
                p,ws=fit_predict(task,name,params,inn[i],yt[itr]);pool[ite]=p;warns.update(ws)
            assert np.isfinite(pool).all()
            score=float(mean_absolute_error(yt,pool)) if task=='regression' else float(balanced_accuracy_score(yt,pool))
            loss=score if task=='regression' else -score
            record={'feature_set':fs,'model':name,'params':json.dumps(params,sort_keys=True),'inner_score':score,'warnings':';'.join(sorted(warns))}
            tuning.append(record)
            if best is None or loss<best[0]-1e-12: best=(loss,params,score,pool.copy(),record)
        pred,ws=fit_predict(task,name,best[1],outer,yt)
        if task=='regression': pred=pred*scale_target(test,target)
        candidate=f'{name}__{fs}'
        candidate_predictions[candidate]=pred
        candidate_scores.append((best[0],candidate,best[2]))
        selections.append({'candidate':candidate,'params':json.dumps(best[1],sort_keys=True),'inner_score':best[2],
            'features':json.dumps(outer['features']),'outer_fit_warnings':';'.join(ws)})
    selected=min(candidate_scores,key=lambda s:(s[0],s[1]))
    candidate_predictions['NestedSelection']=candidate_predictions[selected[1]].copy()
    selections.append({'candidate':'NestedSelection','params':selected[1],'inner_score':selected[2], 'features':'see selected candidate'})
    if task=='classification':
        # The fixed rule is explicitly retrospective; the trained rule sees training labels only.
        candidate_predictions['Rule_fixed_exploratory']=(test.WC=='C').to_numpy(int)
        maps=[]
        for rule in itertools.product([0,1],repeat=3):
            mapping=dict(zip(['S','U','C'],rule)); p=train.WC.map(mapping).to_numpy(int)
            maps.append((-float(balanced_accuracy_score(yt,p)),sum(rule),rule,mapping))
        mapping=min(maps,key=lambda z:(z[0],z[1],z[2]))[3]
        candidate_predictions['Rule_training_only']=test.WC.map(mapping).to_numpy(int)
        selections.append({'candidate':'Rule_training_only','params':json.dumps(mapping),'inner_score':np.nan,'features':'WC; fit on outer training only'})
    physical=scale_target(test,'dimensionless')
    for candidate,pred in candidate_predictions.items():
        for j,pr in enumerate(pred):
            row=test.iloc[j]
            rows.append({'scenario':scenario,'task':task,'target':target,'protocol':protocol,'repeat':repeat,'fold':fold,
                'candidate':candidate,'row_id':row.row_id,'study_id':row.study_id,'paper_ref':row.paper_ref,
                'y_true':float(row.Vf_kN) if task=='regression' else int(row.FM=='R'),'y_pred':float(pr),
                'target_scale':float(scale_target(test,target)[j]) if task=='regression' else 1.,
                'physical_scale':float(physical[j]),'WC':row.WC,'a_d':float(row.a_d),
                'selected_candidate':selected[1] if candidate=='NestedSelection' else candidate})
    meta={'scenario':scenario,'task':task,'target':target,'protocol':protocol,'repeat':repeat,'fold':fold}
    for collection in [selections,tuning,audits]:
        for record in collection: record.update(meta)
    pd.DataFrame(rows).to_csv(outdir/(key+'.predictions.csv'),index=False)
    pd.DataFrame(selections).to_csv(outdir/(key+'.selection.csv'),index=False)
    pd.DataFrame(tuning).to_csv(outdir/(key+'.tuning.csv'),index=False)
    pd.DataFrame(audits).to_csv(outdir/(key+'.preprocessing.csv'),index=False)
    result={'key':key,'n_train':len(train),'n_test':len(test),'n_candidates':len(candidates),'selected':selected[1]}
    marker.write_text(json.dumps(result))
    print(json.dumps(result),flush=True)
    return result

def combine(outdir):
    outdir=Path(outdir)
    combined={}
    for kind in ['predictions','selection','tuning','preprocessing']:
        files=sorted((outdir/'folds').glob('*.'+kind+'.csv'))
        if files:
            d=pd.concat([pd.read_csv(p) for p in files],ignore_index=True)
            d.to_csv(outdir/(kind+'.csv'),index=False);combined[kind]=d
    if 'predictions' not in combined: return
    d=combined['predictions']; keys=['scenario','task','target','protocol','repeat','candidate']
    assert not d.duplicated(keys+['row_id']).any()
    met=[]
    for key,g in d.groupby(keys): met.append(dict(zip(keys,key))|metrics(g))
    summary=pd.DataFrame(met);summary.to_csv(outdir/'metrics_by_repeat.csv',index=False)
    k2=[k for k in keys if k!='repeat']
    summary.groupby(k2,dropna=False).mean(numeric_only=True).reset_index().drop(columns=['repeat']).to_csv(outdir/'metrics_summary.csv',index=False)
    bystudy=[]
    for key,g in d[d.protocol=='LOSO'].groupby(k2+['study_id']): bystudy.append(dict(zip(k2+['study_id'],key))|metrics(g))
    pd.DataFrame(bystudy).to_csv(outdir/'metrics_by_study.csv',index=False)
    subset=[]
    for key,g in d[(d.protocol=='LOSO')&(d.a_d>=2)].groupby(k2): subset.append(dict(zip(k2,key))|metrics(g))
    pd.DataFrame(subset).to_csv(outdir/'metrics_a_d_ge_2.csv',index=False)

def run(args):
    h=write_protocol()
    df=pd.read_csv(args.data)
    if not df.row_id.is_unique: raise ValueError('Duplicate row_id')
    if set(df.FM)-{'D','R'}: raise ValueError('Failure labels outside D/R')
    if set(df.WC)-{'S','U','C'}: raise ValueError('Wrapping labels outside S/U/C')
    if not np.isfinite(df[X1[:-1]].to_numpy(float)).all(): raise ValueError('Incomplete numeric inputs')
    if not (df.Vf_kN>0).all(): raise ValueError('Response must be positive')
    out=ROOT/'outputs'/args.scenario;folds=out/'folds';folds.mkdir(parents=True,exist_ok=True)
    tasks=args.tasks.split(',');targets=args.targets.split(',');protocols=args.protocols.split(',')
    jobs=[]
    for task in tasks:
        for target in (targets if task=='regression' else ['class']):
            for protocol in protocols:
                for repeat,fold,tr,te in outer_splits(df,task,protocol):
                    jobs.append((task,target,protocol,repeat,fold,tr,te))
    if args.limit: jobs=jobs[:args.limit]
    t=time.time()
    models=args.models.split(',') if args.models else None
    with threadpool_limits(limits=1):
        result=Parallel(n_jobs=args.jobs,backend='loky')(delayed(fit_outer)(df,args.scenario,*j,folds,models) for j in jobs)
    combine(out)
    meta={'scenario':args.scenario,'data_file':str(Path(args.data).resolve()),'data_sha256':hashlib.sha256(Path(args.data).read_bytes()).hexdigest(),
          'protocol_sha256':h,'n':len(df),'n_campaigns':df.paper_ref.nunique(),'outer_tasks':len(jobs),'elapsed_seconds':time.time()-t,'arguments':vars(args)}
    (out/'run_manifest.json').write_text(json.dumps(meta,indent=2))
    print('COMPLETED '+json.dumps(meta),flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--data',required=True);ap.add_argument('--scenario',required=True)
    ap.add_argument('--tasks',default='regression,classification');ap.add_argument('--targets',default='kN,dimensionless')
    ap.add_argument('--protocols',default='LOSO,random');ap.add_argument('--jobs',type=int,default=6)
    ap.add_argument('--limit',type=int,default=0);ap.add_argument('--models')
    run(ap.parse_args())

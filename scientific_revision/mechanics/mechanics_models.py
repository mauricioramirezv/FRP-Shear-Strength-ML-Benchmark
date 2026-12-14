"""Auditable reconstruction of the four historical FRP benchmarks.

Units: lengths mm, strengths MPa, input Ef GPa, ratios percent, output kN.
No parameters are fitted to the 53 observations. This is a scientific comparison,
not a design implementation: partial resistance/environmental factors are 1.
The source equations and their approximations are recorded in MECHANICS_AUDIT.md.
"""
from __future__ import annotations

from pathlib import Path
import json
import numpy as np
import pandas as pd

STUDY_MAP = {63:'S1',53:'S2',41:'S3',42:'S4',56:'S5',57:'S6',59:'S7',10:'S8'}


def predictions(data: pd.DataFrame, *, aci_depth: str='d_mm',
                alzate_longitudinal: bool=False, ct_coefficient: float=0.427,
                ratio_from_geometry: bool=False, steel_modulus_GPa: float=200.0,
                ct_height: str='0.9d', alzate_height: str='df_mm') -> pd.DataFrame:
    """Return model predictions plus the quantities needed to audit them.

    df_mm stores the archived FRP height. Neither its replacement for the ACI
    effective depth nor alternate heights are asserted to be measured dfv.
    With ratio_from_geometry=False all formulations use the frozen rho_fv.
    Chen--Teng uses the width-factor lower bound sqrt(1/2), consistent with
    continuous sheets; wf=sf in the archive also denotes 45-degree sheets.
    """
    x=data.reset_index(drop=True)
    arr=lambda col:x[col].to_numpy(dtype=float)
    d=arr('d_mm'); hf=arr('df_mm'); E=arr('Ef_GPa')*1000
    fc=arr('fc_MPa'); tf=arr('tf_mm'); ffu=arr('ffu_MPa'); bw=arr('bw_mm')
    b=np.deg2rad(arr('alpha_f_deg')); sine=np.sin(b); ang=sine+np.cos(b)
    wc=x.WC.to_numpy(); rho=arr('rho_fv')/100
    if ratio_from_geometry: rho=2*tf*arr('wf_mm')/(arr('sf_mm')*bw)
    rho_sv=arr('rho_sv')/100; rho_sl=arr('rho_s')/100
    efu=ffu/E
    for a in [d,hf,E,fc,tf,ffu,bw,sine,rho]:
        if np.any(~np.isfinite(a)) or np.any(a<=0):
            raise ValueError('Mechanics inputs require finite positive dimensions/materials/FRP ratio.')
    if not set(wc)<=set('USC'): raise ValueError('Unknown wrapping configuration')

    # ACI 440.2R-17, SI equations. For inadmissibly short bonds the extrapolated
    # k2 would be negative; zero is a documented clipping convention, not a
    # measured physical capacity. Negative raw k2 is retained for audit.
    dfv=arr(aci_depth)
    le_aci=23300/(tf*E)**0.58
    raw_k2=1-np.where(wc=='S',2,1)*le_aci/dfv
    k2=np.maximum(0,raw_k2)
    k1=(fc/27)**(2/3)
    eps_aci=np.minimum.reduce([np.full(len(x),0.004),0.75*efu,k1*k2*le_aci/11900])
    eps_aci[wc=='C']=np.minimum(0.004,0.75*efu[wc=='C'])
    aci=rho*bw*E*eps_aci*dfv*ang/1000

    # fib Bulletin 14, carbon FRP branch, material moduli in GPa.
    ratio=fc**(2/3)/(arr('Ef_GPa')*rho)
    eps_fib_rup=0.17*ratio**0.30*efu
    eps_fib_deb=0.65*ratio**0.56*1e-3
    eps_fib=np.minimum(0.006,np.where(wc=='C',eps_fib_rup,
                         np.minimum(eps_fib_rup,eps_fib_deb)))
    fib=rho*bw*E*eps_fib*0.9*d*ang/1000

    # Chen--Teng, equations corroborated in the authors' 2009 paper, Eqs18–25.
    he=0.9*d if ct_height=='0.9d' else arr(ct_height)
    le_ct=np.sqrt(E*tf/np.sqrt(fc))
    lmax_ct=he/sine/np.where(wc=='S',2,1)
    lam=lmax_ct/le_ct
    beta_L=np.sin(np.pi*np.minimum(1,lam)/2)
    # Algebraically equivalent stable short-bond expression: 2/(pi*l)*tan(pi*l/4).
    dist=np.where(lam<=1,2/(np.pi*lam)*np.tan(np.pi*np.minimum(lam,1)/4),
                  1-(np.pi-2)/(np.pi*lam))
    width_ratio=np.minimum(1,arr('wf_mm')/arr('sf_mm')/sine)
    beta_w=np.sqrt((2-width_ratio)/(1+width_ratio))
    max_stress=np.minimum(ffu,ct_coefficient*beta_w*beta_L*np.sqrt(E*np.sqrt(fc)/tf))
    stress_ct=dist*max_stress
    stress_ct[wc=='C']=0.5*np.minimum(ffu[wc=='C'],0.015*E[wc=='C'])
    ct=rho*bw*stress_ct*he*ang/1000

    # Alzate 2012 thesis Eq5.84 (without longitudinal steel); Eq5.83 (with it).
    # Eq4.25 bond length uses MPa and mm; Eq5.83/84 stiffness uses GPa.
    ha=arr(alzate_height) if alzate_height!='0.9d' else 0.9*d
    le_alzate=np.sqrt(E*tf/(2*0.30*fc**(2/3)))
    lmax_alzate=ha/sine/np.where(wc=='S',2,1)
    lb=np.minimum(lmax_alzate,le_alzate)
    stiffness=rho*arr('Ef_GPa')+rho_sv*steel_modulus_GPa
    if alzate_longitudinal:
        long_stiff=rho_sl*steel_modulus_GPa
        eps_alzate=np.where(wc=='U',0.0079*(long_stiff/(stiffness*lb))**0.52,
                     np.where(wc=='S',0.0049*(long_stiff/(stiffness*lb))**0.49,
                      0.68*(long_stiff/(stiffness*fc))**0.67*efu))
    else:
        eps_alzate=np.where(wc=='U',0.022*(stiffness*lb)**(-0.56),
                     np.where(wc=='S',0.0096*(stiffness*lb)**(-0.48),
                      3.04*(stiffness*fc)**(-0.88)*efu))
    az=rho*bw*E*eps_alzate*np.where(wc=='C',0.9*d,ha)*ang/1000

    out=x[[c for c in ['row_id','study_id','paper_ref','specimen','Vf_kN'] if c in x]].copy()
    if 'study_id' not in out and 'paper_ref' in out: out['study_id']=x.paper_ref.map(STUDY_MAP)
    for col,val in {'ACI':aci,'fib14':fib,'ChenTeng':ct,'Alzate':az,
                    'ACI_Le_mm':le_aci,'ACI_k2_unclipped':raw_k2,'ACI_eps_fe':eps_aci,
                    'fib14_eps_fe':eps_fib,'CT_Le_mm':le_ct,'CT_Lmax_mm':lmax_ct,
                    'CT_lambda':lam,'CT_beta_w':beta_w,'CT_beta_L':beta_L,
                    'CT_Df':np.where(wc=='C',0.5,dist),
                    'CT_Df_debonding_descriptor':dist,'CT_effective_stress_MPa':stress_ct,
                    'Alzate_lb_mm':lb,'Alzate_Le_mm':le_alzate,
                    'Alzate_eps_fe':eps_alzate,'rho_fv_used_fraction':rho}.items():out[col]=val
    return out


def metrics(y,p):
    y=np.asarray(y,float);p=np.asarray(p,float);error=p-y;positive=p>0
    ratio=y[positive]/p[positive]
    ratio_mean=float(np.mean(ratio)) if len(ratio) else np.nan
    ratio_cv=float(np.std(ratio,ddof=1)/ratio_mean) if len(ratio)>1 else np.nan
    sst=np.sum((y-y.mean())**2)
    return dict(n=len(y),MAE_kN=np.abs(error).mean(),RMSE_kN=np.sqrt(np.mean(error**2)),
                R2_kN=1-np.sum(error**2)/sst if sst>0 else np.nan,
                bias_kN=error.mean(),n_nonpositive=int(sum(~positive)),
                n_positive_predictions=int(sum(positive)),
                mean_ratio=ratio_mean,ratio_CV=ratio_cv,
                unconservative_all_percent=float(np.mean(p>y)*100),
                unconservative_positive_predictions_percent=float(np.mean(p[positive]>y[positive])*100) if np.any(positive) else np.nan)


def main():
    folder=Path(__file__).resolve().parent
    root=folder.parent
    # The packaged CSV is the exact frozen analysis layer, checked against the
    # original workbook by the data audit. No external checkout is required.
    x=pd.read_csv(root/'data/verified_53.csv')
    base=predictions(x);base.to_csv(folder/'benchmarks.csv',index=False)
    summary=[]; by_study=[]; subset=[]; sens=[]; all_sens=[]
    for name in ['ACI','fib14','ChenTeng','Alzate']:
        summary.append({'model':name,**metrics(x.Vf_kN,base[name])})
        for study,idx in base.groupby('study_id').groups.items():
            by_study.append({'model':name,'study_id':study,**metrics(x.loc[idx,'Vf_kN'],base.loc[idx,name])})
        idx=x.a_d>=2
        subset.append({'model':name,'evaluation':'filter frozen-cohort predictions; no fitting',
                       'subset':'a_d_ge_2',**metrics(x.loc[idx,'Vf_kN'],base.loc[idx,name])})
    pd.DataFrame(summary).to_csv(folder/'mechanics_metrics.csv',index=False)
    pd.DataFrame(by_study).to_csv(folder/'mechanics_by_campaign.csv',index=False)
    pd.DataFrame(subset).to_csv(folder/'mechanics_a_d_ge_2.csv',index=False)
    scenarios={
      'ACI_dfv_equals_archived_FRP_height':({'aci_depth':'df_mm'},['ACI']),
      'Alzate_published_longitudinal_variant':({'alzate_longitudinal':True},['Alzate']),
      'ChenTeng_design_coefficient_0_315':({'ct_coefficient':0.315},['ChenTeng']),
      'FRP_ratio_recomputed_from_geometry':({'ratio_from_geometry':True},['ACI','fib14','ChenTeng','Alzate']),
      'Alzate_height_0_9d':({'alzate_height':'0.9d'},['Alzate']),
      'ChenTeng_height_archived_FRP_height':({'ct_height':'df_mm'},['ChenTeng']),
      'steel_modulus_210_GPa':({'steel_modulus_GPa':210.0},['Alzate']),
    }
    for scen,(kwargs,names) in scenarios.items():
        pred=predictions(x,**kwargs)
        for name in names:
            res=metrics(x.Vf_kN,pred[name]);ref=metrics(x.Vf_kN,base[name])
            sens.append({'scenario':scen,'model':name,'status':'sensitivity; not a verified data correction',
                         **res,'delta_MAE_vs_base_kN':res['MAE_kN']-ref['MAE_kN']})
            for i in range(len(x)):all_sens.append({'scenario':scen,'model':name,'row_id':x.iloc[i].row_id,
                 'study_id':base.iloc[i].study_id,'Vf_kN':x.iloc[i].Vf_kN,'prediction_kN':pred.iloc[i][name]})
    pd.DataFrame(sens).to_csv(folder/'mechanics_sensitivity_metrics.csv',index=False)
    pd.DataFrame(all_sens).to_csv(folder/'mechanics_sensitivity_predictions.csv',index=False)
    zero=base.loc[base.ACI<=0,['row_id','study_id','specimen','Vf_kN','ACI','ACI_k2_unclipped']]
    zero.to_csv(folder/'ACI_zero_predictions.csv',index=False)
    summary_map={r['model']:r['MAE_kN'] for r in summary}
    # The historical RF value is used only for the archived rounding audit.
    # Keep its original full-precision table with the revision package.
    historical=pd.read_csv(folder/'historical_regression_metrics_reference.csv')
    rf=float(historical[(historical.feature_set=='X1_full')&(historical.model=='RandomForest')].MAE_kN.iloc[0])
    roundings=[{'contrast':'ChenTeng - Alzate','delta_MAE_kN':summary_map['ChenTeng']-summary_map['Alzate'],
                'rounded_1dp':f"{summary_map['ChenTeng']-summary_map['Alzate']:.1f}"},
               {'contrast':'RF_X1_historical - ACI','delta_MAE_kN':rf-summary_map['ACI'],
                'rounded_1dp':f"{rf-summary_map['ACI']:+.1f}"}]
    pd.DataFrame(roundings).to_csv(folder/'rounding_full_precision.csv',index=False)
    print(pd.DataFrame(summary).to_string(index=False))
    print(pd.DataFrame(roundings).to_string(index=False))


if __name__=='__main__': main()

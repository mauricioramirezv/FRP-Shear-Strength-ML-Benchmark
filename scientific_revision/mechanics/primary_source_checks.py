"""Checks whose inputs and published outputs can be traced to recovered sources.

Do not tune geometry or a coefficient to make a published output match. Explicit
assumptions, mismatches, and uncovered branches remain in the exported audit.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from mechanics_models import predictions, metrics

HERE=Path(__file__).resolve().parent

def main():
    x=pd.read_csv(HERE.parent/'data/verified_53.csv');base=predictions(x)
    checks=[]
    # Thesis Fig6.1 dimensions and Table6.2 material inputs. d is derived from
    # the centroid of the four bottom bars and two bars in the next row.
    d=420-(4*45+2*85)/6
    source_input=dict(row_id='thesis_U90S5_a',specimen='U90S5-a',study_id='published_example',
        bw_mm=250,d_mm=d,df_mm=420,fc_MPa=36.95,tf_mm=.293,wf_mm=300,sf_mm=500,
        Ef_GPa=240,ffu_MPa=4000,rho_fv=2*.293*300/(250*500)*100,
        rho_sv=2*np.pi*8**2/4/(250*380)*100,rho_s=6*np.pi*20**2/4/(250*d)*100,
        WC='U',alpha_f_deg=90,Vf_kN=78.82)
    z=pd.DataFrame([source_input]);p=predictions(z)
    checks.append(dict(model='fib14',source='Alzate thesis; Fig6.1/Table6.2/Table6.6',case='U90S5-a',
        quantity='Vf_kN',published=126.23,recomputed=float(p.fib14.iloc[0]),
        status='agreement within 0.02 kN; discrepancy retained; rounding cause not established',
        limitation='checks U branch only; archived FRP height unused by this model'))
    z.loc[0,['row_id','specimen','fc_MPa','WC','Vf_kN']]=['thesis_W90S5','W90S5',24.47,'C',141.26]
    p=predictions(z)
    checks.append(dict(model='ChenTeng',source='Alzate thesis; Fig6.1/Table6.2/Table6.6',case='W90S5',
        quantity='Vf_kN',published=206.00,recomputed=float(p.ChenTeng.iloc[0]),
        status='agrees at reported 0.01 kN precision',
        limitation='checks full-wrap rupture branch; Df=0.5 full-depth assumption'))
    checks.append(dict(model='ACI',source='Alzate thesis; Fig6.1/Table6.2/Table6.6',case='W90S5',
        quantity='Vf_kN',published=122.09,recomputed=float(p.ACI.iloc[0]),
        status='agreement within 0.02 kN; discrepancy retained; rounding cause not established',
        limitation='checks full-wrap 0.004 cap; no design resistance factor'))
    checks.append(dict(model='Alzate',source='Alzate thesis; Fig6.1/Table6.2/Table6.6',case='W90S5',
        quantity='Vf_kN',published=128.35,recomputed=float(p.Alzate.iloc[0]),
        status='not reconciled; retain as failed/ambiguous published-example check',
        limitation='Thesis p105 adopts simplified no-longitudinal Eq5.84; benchmark uses epsilon=ffu/E=.016667, whereas Table6.2 supplies .015'))
    checks.append(dict(model='Alzate_manufacturer_epsilon',source='Alzate thesis; Fig6.1/Table6.2/Table6.6 and p105',case='W90S5',
        quantity='Vf_kN',published=128.35,recomputed=float(p.Alzate.iloc[0])*.015/(4000/240000),
        status='not reconciled; manufacturer strain reduces but does not close the discrepancy',
        limitation='Uses published .015 strain with the same Eq5.84; remaining 1.05 kN mismatch is not tuned away'))
    # S7 primary authors' Table4: entirely independent source values, not copied
    # from the frozen input. This verifies fib algebra and reveals the convention
    # difference in the ACI negative (out-of-domain) calculation.
    for name,fc,efib,eaci in [('IIVSUA55',35.8,.003367,-.006624),('IIIVSUA55',34.5,.003320,-.006462)]:
        rho=2*.12*40/(70*55)
        q=pd.DataFrame([dict(row_id=name,specimen=name,study_id='S7_primary',Vf_kN=1.0,
            bw_mm=70,d_mm=55,df_mm=85,fc_MPa=fc,tf_mm=.12,wf_mm=40,sf_mm=55,
            Ef_GPa=231,ffu_MPa=4100,rho_fv=rho*100,rho_sv=0,rho_s=2.69,WC='S',alpha_f_deg=90)])
        pp=predictions(q)
        le=float(pp.ACI_Le_mm.iloc[0]);epsraw=(fc/27)**(2/3)*(1-2*le/55)*le/11900
        for model,pub,val,status,lim in [
            ('fib14',efib,float(pp.fib14_eps_fe.iloc[0]),'agrees to 0.000001 strain',
             'uses geometric rho; not frozen rounded 0.25 percent'),
            ('ACI_raw_unclipped',eaci,epsraw,'mismatch under nominal no-factor convention',
             'negative k2 places case outside usable bond geometry; not a physical negative capacity'),
            ('ACI_raw_times_0_85',eaci,.85*epsraw,'near match after explicit 0.85 resistance factor',
             'source table convention inferred from numerical ratio; not silently applied to benchmark'),
        ]:
            checks.append(dict(model=model,source='Mostofinejad et al. 2016 DOI10.1080/19648189.2015.1021382 Table4',case=name,
                quantity='effective_strain',published=pub,recomputed=val,status=status,limitation=lim))
    ch=pd.DataFrame(checks);ch['difference']=ch.recomputed-ch.published
    ch.to_csv(HERE/'published_example_checks.csv',index=False)
    # What the numerical S3 records imply; this is not substituted for its PDF.
    s3=x[x.study_id=='S3'].copy()
    s3['implied_control_shear_kN']=s3.V_kN-s3.Vf_kN
    s3['primary_reverification_status']='incomplete: original 2006 full report not recovered; workbook and arithmetic only'
    s3[['row_id','specimen','V_kN','Vf_kN','implied_control_shear_kN','rho_s','rho_sv','tf_mm','primary_reverification_status']].to_csv(HERE/'S3_record_audit.csv',index=False)
    comparison=[]
    valid=base.ACI>0
    for subset,idx in [('ACI_positive_common_cohort_42',valid),('without_S3_49',x.study_id!='S3'),('without_S5_45',x.study_id!='S5'),('without_S3_S5_41',~x.study_id.isin(['S3','S5']))]:
        for model in ['ACI','fib14','ChenTeng','Alzate']:
            comparison.append(dict(subset=subset,model=model,interpretation='fixed mechanics prediction subset; no retraining',**metrics(x.loc[idx,'Vf_kN'],base.loc[idx,model])))
    pd.DataFrame(comparison).to_csv(HERE/'mechanics_applicability_and_campaign_exclusion.csv',index=False)
    # Source measurements whose role is unambiguous vs unresolved.
    s5=x[x.study_id=='S5'].copy();s5['primary_control_kN']=np.where(s5.specimen.str.contains('2-'),105.,62.5)
    s5['Vf_from_primary_controls_kN']=s5.V_kN-s5.primary_control_kN
    s5['fc_primary_28d_MPa']=34.7;s5['fy_primary_MPa']=400;s5['fu_primary_MPa']=550
    s5['fc_resolution']='28-day source vs frozen; testing age/conversion basis not recovered'
    s5['FM_resolution']=np.where(s5.row_id=='A1-153','R label not independently supported by recovered Table4; keep frozen and flag','Table4 reports structural shear failure; does not provide specimen-level D/R mapping')
    s5[['row_id','specimen','fc_MPa','fc_primary_28d_MPa','fsy_MPa','fy_primary_MPa','fu_primary_MPa','V_kN','Vf_kN','primary_control_kN','Vf_from_primary_controls_kN','FM','fc_resolution','FM_resolution']].to_csv(HERE/'S5_source_discrepancies.csv',index=False)
    print(ch[['model','case','published','recomputed','difference','status']].to_string(index=False))

if __name__=='__main__': main()

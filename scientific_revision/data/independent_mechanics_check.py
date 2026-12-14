#!/usr/bin/env python3
"""Scalar reconstruction of benchmark equations and selected source examples.

Does not import the implementation under review. The audit checks independent
arithmetic and units, not certification of mechanical design or source data.
"""
from pathlib import Path
import hashlib
import json
import math
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / 'data' / 'audit'


def scalar(row):
    b, d, hf = float(row['bw_mm']), float(row['d_mm']), float(row['df_mm'])
    fc, t, e_gpa, fu = [float(row[k]) for k in ['fc_MPa', 'tf_mm', 'Ef_GPa', 'ffu_MPa']]
    e = 1000 * e_gpa
    rho, rhosv = float(row['rho_fv'])/100, float(row['rho_sv'])/100
    w, s = float(row['wf_mm']), float(row['sf_mm'])
    beta, wc = math.radians(float(row['alpha_f_deg'])), row['WC']
    angle = math.sin(beta) + math.cos(beta)
    ultimate_strain = fu/e
    le_aci = 23300 / (t*e)**.58
    k2 = 1-(2 if wc == 'S' else 1)*le_aci/d
    raw_aci_strain = (fc/27)**(2/3)*k2*le_aci/11900
    aci_strain = min(.004, .75*ultimate_strain) if wc == 'C' else min(.004, .75*ultimate_strain, max(0.,raw_aci_strain))
    aci = rho*b*e*aci_strain*d*angle/1000
    stiffness_ratio = fc**(2/3)/(e_gpa*rho)
    fib_rupture = .17*stiffness_ratio**.30*ultimate_strain
    fib_debond = .00065*stiffness_ratio**.56
    fib_strain = min(.006, fib_rupture) if wc == 'C' else min(.006, fib_rupture, fib_debond)
    fib = rho*b*e*fib_strain*.9*d*angle/1000
    effective_height = .9*d
    bond_length = math.sqrt(e*t/math.sqrt(fc))
    longest = effective_height/math.sin(beta)/(2 if wc == 'S' else 1)
    lam = longest/bond_length
    if lam < 1:
        distribution = (2/(math.pi*lam))*((1-math.cos(math.pi*lam/2))/math.sin(math.pi*lam/2))
        beta_l = math.sin(math.pi*lam/2)
    else:
        distribution = 1-(math.pi-2)/(math.pi*lam)
        beta_l = 1.
    width_ratio = w/(s*math.sin(beta))
    beta_w = math.sqrt((2-min(width_ratio,1))/(1+min(width_ratio,1)))
    bond_stress = .427*beta_w*beta_l*math.sqrt(e*math.sqrt(fc)/t)
    effective_stress = distribution*min(fu,bond_stress)
    if wc == 'C':
        effective_stress = .5*min(fu,.015*e)
    chen_teng = rho*b*effective_stress*effective_height*angle/1000
    tensile_concrete = .30*fc**(2/3)
    le_az = math.sqrt(e*t/(2*tensile_concrete))
    lb = min(hf/math.sin(beta)/(2 if wc == 'S' else 1),le_az)
    sum_stiffness = rho*e_gpa+rhosv*200.
    if wc == 'U':
        alzate_strain = .022*(1/(sum_stiffness*lb))**.56
        longitudinal_strain = .0079*((float(row['rho_s'])/100*200)/(sum_stiffness*lb))**.52
    elif wc == 'S':
        alzate_strain = .0096*(1/(sum_stiffness*lb))**.48
        longitudinal_strain = .0049*((float(row['rho_s'])/100*200)/(sum_stiffness*lb))**.49
    else:
        alzate_strain = 3.04*(1/(sum_stiffness*fc))**.88*ultimate_strain
        longitudinal_strain = .68*((float(row['rho_s'])/100*200)/(sum_stiffness*fc))**.67*ultimate_strain
    alzate_height = .9*d if wc == 'C' else hf
    alzate = rho*b*e*alzate_strain*alzate_height*angle/1000
    alzate_longitudinal = rho*b*e*longitudinal_strain*alzate_height*angle/1000
    return dict(ACI=aci, fib14=fib, ChenTeng=chen_teng, Alzate=alzate,
                Alzate_longitudinal=alzate_longitudinal, ACI_raw_epsilon=raw_aci_strain,
                fib_epsilon=fib_strain, CT_distribution=distribution)


def main():
    data = pd.read_csv(BASE/'data/verified_53.csv')
    bench = pd.read_csv(BASE/'mechanics/benchmarks.csv').set_index('row_id')
    source = BASE/'mechanics/mechanics_models.py'
    records = []
    for _, row in data.iterrows():
        result = scalar(row)
        for model in ['ACI','fib14','ChenTeng','Alzate']:
            expected = float(bench.loc[row.row_id,model])
            records.append({'row_id':row.row_id,'study_id':row.study_id,'model':model,
                'independent_kN':result[model],'implementation_kN':expected,'difference_kN':result[model]-expected})
    checked = pd.DataFrame(records)
    assert np.max(np.abs(checked.difference_kN)) < 1e-9
    checked.to_csv(OUT/'independent_mechanics_212_values.csv',index=False)
    # Published numerical examples; these inputs originate from the cited
    # external thesis/source, not from a hand-constructed expected output.
    sample = dict(bw_mm=250.,d_mm=420-(4*45+2*85)/6,df_mm=420.,fc_MPa=24.47,
        tf_mm=.293,Ef_GPa=240.,ffu_MPa=4000.,rho_fv=100*2*.293*300/(500*250),
        rho_sv=100*2*math.pi*8**2/4/(250*380),rho_s=100*6*math.pi*20**2/4/(250*(420-(4*45+2*85)/6)),
        wf_mm=300.,sf_mm=500.,alpha_f_deg=90.,WC='C')
    examples = []
    ct = scalar(sample)['ChenTeng']
    examples.append({'source':'Alzate thesis Table 6.6 (printed p124, PDF p156)',
        'specimen':'W90S5','quantity':'ChenTeng_kN','published':206.00,'calculated':ct,
        'interpretation':'matches published rounding; full wrap; Df=0.5; strength capped at 0.015Ef'})
    assert round(ct,2) == 206.00
    got = scalar(sample)
    examples.append({'source':'Alzate thesis Table 6.6 (printed p124, PDF p156)',
        'specimen':'W90S5','quantity':'ACI_kN','published':122.09,'calculated':got['ACI'],
        'interpretation':'approximate match from rounded source inputs; fully wrapped 0.004 strain cap'})
    examples.append({'source':'Alzate thesis Table 6.6 (printed p124, PDF p156)',
        'specimen':'W90S5','quantity':'Alzate_kN_efu_from_fu_over_E','published':128.35,'calculated':got['Alzate'],
        'interpretation':'unreconciled numerical discrepancy; Eq5.84 variant justified by thesis p105; no coefficient adjusted'})
    examples.append({'source':'Alzate thesis Table 6.6 (printed p124, PDF p156)',
        'specimen':'W90S5','quantity':'Alzate_kN_manufacturer_efu_0_015','published':128.35,'calculated':got['Alzate']*.015/(4000/240000),
        'interpretation':'explicit source convention sensitivity; remaining discrepancy not resolved'})
    sample['WC'] = 'U'
    sample['fc_MPa'] = 36.95
    f = scalar(sample)['fib14']
    examples.append({'source':'Alzate thesis Table 6.6 (printed p124, PDF p156)',
        'specimen':'U90S5-a','quantity':'fib_kN','published':126.23,'calculated':f,
        'interpretation':'approximate match using printed rounded source inputs; not equality at final decimal'})
    for specimen, fc, pub_fib, pub_aci in [('IIVSUA55',35.8,.003367,-.006624),('IIIVSUA55',34.5,.003320,-.006462)]:
        r = dict(bw_mm=70.,d_mm=55.,df_mm=85.,fc_MPa=fc,tf_mm=.12,Ef_GPa=231.,ffu_MPa=4100.,
                 rho_fv=100*2*.12*40/(55*70),rho_sv=0.,rho_s=1.,wf_mm=40.,sf_mm=55.,alpha_f_deg=90.,WC='S')
        got = scalar(r)
        examples.append({'source':'Mostofinejad et al., DOI10.1080/19648189.2015.1021382, Table4',
            'specimen':specimen,'quantity':'fib_effective_strain','published':pub_fib,'calculated':got['fib_epsilon'],
            'interpretation':'source numerical check; geometric rho rather than rounded printed rho'})
        examples.append({'source':'Mostofinejad et al., DOI10.1080/19648189.2015.1021382, Table4',
            'specimen':specimen,'quantity':'ACI_unclipped_strain','published':pub_aci,'calculated':got['ACI_raw_epsilon'],
            'interpretation':'unresolved factor convention: multiplying calculated value by0.85 nearly matches; main implementation clips invalid negative bond factors to zero'})
    examples = pd.DataFrame(examples)
    examples['difference'] = examples.calculated-examples.published
    examples.to_csv(OUT/'independent_published_example_checks.csv',index=False)
    short = np.array([.02,.05,.1,.2,.5,.9,1.])
    original = 2/(np.pi*short)*(1-np.cos(np.pi*short/2))/np.sin(np.pi*short/2)
    stable = 2/(np.pi*short)*np.tan(np.pi*short/4)
    assert np.max(np.abs(original-stable)) < 1e-12
    assert abs(stable[-1]-(1-(np.pi-2)/np.pi)) < 1e-12
    zeros = bench.loc[bench.ACI <= 0]
    positives = bench.loc[bench.ACI > 0]
    report = dict(implementation_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                 n_independent_predictions=212,max_abs_difference_kN=float(np.max(np.abs(checked.difference_kN))),
                 ACI_zero_n=len(zeros),ACI_zero_campaigns=zeros.study_id.value_counts().to_dict(),
                 ACI_positive_n=len(positives),ACI_positive_campaign_n=positives.study_id.nunique(),
                 CT_short_branch_equivalence=True,CT_branch_continuity_at_lambda_1=True,
                 interpretation='Independent computational audit; primary worked-example reconciliation remains incomplete for Alzate and convention-dependent for ACI.')
    (OUT/'independent_mechanics_check.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    print(examples.to_string(index=False))


if __name__=='__main__': main()

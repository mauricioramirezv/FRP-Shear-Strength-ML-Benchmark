#!/usr/bin/env python3
"""Publish X2 fold membership and training-only final numeric VIF diagnostics."""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'data/fold_vif'
FIELDS = ['bw_mm','d_mm','df_mm','a_d','fc_MPa','fsy_MPa','rho_s','fvy_MPa','rho_sv','tf_mm','wf_mm','sf_mm','ffu_MPa','Ef_GPa','rho_fv','alpha_f_deg']


def independent_vif(frame):
    a = frame.to_numpy(float)
    a = (a-a.mean(0))/a.std(0)
    values = {}
    for j, name in enumerate(frame.columns):
        response = a[:,j]
        design = np.column_stack([np.ones(len(a)),np.delete(a,j,axis=1)])
        beta = np.linalg.lstsq(design,response,rcond=None)[0]
        unexplained = np.sum((response-design@beta)**2)/np.sum((response-response.mean())**2)
        values[name] = np.inf if unexplained <= 1e-14 else 1/unexplained
    return values


def main():
    OUT.mkdir(exist_ok=True)
    all_records, fold_summaries, manifest_records = [], [], []
    scenarios = [p.parent.name for p in sorted((ROOT/'outputs').glob('*/run_manifest.json'))
                 if p.parent.name not in ['preflight','preflight_classification','hybrids_verified53']]
    for scenario in scenarios:
        folder = ROOT/'outputs'/scenario
        mp = folder/'run_manifest.json'
        if not mp.exists():
            continue
        manifest = json.loads(mp.read_text())
        data_path = Path(manifest['data_file'])
        data = pd.read_csv(data_path).set_index('row_id',drop=False)
        prep = pd.read_csv(folder/'preprocessing.csv')
        chosen = prep[(prep.level == 'outer') & (prep.feature_set == 'X2_fold')]
        manifest_records.append({'scenario':scenario,'data_sha256':hashlib.sha256(data_path.read_bytes()).hexdigest(),
                                 'preprocessing_sha256':hashlib.sha256((folder/'preprocessing.csv').read_bytes()).hexdigest()})
        for _, row in chosen.iterrows():
            ids = json.loads(row.train_ids)
            test = json.loads(row.test_ids)
            selected = json.loads(row.features)[:-2]
            df = data.loc[ids, selected].astype(float)
            df = df.fillna(df.median()).fillna(0.)
            vifs = independent_vif(df)
            assert set(vifs) == set(selected) and max(vifs.values()) <= 10+1e-8
            common = {k:row[k] for k in ['scenario','task','target','protocol','repeat','fold']}
            common.update({'n_training':len(ids),'held_out_campaigns':';'.join(sorted(data.loc[test].study_id.unique())),
                           'training_campaigns':';'.join(sorted(data.loc[ids].study_id.unique()))})
            fold_summaries.append({**common,'n_numeric_selected':len(selected),
                'selected_numeric':';'.join(selected),'categorical_always_retained':'WC_U;WC_C',
                'VIF_numeric_max':max(vifs.values()),'VIF_numeric_min':min(vifs.values()),
                'train_ids':row.train_ids,'test_ids':row.test_ids})
            for field in FIELDS:
                all_records.append({**common,'field':field,'selected':field in selected,'VIF_final_numeric':vifs.get(field,np.nan)})
    long = pd.DataFrame(all_records)
    summaries = pd.DataFrame(fold_summaries)
    long.to_csv(OUT/'X2_outer_fold_numeric_VIF.csv',index=False)
    summaries.to_csv(OUT/'X2_outer_fold_membership.csv',index=False)
    agg = []
    keys = ['scenario','task','target','protocol','field']
    for key, g in long.groupby(keys):
        v = g.loc[g.selected,'VIF_final_numeric']
        agg.append(dict(zip(keys,key)) | {'n_outer_folds':len(g),'n_selected':int(g.selected.sum()),
            'selection_frequency':float(g.selected.mean()),'VIF_when_selected_min':v.min(),
            'VIF_when_selected_median':v.median(),'VIF_when_selected_max':v.max()})
    pd.DataFrame(agg).to_csv(OUT/'X2_selection_frequencies_and_VIF_ranges.csv',index=False)
    # LOSO predictor selection is outcome-independent and shared by tasks/targets.
    loso = summaries[summaries.protocol == 'LOSO'].copy()
    for _, g in loso.groupby(['scenario','fold']):
        assert g.selected_numeric.nunique() == 1 and g.train_ids.nunique() == 1
    unique = loso.drop_duplicates(['scenario','fold']).sort_values(['scenario','held_out_campaigns'])
    unique.to_csv(OUT/'X2_LOSO_unique_folds.csv',index=False)
    global_path = ROOT/'data/source/VIF_S5_historical.csv'
    historical = pd.read_csv(global_path)
    frozen = pd.read_csv(ROOT/'data/verified_53.csv')
    v1 = independent_vif(frozen[FIELDS])
    old_x2 = historical.loc[historical.historical_X2 == 'retained','field'].tolist()
    v2 = independent_vif(frozen[old_x2])
    historical['recalculated_global_X1'] = historical.field.map(v1)
    historical['recalculated_global_historical_X2'] = historical.field.map(v2)
    historical['delta_X1'] = historical.recalculated_global_X1-historical.VIF_X1
    historical['delta_X2'] = historical.recalculated_global_historical_X2-historical.VIF_X2
    assert historical.delta_X1.abs().max() < 1e-6 and historical.delta_X2.abs().max() < 1e-6
    historical['scope'] = 'Historical descriptive diagnostics on all53; not used for revised training-fold selection'
    historical.to_csv(OUT/'historical_S5_global_diagnostics_separate.csv',index=False)
    (OUT/'VIF_manifest.json').write_text(json.dumps({'input_scenarios':manifest_records,
        'historic_source_sha256':hashlib.sha256(global_path.read_bytes()).hexdigest(),
        'historic_global_vifs_reproduced':True,'all_final_numeric_vifs_at_most_10':True,
        'n_outer_training_designs':len(summaries),'n_unique_LOSO_designs':len(unique)},indent=2))
    print('VIF COMPLETE',len(summaries),'outer designs;',len(unique),'unique LOSO designs')
    print(unique[unique.scenario=='verified53'][['held_out_campaigns','n_training','n_numeric_selected','VIF_numeric_max']].to_string(index=False))


if __name__ == '__main__': main()

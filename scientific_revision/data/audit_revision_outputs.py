#!/usr/bin/env python3
"""Independent consistency checks of completed unified outputs and randomization.

This script does not train or change the model engine. It checks the stored
predictions, fold boundaries, tuning decisions and the independently fitted
small-logistic randomization pipeline against the completed primary run.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / 'data' / 'audit'
OUT.mkdir(exist_ok=True)


def checksum(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def ba(y, p):
    y, p = np.asarray(y, int), np.asarray(p, int)
    assert set(y) == {0, 1}
    return .5 * (np.mean(p[y == 0] == 0) + np.mean(p[y == 1] == 1))


def audit_scenario(name):
    folder = BASE / 'outputs' / name
    manifest = json.loads((folder / 'run_manifest.json').read_text())
    data = pd.read_csv(manifest['data_file']).set_index('row_id', drop=False)
    assert checksum(Path(manifest['data_file'])) == manifest['data_sha256']
    assert checksum(BASE / 'protocol' / 'analysis_protocol.json') == manifest['protocol_sha256']
    assert manifest['arguments']['models'] is None and manifest['arguments']['limit'] == 0
    pred = pd.read_csv(folder / 'predictions.csv')
    prep = pd.read_csv(folder / 'preprocessing.csv')
    tuning = pd.read_csv(folder / 'tuning.csv')
    selection = pd.read_csv(folder / 'selection.csv')
    met = pd.read_csv(folder / 'metrics_by_repeat.csv')
    foldkeys = ['task', 'target', 'protocol', 'repeat', 'fold']
    keys = foldkeys[:-1] + ['candidate']
    assert not pred.duplicated(keys + ['row_id']).any()
    expected_folds = manifest['outer_tasks']
    assert len(list((folder / 'folds').glob('*.done.json'))) == expected_folds
    expected_rows = 0
    for task in manifest['arguments']['tasks'].split(','):
        ncandidates = 19 if task == 'regression' else 16
        targets = manifest['arguments']['targets'].split(',') if task == 'regression' else ['class']
        for target in targets:
            for protocol in manifest['arguments']['protocols'].split(','):
                repeats = 1 if protocol == 'LOSO' else 5
                d = pred[(pred.task == task) & (pred.target == target) & (pred.protocol == protocol)]
                assert d.candidate.nunique() == ncandidates
                assert set(d['repeat']) == set(range(repeats))
                for _, g in d.groupby(['candidate', 'repeat']):
                    assert len(g) == len(data) and set(g.row_id) == set(data.index)
                expected_rows += ncandidates * repeats * len(data)
    assert len(pred) == expected_rows
    signatures = []
    for fk, group in prep.groupby(foldkeys):
        outer = group[group.level == 'outer']
        tr = set(json.loads(outer.iloc[0].train_ids))
        te = set(json.loads(outer.iloc[0].test_ids))
        assert tr.isdisjoint(te) and tr | te == set(data.index)
        if fk[2] == 'LOSO':
            assert set(data.loc[list(tr)].paper_ref).isdisjoint(data.loc[list(te)].paper_ref)
            assert data.loc[list(te)].paper_ref.nunique() == 1
        for _, row in group.iterrows():
            a, b = json.loads(row.train_ids), json.loads(row.test_ids)
            assert set(a).isdisjoint(b)
            if row.level == 'inner':
                assert set(a) | set(b) == tr
                if fk[2] == 'LOSO':
                    assert set(data.loc[a].paper_ref).isdisjoint(data.loc[b].paper_ref)
            else:
                assert set(a) == tr and set(b) == te
            features = json.loads(row.features)[:-2]
            x = data.loc[a, features].to_numpy(float)
            assert np.isfinite(x).all()
            means = x.mean(axis=0)
            sds = x.std(axis=0)
            sds = np.where(sds > 1e-12, sds, 1.)
            assert np.allclose(means, json.loads(row['mean']), rtol=1e-12, atol=1e-10)
            assert np.allclose(sds, json.loads(row['sd']), rtol=1e-12, atol=1e-10)
            signatures.append(tuple(fk) + (row.level, int(row.inner_fold), row.feature_set, tuple(a), tuple(b)))
        sf = selection.copy()
        tf = tuning.copy()
        pf = pred.copy()
        for col, val in zip(foldkeys, fk):
            sf, tf, pf = sf[sf[col] == val], tf[tf[col] == val], pf[pf[col] == val]
        expected = []
        for _, s in sf[~sf.candidate.isin(['NestedSelection', 'Rule_training_only'])].iterrows():
            model, fs = s.candidate.split('__')
            tt = tf[(tf.model == model) & (tf.feature_set == fs)]
            best = tt.inner_score.min() if fk[0] == 'regression' else tt.inner_score.max()
            assert abs(float(s.inner_score) - best) < 1e-10
            chosen = tt[tt.params == s.params]
            assert len(chosen) == 1 and abs(float(chosen.iloc[0].inner_score) - best) < 1e-10
            expected.append((best if fk[0] == 'regression' else -best, s.candidate))
        chosen = min(expected)[1]
        ns = sf[sf.candidate == 'NestedSelection'].iloc[0]
        assert ns.params == chosen
        a = pf[pf.candidate == 'NestedSelection'].set_index('row_id')
        b = pf[pf.candidate == chosen].set_index('row_id')
        assert np.array_equal(a.y_pred.sort_index(), b.y_pred.sort_index())
    for key, g in pred.groupby(keys):
        mm = met.copy()
        for col, value in zip(keys, key):
            mm = mm[mm[col] == value]
        assert len(mm) == 1
        if key[0] == 'regression':
            err = g.y_pred.to_numpy() - g.y_true.to_numpy()
            assert abs(np.mean(abs(err)) - float(mm.iloc[0].MAE)) < 1e-8
            yy = g.y_true.to_numpy()
            r2 = 1 - np.sum(err**2)/np.sum((yy-yy.mean())**2)
            assert abs(r2 - float(mm.iloc[0].R2)) < 1e-9
        else:
            assert abs(ba(g.y_true, g.y_pred) - float(mm.iloc[0].BA)) < 1e-12
    return {'scenario': name, 'n': len(data), 'n_outer_tasks': expected_folds, 'n_prediction_rows': len(pred),
            'n_preprocessing_records_audited': len(prep), 'all_checks_passed': True,
            'data_sha256': manifest['data_sha256'], 'predictions_sha256': checksum(folder / 'predictions.csv')}, signatures


def audit_permutation():
    folder = BASE / 'permutation' / 'final1999'
    null = pd.read_csv(folder / 'restricted_null.csv')
    obs = pd.read_csv(folder / 'observed_predictions.csv')
    summary = json.loads((folder / 'permutation_summary.json').read_text())
    protocol = json.loads((folder / 'permutation_protocol.json').read_text())
    y = obs.y_true.to_numpy(np.uint8)
    assert len(null) == 1999 and set(null.permutation) == set(range(1, 2000))
    counts = {g: int(obs.loc[obs.paper_ref == g].y_true.sum()) for g in obs.paper_ref.unique()}
    for _, row in null.iterrows():
        yp = np.unpackbits(np.frombuffer(bytes.fromhex(row.label_bits_hex), dtype=np.uint8))[:53]
        pr = np.unpackbits(np.frombuffer(bytes.fromhex(row.prediction_bits_hex), dtype=np.uint8))[:53]
        assert hashlib.sha256(yp.tobytes()).hexdigest() == row.label_sha256
        assert all(int(yp[obs.paper_ref.to_numpy() == g].sum()) == value for g, value in counts.items())
        assert int(np.sum(yp != y)) == row.n_changed_labels
        assert abs(ba(yp, pr) - row.BA) < 1e-12
        rng = np.random.default_rng(np.random.SeedSequence([protocol['permutation_seed'], int(row.permutation)]))
        expected = y.copy()
        for g in sorted(counts):
            ids = np.flatnonzero(obs.paper_ref.to_numpy() == g)
            expected[ids] = rng.permutation(y[ids])
        assert np.array_equal(yp, expected)
    root = pd.read_csv(BASE / 'outputs' / 'verified53' / 'predictions.csv')
    root = root[(root.protocol == 'LOSO') & (root.candidate == 'Logistic_small__small')]
    matched = obs.merge(root[['row_id', 'y_true', 'y_pred', 'fold']], on='row_id', suffixes=('_independent', '_engine'), validate='one_to_one')
    assert len(matched) == 53
    assert np.array_equal(matched.y_true_independent, matched.y_true_engine)
    assert np.array_equal(matched.y_pred_independent, matched.y_pred_engine)
    c = pd.read_csv(folder / 'observed_selected_C.csv')
    sel = pd.read_csv(BASE / 'outputs' / 'verified53' / 'selection.csv')
    sel = sel[(sel.protocol == 'LOSO') & (sel.candidate == 'Logistic_small__small')]
    for fold, paper_ref in enumerate(sorted(obs.paper_ref.unique())):
        s = sel[sel.fold == fold].iloc[0]
        r = c[c.paper_ref == paper_ref].iloc[0]
        assert json.loads(s.params)['C'] == r.C
        assert abs(s.inner_score-r.inner_BA) < 1e-12
    observed = ba(obs.y_true, obs.y_pred)
    exceed = int(np.sum(null.BA >= observed-1e-12))
    assert exceed == summary['exceedances_including_ties']
    assert (exceed+1)/(len(null)+1) == summary['p_plus_one']
    matched.to_csv(folder / 'independent_vs_engine_observed.csv', index=False)
    return {'all_checks_passed': True, 'observed_predictions_identical_to_engine': 53,
            'chosen_C_and_inner_scores_identical_for_all_outer_folds': 8,
            'n_null_vectors_decoded_and_verified': len(null), 'observed_BA': observed,
            'exceedances_including_ties': exceed, 'p_plus_one': (exceed+1)/(len(null)+1),
            'null_csv_sha256': checksum(folder/'restricted_null.csv')}


if __name__ == '__main__':
    records = []
    signatures = []
    for name in ['verified53', 'raw53']:
        report, sig = audit_scenario(name)
        records.append(report)
        signatures.append(sig)
    assert signatures[0] == signatures[1]
    extra_names = [p.parent.name for p in sorted((BASE/'outputs').glob('*/run_manifest.json'))
                   if p.parent.name not in ['verified53','raw53','preflight','preflight_classification','hybrids_verified53']]
    for extra_name in extra_names:
        extra = BASE/'outputs'/extra_name/'run_manifest.json'
        if extra.exists():
            report_extra, _ = audit_scenario(extra_name)
            records.append(report_extra)
    workbook = BASE/'data/source/FRP_Dataset_v1_FINAL_VALIDATED_LOCKED.xlsx'
    original_workbook_hash = '6ecb4c23c3a989baf96afb0d6fa918860ad4685b6faa7e12e1b2b600d4d47e3a'
    assert checksum(workbook) == original_workbook_hash
    report = {'engine_sha256': checksum(BASE/'engine/run_models.py'),
              'source_workbook_unchanged': True, 'source_workbook_sha256': original_workbook_hash,
              'scenario_checks': records, 'raw_corrected_partition_identity': True,
              'permutation': audit_permutation()}
    (OUT/'independent_output_audit.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))

#!/usr/bin/env python3
"""Build a source-linked manuscript integration note from computed CSVs."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "model_inference"


def markdown(frame, digits=4):
    def fmt(x):
        if pd.isna(x):
            return "—"
        if isinstance(x, (float, np.floating)):
            return f"{x:.{digits}f}"
        return str(x).replace("|", "/").replace("\n", " ")
    cols = list(frame.columns)
    rows = ["| " + " | ".join(cols) + " |",
            "| " + " | ".join(["---"] * len(cols)) + " |"]
    rows += ["| " + " | ".join(fmt(v) for v in row) + " |"
             for row in frame.itertuples(index=False, name=None)]
    return "\n".join(rows)


def read(path):
    return pd.read_csv(ROOT / path)


def interval_table(path, keep=None):
    d = read(path)
    if keep is not None:
        d = d[d.candidate.isin(keep)]
    return markdown(d[["candidate", "estimate", "interval_low", "interval_high"]])


def build():
    parts = ["""# Computed inference results for manuscript integration

## Scope and use

This note records executed analyses for SCI-26-3516.R1. It supports integration into the manuscript, supplement and point-by-point response; it is not a submission-ready response with final page numbers. Tables below are generated from full-precision CSVs. The revised experimental grids, target definitions and supervised X2 selection are implemented in `../engine/`; the primary-source mechanics audit is in `../mechanics/MECHANICS_AUDIT.md`. This note does not replace those source checks.

The verified analysis contains 53 specimens in eight campaigns. Raw-versus-corrected comparisons use exactly the same specimen identifiers, outcomes and campaign assignments. The broader 331-specimen analysis has 49 publication-based groups and is an unverified-compilation sensitivity analysis, not an expansion of the primary-source audit. Removing S8 entails full retraining on 47 specimens in seven campaigns; the separately exported evaluation-only omission must not be substituted for this experiment.

## 1. Shared uncertainty method

For eight campaigns, all 6,435 possible campaign multiplicity vectors were enumerated. Each vector receives its multinomial probability, G!/(product n_g!) times G^(−G), rather than equal probability. With seven campaigns there are 1,716 vectors. For 49 groups, 20,000 multinomial draws were generated with seed 20261090. Identical campaign weights are used for both protocols, all compared candidates, and each candidate-median calculation. Thus candidate correlation is preserved; candidates are not treated as independent replications.

Random-split performance is the mean metric across five complete repetitions. MAE is calculated before averaging repetitions. Predictions are never averaged across repetitions before calculating MAE. Classification balanced accuracy averages the positive- and negative-class recalls; a bootstrap sample lacking either class is undefined. The tables record the excluded probability mass explicitly and condition reported classification percentiles on both classes being present.

All displayed intervals are 2.5th–97.5th campaign-bootstrap percentiles of fixed out-of-fold predictions. They quantify sensitivity to campaign composition. They neither include retraining variation nor provide calibrated finite-sample coverage with eight groups. Leave-one-campaign omission ranges are additionally exported. A bootstrap sign fraction is not reported as a p-value, and an interval touching or crossing zero is not evidence of model superiority.

Code and pre-execution analysis choices: `campaign_inference.py`, `summarize_revision.py`, `PROTOCOL_BEFORE_EXECUTION.md`. The latter is a configuration recorded before these computations, not an external preregistration. Point estimates were independently checked against the model engine's per-repeat metrics to relative/absolute tolerance 1e−11.

## 2. Random-versus-LOSO differences and dummy adjustment

Positive differences mean random-split optimism: MAE_LOSO − MAE_random for regression and BA_random − BA_LOSO for classification. The adjusted difference subtracts the corresponding dummy's protocol gap. The full historical-style candidate inventory includes the dummy for both X1 and X2; the non-dummy result is reported separately so duplicate baseline representations do not obscure interpretation. Nested selection and wrapping rules are not included in candidate medians.
"""]
    rows = []
    for scenario in ["verified53", "broad331"]:
        d = read(f"model_inference/{scenario}_protocol_medians.csv")
        rows.append(d[["scenario", "task", "target", "scope", "contrast", "estimate", "interval_low", "interval_high"]])
    parts.append(markdown(pd.concat(rows, ignore_index=True)))
    parts.append("""
Sources: `model_inference/verified53_protocol_medians.csv`, `model_inference/broad331_protocol_medians.csv`. All individual candidate gaps and dummy-adjusted gaps are in the adjacent `*_protocol_candidates.csv` files. The verified sample's random-versus-LOSO difference is partly attributable to the dummy's target-distribution shift. The broader compilation also shows a positive median gap; its different magnitude demonstrates that the eight-campaign estimate is not a universal correction factor.

## 3. What the 29 corrected cells change

The provenance comparison reruns identical pipelines on raw and corrected values for the same 53 rows. No measured Vf or failure-mode label is changed. This is an input-correction experiment, not a comparison between different retained subsets. Negative regression differences indicate lower error after correction. The complete tables include every candidate, both protocols and both regression targets.
""")
    d = read("model_inference/raw_corrected_effect_all.csv")
    keep = ["RandomForest__X1", "RandomForest__X2_fold", "ElasticNet__X1", "NestedSelection", "Logistic_small__small"]
    d = d[d.protocol.str.lower().eq("loso") & d.candidate.isin(keep) & d.target.isin(["kN", "class"])]
    parts.append(markdown(d[["task", "target", "candidate", "raw_metric", "corrected_metric", "estimate", "interval_low", "interval_high"]]))
    d = read("model_inference/raw_corrected/mechanics/raw_corrected_paired_effect.csv")
    parts.append("\nThe deterministic mechanics implementations were also rerun on raw versus corrected inputs:\n\n" + markdown(d[["candidate", "raw_metric", "corrected_metric", "estimate", "interval_low", "interval_high"]]))
    parts.append("""
The effect is not uniformly beneficial. Chen–Teng's MAE increases after correction, while ACI's decreases. Random forest X1 changes little. Correct provenance is necessary for reproducibility and correct physical interpretation, but does not guarantee lower prediction error on a small finite sample.

Regression descriptive rankings retain the historical mean of MAE, RMSE and reversed R² ranks, with minimum ranks for ties. They are reported for sensitivity only; they are never used to select a model using an outer test campaign. Random forest X1 remains first under this descriptive aggregate, while gradient boosting X2 moves from eighth to fourth and random forest X2 moves from sixth to eighth. All rank changes, including ties, are exported in `model_inference/raw_corrected_rank_changes.csv`. Complete scores are in `raw_corrected_all_rankings.csv`; metric-specific ranks also accompany each paired-effect table.

## 4. Mechanics comparisons, selection and scale-free error

The following estimates use the new unified-environment predictions. They supersede the older transcribed values and do not constitute exact reproduction of a different historical grid. Values are MAE in kN unless specified otherwise.
""")
    keep = ["ACI", "fib14", "ChenTeng", "Alzate", "RandomForest__X1", "ElasticNet__X1", "NestedSelection", "Dummy__X1"]
    parts.append(interval_table("model_inference/verified53/regression_kN_mechanics/LOSO_MAE_intervals.csv", keep))
    parts.append("\nPaired differences versus Chen–Teng (candidate minus reference):\n\n" + interval_table("model_inference/verified53/regression_kN_mechanics/versus_ChenTeng/paired_fixed_comparisons.csv", keep))
    parts.append("""
The RF-X1 versus Chen–Teng comparison remains unresolved: the paired interval includes differences favouring either model. Chen–Teng has a lower point MAE, which is a descriptive finding. Selecting among candidates within inner folds yields MAE 41.5630 kN. Its difference from the median dummy is −11.4791 kN [−30.2733, +5.6198], so these data do not establish that the selection pipeline improves on that baseline. Replacing this with the best outer-ranked candidate would omit selection uncertainty.

Equal-campaign weighting reduces the influence of campaign size. Macro campaign MAE is 30.0371 kN for Chen–Teng, 29.8349 for Alzate, and 35.1140 for RF-X1. The RF-X1 minus Chen–Teng macro difference is +5.0769 kN [−10.5839, +19.1613]; Alzate minus Chen–Teng is −0.2021 [−12.6670, +11.7123]. The source table is `model_inference/verified53/regression_kN_mechanics/LOSO_macro_campaign_MAE_intervals.csv`.

The new dimensionless training target is q = 1000 Vf/(bw d fc), with Vf in kN, lengths in mm and fc in MPa. Training/tuning occurs in q space; predictions are transformed back to kN for common engineering evaluation. Scale-free MAE is mean absolute error in q. It is computed on the same out-of-campaign predictions and does not use a fitted target-range normalizer.
""")
    scale_rows = []
    for target in ["kN", "dimensionless"]:
        a = read(f"model_inference/verified53/regression_{target}_mechanics/LOSO_MAE_intervals.csv")
        b = read(f"model_inference/verified53/regression_{target}_mechanics/LOSO_dimensionless_MAE_intervals.csv")
        t = a[["candidate", "estimate"]].rename(columns={"estimate": "MAE_kN"}).merge(
            b[["candidate", "estimate", "interval_low", "interval_high"]].rename(columns={"estimate": "MAE_q"}), on="candidate")
        t = t[t.candidate.isin(["ChenTeng", "Alzate", "RandomForest__X1", "Ridge__X1", "ElasticNet__X1", "NestedSelection", "Dummy__X1"])]
        t.insert(0, "training_target", target)
        scale_rows.append(t)
    parts.append(markdown(pd.concat(scale_rows, ignore_index=True), digits=6))
    parts.append("""
The physical benchmarks do not retrain, so their entries are identical across training-target blocks. The dimensionless dummy is a distinct predictor after transformation back to kN. Normalization changes both the baseline and model ranking; it does not establish general superiority of machine learning. Full paired dimensionless-error contrasts are exported in each target's `dimensionless_errors_vs_ChenTeng` folder.

## 5. Wrapping rule, reduced logistic model and removing S8

The retrospective fixed rule and the rule learned only from each outer training set are reported separately. The latter searches the eight binary mappings of S/U/C to the two failure modes using training labels only, with fixed tie-breaking. The reduced logistic comparator uses wrapping configuration and fibre angle, with regularization selected inside each training fold. The former 17-predictor logistic comparator is not used to establish the revised finding.
""")
    cls_rows = []
    keep_cls = ["Logistic_small__small", "Rule_training_only", "Rule_fixed_exploratory", "NestedSelection", "Dummy__X1", "XGBoost__X2_fold"]
    for scenario in ["verified53", "verified_without_S8"]:
        d = read(f"model_inference/{scenario}/classification_comparisons/LOSO_BA_intervals.csv")
        d = d[d.candidate.isin(keep_cls)].copy()
        d.insert(0, "scenario", scenario)
        cls_rows.append(d[["scenario", "candidate", "estimate", "interval_low", "interval_high", "undefined_probability"]])
    parts.append(markdown(pd.concat(cls_rows, ignore_index=True), digits=6))
    parts.append("""
With all 53 specimens, the training-only and fixed rules both achieve BA 0.847115; the reduced logistic achieves 0.772115. The paired rule-minus-logistic difference is +0.075 [0, 0.204545]. Removing and retraining without S8 reduces the training-only rule to 0.673214, the fixed retrospective rule to 0.748214 and the reduced logistic to 0.598214. The training-only rule minus reduced logistic is +0.075 [0, 0.200000]. These conditional composition intervals contain zero and do not establish a transferable advantage. The fixed rule's stronger performance after S8 removal is not a fair substitute for the train-only comparator.

Classification resampling omits probability mass 0.000391 with eight campaigns and 0.002656 with seven because both classes are not present. The actual excluded mass is retained at full precision in the CSVs. Full retraining without S8 and simple evaluation-only omission are separate directories/outputs.

The independently executed restricted permutation test of the pre-specified reduced logistic pipeline retunes C within each outer/inner split for every label permutation. Its source is `../permutation/final1999/permutation_summary.json`: observed BA 0.772115, 41 exceedances (including ties) among 1,999 within-campaign permutations, p=(41+1)/(1999+1)=0.021. Single-class campaigns S1, S3, S7 and S8 remain unchanged. This inference applies to the reduced comparator, not to a globally selected winner among all classifiers. The historical specimen-wise permutation p-value must be removed.

## 6. Reconstructed and fully rerun hybrids

All 14 fixed hybrid configurations and the separately nested hybrid-selection pipeline were executed in the unified environment. The fixed inventory is four effective-strain learners, five Chen–Teng residual learners and five Alzate residual learners; residual families include a dummy correction. This is a documented new analysis inventory, not a claim that unrecovered historical configurations have been reproduced. Every row is reported, including poor results.
""")
    d = read("model_inference/hybrids_verified53/all_hybrid_comparisons/LOSO_MAE_intervals.csv")
    d = d[d.candidate.str.contains("X3_dimensionless|HybridNestedSelection")]
    parts.append(markdown(d[["candidate", "estimate", "interval_low", "interval_high"]]))
    parts.append("""
Hybrid nested selection returns MAE 32.5066 kN and coincides with the Chen–Teng plus residual-dummy prediction vector. Its paired difference from Chen–Teng is +4.5995 kN [−1.8422, +11.6999]. Alzate plus random forest yields 32.5834 kN and Alzate plus gradient boosting 32.8080; their paired differences from Chen–Teng are +4.6764 [−4.4800, +14.2774] and +4.9009 [−5.7301, +12.5405]. No hybrid superiority is established. The table must replace transcribed unverifiable hybrid rows; the original historical values may remain only in a clearly identified provenance archive.

## 7. Dimensionless clustering and campaign confounding

The historical X3 set was not wholly dimensionless: rho_f Ef/fc^(2/3) has stress^(1/3) units and log(d) depends on the reference unit. It is retained as a historical sensitivity. The new X3 set uses rho_f Ef/fc, Lmax/Le, rho_sv fvy/fc, a/d, hf/d, wf/sf, fibre angle in radians, ffu/Ef, d/bw and WC. All reinforcement ratios stored as percentages are converted to fractions; Ef is expressed in MPa. For fully wrapped specimens Lmax/Le is an extended geometric descriptor, not the governing rupture capacity equation. Exact formulas and conventions are in `features_x3.py`.

All 108 combinations of four feature representations, three algorithms and k=2…10 were run. Each had 100 fixed-transform 80% subsampling stability repetitions; all 10,800 repeats were valid. Selection preserves the historical mean-rank criterion over silhouette, Davies–Bouldin, Calinski–Harabasz and stability ARI, excluding minimum cluster sizes below three. The original k=2…6 and extended k=2…10 searches are both reported. Selection is based on X only and never on failure labels. A silhouette-only result is secondary.
""")
    d = read("clustering/clustering_selected_solutions.csv")
    d = d[(d.selection_criterion == "historical_composite_rank") & d.scope.isin(["X3_dimensionless", "X3_historical", "legacy_X1_X2_pooled"])]
    parts.append(markdown(d[["scope", "k_range", "feature_set", "algorithm", "k", "silhouette", "stability_ARI_mean", "NMI_campaign_descriptive", "NMI_failure", "CMI_failure_p_within_campaign", "CMI_p_Holm_selected_solutions"]]))
    parts.append("""
For the new X3 set, KMeans with four clusters is selected in both search windows. Its silhouette is 0.296645 and stability ARI 0.790017. NMI with campaign is 0.599323. Conditional mutual information with failure mode is 0.101804 nats. Among 19,999 within-campaign permutations, raw conditional-MI p is 0.02270, but Holm-adjusted p over seven distinct selected solutions is 0.13620. The corresponding pooled-NMI restricted p is 1.00000. Thus the exploratory analysis does not establish failure-mode information independent of campaign across the reported selection family.

The original pooled X1/X2 mean-rank search selects Ward on X2 with k=6 for the original range, but GMM on X2 with k=10 for the extended range. Campaign NMI increases from 0.715533 to 0.858203. This dependence on the expanded search boundary is disclosed; the latter solution is not presented as a uniquely discovered set of physical regimes.

Study NMI/AMI/ARI are descriptive. Permuting campaign labels within campaign cannot test a cluster–campaign association because it leaves the labels unchanged. The actual inferential permutation is of failure mode within campaign, preserving all campaign class totals. The same permutation vectors are shared across selected solutions, with p=(1+exceedances)/(19999+1). Full outputs: `clustering/clustering_all_solutions.csv`, `clustering/clustering_stability_repeats.csv`, `clustering/clustering_selected_solutions.csv`, and `clustering/clustering_restricted_associations.csv`.

## 8. Error heterogeneity adjusted for observed design

For each mechanics implementation, the response is log(Vf_exp/Vf_pred). Strictly non-positive predictions are excluded, without a pseudocount. Unadjusted and adjusted random-intercept models use exactly the same remaining rows for each benchmark. The adjusted fixed effects are WC, standardized log(d) and standardized a/d; campaign has a random intercept. Both models use REML. ICC is campaign variance divided by total residual-plus-campaign variance. The original ANOVA ICC is retained as a separate descriptive continuity measure, not confused with the REML estimate.
""")
    d = read("mixed_effects/mixed_effects_ICC.csv")
    p = d.pivot(index="model", columns="specification", values="ICC").reset_index()
    info = d[d.specification.eq("unadjusted")][["model", "n_used", "n_campaigns_used", "anova_unadjusted_ICC_same_subset"]]
    parts.append(markdown(info.merge(p, on="model")))
    parts.append("""
ACI excludes 11 zero predictions: all nine specimens in S1 and both specimens in S7. Its log-ratio analysis therefore uses 42 specimens from exactly six campaigns: S2, S3, S4, S5, S6 and S8. The other benchmarks use all 53 specimens from eight campaigns. This count is checked by joining on row_id.

Adjustment does not remove campaign dependence. The ICC ratio increases for fib, Chen–Teng and Alzate because both variance components change after adjustment; a rising ratio is not a claim that adjustment causes more error. With few, strongly confounded campaigns, these REML components are descriptive. They do not isolate a causal contribution of unmeasured campaign factors. All selected base fits converged with full fixed-design rank; optimizer alternatives and warnings are archived, and fixed-effect standard errors are descriptive rather than small-sample calibrated tests. Sources: `mixed_effects/mixed_effects_ICC.csv`, `mixed_effects_fixed_coefficients.csv`, `mixed_effects_excluded_records.csv`, and `mixed_effects_optimizer_attempts.json`.

## 9. Property conventions, harmonization sensitivities and heterogeneity

Seven documented input scenarios were propagated through all four mechanics implementations and through the same unadjusted/adjusted mixed-effects analysis. The S8 cube-to-cylinder factors 0.75, 0.80 and 0.85 are explicitly assumed sensitivities, not measured conversions. S5 source reconciliation is a separate scenario; the frozen dataset remains identifiable. The 1-mm FRP equivalent-resultant representation changes the separate thickness/modulus/strength conventions while preserving the physical resultants used by the benchmark equations.
""")
    eta = read("harmonization/input_and_log_error_eta_squared.csv")
    eta = eta[eta.quantity.isin(["fc_MPa", "ffu_MPa", "Ef_GPa", "rho_s", "frp_rigidity_fc"])]
    parts.append(markdown(eta.pivot(index="scenario", columns="quantity", values="eta_squared_campaign").reset_index(), digits=6))
    icc = read("harmonization/all_scenario_adjusted_ICC.csv")
    parts.append("\nAdjusted random-intercept ICC by input scenario:\n\n" + markdown(icc[icc.specification.eq("design_adjusted")].pivot(index="scenario", columns="model", values="ICC").reset_index(), digits=6))
    parts.append("""
Between-campaign eta-squared is a different quantity from the error ICC: it is the fraction of a variable's total sum of squares attributable to campaign means. The strong concrete-strength campaign encoding persists after the stated sensitivities. The FRP representation change reduces campaign eta-squared for modulus and strength, while leaving the dimensionless rigidity and all mechanics predictions/ICC unchanged to numerical precision. This demonstrates a convention effect without inventing new coupon measurements. All 56 REML fits (seven scenarios × four benchmarks × two specifications) converged; selected solutions had no warnings or boundary flags. Predictions were independently reconstructed and checked against the mechanics agent's archived scenario predictions, and overlapping eta-squared calculations agree.

Sources: `harmonization/input_and_log_error_eta_squared.csv`, `harmonization/all_scenario_adjusted_ICC.csv`, `harmonization/ICC_change_from_frozen.csv`, and `harmonization/harmonization_inference_manifest.json`. The separate ML scenario results are in the model engine's outputs and require their own manuscript integration.

## 10. Figures and result traceability

Regenerated statistical figures are `figures/regression_protocol_intervals.pdf`, `figures/classification_protocol_intervals.pdf`, and `clustering/clustering_X3_PCA.pdf`, with corresponding PNG files. Protocol plots display candidate-specific paired intervals; they do not use candidate spread as uncertainty. The X3 PCA figure is a visualization of the already fitted clusters, not a separate selection criterion. S4 uses an open black diamond and S8 a filled pink star; campaign identity remains interpretable in monochrome. Numeric coordinates, labels, counts and figure source metadata are exported alongside the figures.

The scripts preserve full-precision source values; manuscript rounding should occur only at presentation. A difference must be rounded from its unrounded source rather than obtained by subtracting rounded displayed means. All regression R² values in the parent engine are computed on the inverse-transformed kN scale unless explicitly labeled target-space statistics.

## 11. Reviewer-point completion map for this statistical work

| Reviewer point | Executed contribution | Remaining integration or qualification |
| --- | --- | --- |
| R1 major 2 | Paired raw/corrected ML and four mechanics effects, intervals and full rankings | Insert the complete main/supplement tables and revised interpretation of provenance |
| R1 major 3 | All-candidate random/LOSO sensitivity on 331 rows and 49 groups, shared group bootstrap | Pair with the independent retained/excluded data audit; call it unverified-compilation sensitivity |
| R1 major 4 | Per-candidate, correlated median, and dummy-adjusted campaign intervals | Use eight-campaign coverage limitation in Methods and Discussion |
| R1 major 5 | Dimensionless-target and scale-free error uncertainty tables | Parent's normalized training experiment supplies the actual models and grid |
| R1 major 6; R2 major 9 | All 14 fixed new hybrids and nested selection inferred from complete reruns | Replace unverifiable selected historical hybrid rows; disclose new inventory |
| R1 major 8 | Input and error heterogeneity for source/assumption/convention scenarios | Keep assumed cube factors distinct from measured harmonization; integrate parent ML results |
| R1 major 9 | WC/log-size/a-d adjusted campaign-random-effect log-error models | Do not causally attribute remaining ICC to unrecorded factors |
| R1 major 10; R2 major 7 | Complete new dimensionless X3 clustering, conditional failure tests, corrected interpretation | Remove independent physical-regime claims from abstract/conclusions |
| R1 major 11; R2 major 2 | Fair train-only rule comparison, paired intervals, actual no-S8 retraining | Present fixed retrospective rule as exploratory and disclose only seven rupture events without S8 |
| R1 minor 2 | ACI zeros, excluded IDs and correct 42-row/six-campaign analysis | Replace any inconsistent earlier count or undefined-log treatment |
| R1 minor 5; R2 major 6 | Within-campaign classification permutation and clustering conditional tests | Retire globally shuffled historical p-values; classify tests' limited hypotheses precisely |
| R2 major 3 | Original and expanded cluster search reported; raw/corrected descriptive rank sensitivity | Supervised X2 and nested candidate selection are implemented by the parent engine |
| R2 major 5 | Exact probability-weighted campaign resampling, paired contrasts, no sign-probability p-value | State unresolved comparisons and small-number-of-campaigns limitation |
| R2 major 12 | Candidate gap and median gap relative to the dummy | Separate target shift from excess model optimism |

These are completed computations, not a claim that every editorial requirement has been closed. Final Word documents, point-specific page references, bibliography checks, primary-report reconciliation decisions and release publication are coordinated by the parent integration process.

## 12. Reproduction commands

Run from the revision's parent directory with the pinned revision environment. Required input data and model predictions must already exist; no downloads or package updates occur in these scripts.

```bash
python scientific_revision/inference/run_clustering.py --jobs 2
python scientific_revision/inference/run_mixed_effects.py
python scientific_revision/inference/summarize_revision.py --scenarios verified53 raw53 verified_without_S8 broad331 hybrids_verified53
python scientific_revision/inference/harmonization_inference.py
python scientific_revision/inference/mechanics_provenance_inference.py
python scientific_revision/inference/make_inference_figures.py
python scientific_revision/inference/build_inference_report.py
```

`run_clustering.py` verifies cached solution configurations against data/code fingerprints before resuming. Store changed inputs or configurations in a new output directory. The unified environment used Python 3.12.16, NumPy 2.3.5, pandas 2.2.3, SciPy 1.17.0, scikit-learn 1.8.0 and statsmodels 0.15.0. The parent environment lock also includes the training packages. Package versions must not be silently upgraded when reproducing these results.
""")
    out = ROOT / "INFERENCE_RESULTS_FOR_MANUSCRIPT.md"
    out.write_text("\n\n".join(parts))
    print(out)
    print("words", len(out.read_text().split()))


if __name__ == "__main__":
    build()

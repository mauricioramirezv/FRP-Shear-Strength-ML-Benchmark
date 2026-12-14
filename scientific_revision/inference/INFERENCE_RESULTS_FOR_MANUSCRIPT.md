# Computed inference results for manuscript integration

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


| scenario | task | target | scope | contrast | estimate | interval_low | interval_high |
| --- | --- | --- | --- | --- | --- | --- | --- |
| verified53 | classification | class | non_dummy_fixed_candidates | median_protocol_optimism | 0.3371 | 0.0006 | 0.5652 |
| verified53 | classification | class | non_dummy_fixed_candidates | median_protocol_optimism_minus_dummy_gap | 0.3371 | 0.0006 | 0.5652 |
| verified53 | classification | class | fixed_candidates_including_dummy | median_protocol_optimism | 0.3229 | 0.0000 | 0.5500 |
| verified53 | classification | class | fixed_candidates_including_dummy | median_protocol_optimism_minus_dummy_gap | 0.3229 | 0.0000 | 0.5500 |
| verified53 | regression | dimensionless | non_dummy_fixed_candidates | median_protocol_optimism | 13.3288 | 3.6622 | 22.7691 |
| verified53 | regression | dimensionless | non_dummy_fixed_candidates | median_protocol_optimism_minus_dummy_gap | 9.9105 | -1.2772 | 20.0293 |
| verified53 | regression | dimensionless | fixed_candidates_including_dummy | median_protocol_optimism | 13.2153 | 4.0818 | 20.9925 |
| verified53 | regression | dimensionless | fixed_candidates_including_dummy | median_protocol_optimism_minus_dummy_gap | 9.7970 | -0.5040 | 18.1983 |
| verified53 | regression | kN | non_dummy_fixed_candidates | median_protocol_optimism | 16.4085 | 2.3522 | 33.1602 |
| verified53 | regression | kN | non_dummy_fixed_candidates | median_protocol_optimism_minus_dummy_gap | 9.7049 | -2.1761 | 25.4980 |
| verified53 | regression | kN | fixed_candidates_including_dummy | median_protocol_optimism | 15.0333 | 2.7083 | 28.4586 |
| verified53 | regression | kN | fixed_candidates_including_dummy | median_protocol_optimism_minus_dummy_gap | 8.3297 | -1.0245 | 20.7941 |
| broad331 | classification | class | non_dummy_fixed_candidates | median_protocol_optimism | 0.0942 | 0.0189 | 0.1832 |
| broad331 | classification | class | non_dummy_fixed_candidates | median_protocol_optimism_minus_dummy_gap | 0.0942 | 0.0189 | 0.1832 |
| broad331 | classification | class | fixed_candidates_including_dummy | median_protocol_optimism | 0.0931 | 0.0125 | 0.1753 |
| broad331 | classification | class | fixed_candidates_including_dummy | median_protocol_optimism_minus_dummy_gap | 0.0931 | 0.0125 | 0.1753 |
| broad331 | regression | kN | non_dummy_fixed_candidates | median_protocol_optimism | 6.7683 | 3.5592 | 8.8440 |
| broad331 | regression | kN | non_dummy_fixed_candidates | median_protocol_optimism_minus_dummy_gap | 5.8478 | 2.8779 | 7.8007 |
| broad331 | regression | kN | fixed_candidates_including_dummy | median_protocol_optimism | 5.0898 | 2.6041 | 7.0762 |
| broad331 | regression | kN | fixed_candidates_including_dummy | median_protocol_optimism_minus_dummy_gap | 4.1694 | 1.8755 | 6.1682 |


Sources: `model_inference/verified53_protocol_medians.csv`, `model_inference/broad331_protocol_medians.csv`. All individual candidate gaps and dummy-adjusted gaps are in the adjacent `*_protocol_candidates.csv` files. The verified sample's random-versus-LOSO difference is partly attributable to the dummy's target-distribution shift. The broader compilation also shows a positive median gap; its different magnitude demonstrates that the eight-campaign estimate is not a universal correction factor.

## 3. What the 29 corrected cells change

The provenance comparison reruns identical pipelines on raw and corrected values for the same 53 rows. No measured Vf or failure-mode label is changed. This is an input-correction experiment, not a comparison between different retained subsets. Negative regression differences indicate lower error after correction. The complete tables include every candidate, both protocols and both regression targets.


| task | target | candidate | raw_metric | corrected_metric | estimate | interval_low | interval_high |
| --- | --- | --- | --- | --- | --- | --- | --- |
| classification | class | Logistic_small__small | 0.7721 | 0.7721 | 0.0000 | 0.0000 | 0.0000 |
| classification | class | NestedSelection | 0.5413 | 0.5413 | 0.0000 | 0.0000 | 0.0000 |
| classification | class | RandomForest__X1 | 0.5269 | 0.5019 | -0.0250 | -0.0938 | 0.0000 |
| classification | class | RandomForest__X2_fold | 0.5654 | 0.5904 | 0.0250 | 0.0000 | 0.0682 |
| regression | kN | ElasticNet__X1 | 35.7750 | 35.0009 | -0.7741 | -2.9259 | 0.6255 |
| regression | kN | NestedSelection | 42.8497 | 41.5630 | -1.2867 | -4.7501 | 1.0717 |
| regression | kN | RandomForest__X1 | 36.4446 | 36.9037 | 0.4592 | -0.2576 | 1.1998 |
| regression | kN | RandomForest__X2_fold | 48.1019 | 49.3608 | 1.2589 | -0.3511 | 3.6832 |


The deterministic mechanics implementations were also rerun on raw versus corrected inputs:

| candidate | raw_metric | corrected_metric | estimate | interval_low | interval_high |
| --- | --- | --- | --- | --- | --- |
| ACI | 41.6258 | 37.0460 | -4.5798 | -11.6465 | 0.0000 |
| Alzate | 32.7317 | 31.3555 | -1.3762 | -4.2132 | 0.1067 |
| ChenTeng | 24.6170 | 27.9071 | 3.2901 | -0.2755 | 12.4149 |
| fib14 | 37.7681 | 37.6917 | -0.0764 | -4.6629 | 5.7171 |


The effect is not uniformly beneficial. Chen–Teng's MAE increases after correction, while ACI's decreases. Random forest X1 changes little. Correct provenance is necessary for reproducibility and correct physical interpretation, but does not guarantee lower prediction error on a small finite sample.

Regression descriptive rankings retain the historical mean of MAE, RMSE and reversed R² ranks, with minimum ranks for ties. They are reported for sensitivity only; they are never used to select a model using an outer test campaign. Random forest X1 remains first under this descriptive aggregate, while gradient boosting X2 moves from eighth to fourth and random forest X2 moves from sixth to eighth. All rank changes, including ties, are exported in `model_inference/raw_corrected_rank_changes.csv`. Complete scores are in `raw_corrected_all_rankings.csv`; metric-specific ranks also accompany each paired-effect table.

## 4. Mechanics comparisons, selection and scale-free error

The following estimates use the new unified-environment predictions. They supersede the older transcribed values and do not constitute exact reproduction of a different historical grid. Values are MAE in kN unless specified otherwise.


| candidate | estimate | interval_low | interval_high |
| --- | --- | --- | --- |
| ACI | 37.0460 | 20.7200 | 52.8610 |
| Alzate | 31.3555 | 13.1852 | 49.9460 |
| ChenTeng | 27.9071 | 15.0084 | 43.4401 |
| Dummy__X1 | 53.0422 | 36.3497 | 70.2140 |
| ElasticNet__X1 | 35.0009 | 15.5643 | 55.2240 |
| NestedSelection | 41.5630 | 20.9252 | 59.6104 |
| RandomForest__X1 | 36.9037 | 20.4971 | 52.6646 |
| fib14 | 37.6917 | 19.0879 | 53.8597 |


Paired differences versus Chen–Teng (candidate minus reference):

| candidate | estimate | interval_low | interval_high |
| --- | --- | --- | --- |
| ACI | 9.1389 | -8.2141 | 19.2008 |
| Alzate | 3.4484 | -9.0954 | 13.7029 |
| ChenTeng | 0.0000 | 0.0000 | 0.0000 |
| Dummy__X1 | 25.1351 | 11.0258 | 35.9075 |
| ElasticNet__X1 | 7.0938 | -8.9584 | 21.6009 |
| NestedSelection | 13.6560 | -4.9080 | 28.4057 |
| RandomForest__X1 | 8.9966 | -8.5479 | 22.1050 |
| fib14 | 9.7846 | -3.0220 | 19.9700 |


The RF-X1 versus Chen–Teng comparison remains unresolved: the paired interval includes differences favouring either model. Chen–Teng has a lower point MAE, which is a descriptive finding. Selecting among candidates within inner folds yields MAE 41.5630 kN. Its difference from the median dummy is −11.4791 kN [−30.2733, +5.6198], so these data do not establish that the selection pipeline improves on that baseline. Replacing this with the best outer-ranked candidate would omit selection uncertainty.

Equal-campaign weighting reduces the influence of campaign size. Macro campaign MAE is 30.0371 kN for Chen–Teng, 29.8349 for Alzate, and 35.1140 for RF-X1. The RF-X1 minus Chen–Teng macro difference is +5.0769 kN [−10.5839, +19.1613]; Alzate minus Chen–Teng is −0.2021 [−12.6670, +11.7123]. The source table is `model_inference/verified53/regression_kN_mechanics/LOSO_macro_campaign_MAE_intervals.csv`.

The new dimensionless training target is q = 1000 Vf/(bw d fc), with Vf in kN, lengths in mm and fc in MPa. Training/tuning occurs in q space; predictions are transformed back to kN for common engineering evaluation. Scale-free MAE is mean absolute error in q. It is computed on the same out-of-campaign predictions and does not use a fitted target-range normalizer.


| training_target | candidate | MAE_kN | MAE_q | interval_low | interval_high |
| --- | --- | --- | --- | --- | --- |
| kN | Alzate | 31.355454 | 0.020235 | 0.014085 | 0.026339 |
| kN | ChenTeng | 27.907087 | 0.017271 | 0.013875 | 0.020061 |
| kN | Dummy__X1 | 53.042170 | 0.074190 | 0.027521 | 0.139521 |
| kN | ElasticNet__X1 | 35.000933 | 0.023006 | 0.013884 | 0.033050 |
| kN | NestedSelection | 41.563049 | 0.031045 | 0.017046 | 0.046843 |
| kN | RandomForest__X1 | 36.903713 | 0.033577 | 0.018356 | 0.050811 |
| kN | Ridge__X1 | 37.206588 | 0.035106 | 0.019024 | 0.053258 |
| dimensionless | Alzate | 31.355454 | 0.020235 | 0.014085 | 0.026339 |
| dimensionless | ChenTeng | 27.907087 | 0.017271 | 0.013875 | 0.020061 |
| dimensionless | Dummy__X1 | 41.272660 | 0.025505 | 0.019478 | 0.030831 |
| dimensionless | ElasticNet__X1 | 40.449228 | 0.024715 | 0.017687 | 0.031794 |
| dimensionless | NestedSelection | 40.013101 | 0.027408 | 0.018303 | 0.037452 |
| dimensionless | RandomForest__X1 | 36.384596 | 0.028067 | 0.018184 | 0.038444 |
| dimensionless | Ridge__X1 | 33.348810 | 0.023649 | 0.016500 | 0.030505 |


The physical benchmarks do not retrain, so their entries are identical across training-target blocks. The dimensionless dummy is a distinct predictor after transformation back to kN. Normalization changes both the baseline and model ranking; it does not establish general superiority of machine learning. Full paired dimensionless-error contrasts are exported in each target's `dimensionless_errors_vs_ChenTeng` folder.

## 5. Wrapping rule, reduced logistic model and removing S8

The retrospective fixed rule and the rule learned only from each outer training set are reported separately. The latter searches the eight binary mappings of S/U/C to the two failure modes using training labels only, with fixed tie-breaking. The reduced logistic comparator uses wrapping configuration and fibre angle, with regularization selected inside each training fold. The former 17-predictor logistic comparator is not used to establish the revised finding.


| scenario | candidate | estimate | interval_low | interval_high | undefined_probability |
| --- | --- | --- | --- | --- | --- |
| verified53 | Dummy__X1 | 0.500000 | 0.500000 | 0.500000 | 0.000391 |
| verified53 | Logistic_small__small | 0.772115 | 0.453659 | 0.931818 | 0.000391 |
| verified53 | NestedSelection | 0.541346 | 0.333333 | 0.825059 | 0.000391 |
| verified53 | Rule_fixed_exploratory | 0.847115 | 0.555556 | 0.976190 | 0.000391 |
| verified53 | Rule_training_only | 0.847115 | 0.555556 | 0.976190 | 0.000391 |
| verified53 | XGBoost__X2_fold | 0.491346 | 0.302778 | 0.758929 | 0.000391 |
| verified_without_S8 | Dummy__X1 | 0.500000 | 0.500000 | 0.500000 | 0.002656 |
| verified_without_S8 | Logistic_small__small | 0.598214 | 0.357143 | 0.800000 | 0.002656 |
| verified_without_S8 | NestedSelection | 0.526786 | 0.250000 | 0.700000 | 0.002656 |
| verified_without_S8 | Rule_fixed_exploratory | 0.748214 | 0.500000 | 0.963415 | 0.002656 |
| verified_without_S8 | Rule_training_only | 0.673214 | 0.500000 | 0.892857 | 0.002656 |
| verified_without_S8 | XGBoost__X2_fold | 0.673214 | 0.366667 | 0.900000 | 0.002656 |


With all 53 specimens, the training-only and fixed rules both achieve BA 0.847115; the reduced logistic achieves 0.772115. The paired rule-minus-logistic difference is +0.075 [0, 0.204545]. Removing and retraining without S8 reduces the training-only rule to 0.673214, the fixed retrospective rule to 0.748214 and the reduced logistic to 0.598214. The training-only rule minus reduced logistic is +0.075 [0, 0.200000]. These conditional composition intervals contain zero and do not establish a transferable advantage. The fixed rule's stronger performance after S8 removal is not a fair substitute for the train-only comparator.

Classification resampling omits probability mass 0.000391 with eight campaigns and 0.002656 with seven because both classes are not present. The actual excluded mass is retained at full precision in the CSVs. Full retraining without S8 and simple evaluation-only omission are separate directories/outputs.

The independently executed restricted permutation test of the pre-specified reduced logistic pipeline retunes C within each outer/inner split for every label permutation. Its source is `../permutation/final1999/permutation_summary.json`: observed BA 0.772115, 41 exceedances (including ties) among 1,999 within-campaign permutations, p=(41+1)/(1999+1)=0.021. Single-class campaigns S1, S3, S7 and S8 remain unchanged. This inference applies to the reduced comparator, not to a globally selected winner among all classifiers. The historical specimen-wise permutation p-value must be removed.

## 6. Reconstructed and fully rerun hybrids

All 14 fixed hybrid configurations and the separately nested hybrid-selection pipeline were executed in the unified environment. The fixed inventory is four effective-strain learners, five Chen–Teng residual learners and five Alzate residual learners; residual families include a dummy correction. This is a documented new analysis inventory, not a claim that unrecovered historical configurations have been reproduced. Every row is reported, including poor results.


| candidate | estimate | interval_low | interval_high |
| --- | --- | --- | --- |
| Alzate__Dummy__X3_dimensionless | 31.5347 | 14.4345 | 48.8849 |
| Alzate__ElasticNet__X3_dimensionless | 130.7985 | 24.2712 | 275.8262 |
| Alzate__GradientBoosting__X3_dimensionless | 32.8080 | 18.1430 | 46.9745 |
| Alzate__RandomForest__X3_dimensionless | 32.5834 | 18.2718 | 47.6988 |
| Alzate__Ridge__X3_dimensionless | 33.2413 | 15.8448 | 50.4749 |
| ChenTeng__Dummy__X3_dimensionless | 32.5066 | 15.0173 | 53.0533 |
| ChenTeng__ElasticNet__X3_dimensionless | 47.8248 | 20.7861 | 74.6081 |
| ChenTeng__GradientBoosting__X3_dimensionless | 42.0298 | 21.0809 | 64.6873 |
| ChenTeng__RandomForest__X3_dimensionless | 38.6710 | 21.7818 | 56.6824 |
| ChenTeng__Ridge__X3_dimensionless | 36.4470 | 18.7682 | 54.0458 |
| HybridNestedSelection | 32.5066 | 15.0173 | 53.0533 |
| effective_strain__ElasticNet__X3_dimensionless | 57.6083 | 26.5202 | 89.1337 |
| effective_strain__GradientBoosting__X3_dimensionless | 47.4407 | 25.8301 | 65.9012 |
| effective_strain__RandomForest__X3_dimensionless | 54.6622 | 28.0864 | 80.2038 |
| effective_strain__Ridge__X3_dimensionless | 50.7422 | 26.0423 | 69.0985 |


Hybrid nested selection returns MAE 32.5066 kN and coincides with the Chen–Teng plus residual-dummy prediction vector. Its paired difference from Chen–Teng is +4.5995 kN [−1.8422, +11.6999]. Alzate plus random forest yields 32.5834 kN and Alzate plus gradient boosting 32.8080; their paired differences from Chen–Teng are +4.6764 [−4.4800, +14.2774] and +4.9009 [−5.7301, +12.5405]. No hybrid superiority is established. The table must replace transcribed unverifiable hybrid rows; the original historical values may remain only in a clearly identified provenance archive.

## 7. Dimensionless clustering and campaign confounding

The historical X3 set was not wholly dimensionless: rho_f Ef/fc^(2/3) has stress^(1/3) units and log(d) depends on the reference unit. It is retained as a historical sensitivity. The new X3 set uses rho_f Ef/fc, Lmax/Le, rho_sv fvy/fc, a/d, hf/d, wf/sf, fibre angle in radians, ffu/Ef, d/bw and WC. All reinforcement ratios stored as percentages are converted to fractions; Ef is expressed in MPa. For fully wrapped specimens Lmax/Le is an extended geometric descriptor, not the governing rupture capacity equation. Exact formulas and conventions are in `features_x3.py`.

All 108 combinations of four feature representations, three algorithms and k=2…10 were run. Each had 100 fixed-transform 80% subsampling stability repetitions; all 10,800 repeats were valid. Selection preserves the historical mean-rank criterion over silhouette, Davies–Bouldin, Calinski–Harabasz and stability ARI, excluding minimum cluster sizes below three. The original k=2…6 and extended k=2…10 searches are both reported. Selection is based on X only and never on failure labels. A silhouette-only result is secondary.


| scope | k_range | feature_set | algorithm | k | silhouette | stability_ARI_mean | NMI_campaign_descriptive | NMI_failure | CMI_failure_p_within_campaign | CMI_p_Holm_selected_solutions |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| X3_historical | 2-6 | X3_historical | GMM | 4 | 0.3075 | 0.7852 | 0.5848 | 0.0652 | 0.0227 | 0.1362 |
| X3_historical | 2-10 | X3_historical | GMM | 4 | 0.3075 | 0.7852 | 0.5848 | 0.0652 | 0.0227 | 0.1362 |
| X3_dimensionless | 2-6 | X3_dimensionless | KMeans | 4 | 0.2966 | 0.7900 | 0.5993 | 0.0807 | 0.0227 | 0.1362 |
| X3_dimensionless | 2-10 | X3_dimensionless | KMeans | 4 | 0.2966 | 0.7900 | 0.5993 | 0.0807 | 0.0227 | 0.1362 |
| legacy_X1_X2_pooled | 2-6 | X2_historical | Agglomerative_Ward | 6 | 0.3483 | 0.8357 | 0.7155 | 0.1831 | 0.0533 | 0.1599 |
| legacy_X1_X2_pooled | 2-10 | X2_historical | GMM | 10 | 0.4543 | 0.8303 | 0.8582 | 0.1942 | 0.0533 | 0.1599 |


For the new X3 set, KMeans with four clusters is selected in both search windows. Its silhouette is 0.296645 and stability ARI 0.790017. NMI with campaign is 0.599323. Conditional mutual information with failure mode is 0.101804 nats. Among 19,999 within-campaign permutations, raw conditional-MI p is 0.02270, but Holm-adjusted p over seven distinct selected solutions is 0.13620. The corresponding pooled-NMI restricted p is 1.00000. Thus the exploratory analysis does not establish failure-mode information independent of campaign across the reported selection family.

The original pooled X1/X2 mean-rank search selects Ward on X2 with k=6 for the original range, but GMM on X2 with k=10 for the extended range. Campaign NMI increases from 0.715533 to 0.858203. This dependence on the expanded search boundary is disclosed; the latter solution is not presented as a uniquely discovered set of physical regimes.

Study NMI/AMI/ARI are descriptive. Permuting campaign labels within campaign cannot test a cluster–campaign association because it leaves the labels unchanged. The actual inferential permutation is of failure mode within campaign, preserving all campaign class totals. The same permutation vectors are shared across selected solutions, with p=(1+exceedances)/(19999+1). Full outputs: `clustering/clustering_all_solutions.csv`, `clustering/clustering_stability_repeats.csv`, `clustering/clustering_selected_solutions.csv`, and `clustering/clustering_restricted_associations.csv`.

## 8. Error heterogeneity adjusted for observed design

For each mechanics implementation, the response is log(Vf_exp/Vf_pred). Strictly non-positive predictions are excluded, without a pseudocount. Unadjusted and adjusted random-intercept models use exactly the same remaining rows for each benchmark. The adjusted fixed effects are WC, standardized log(d) and standardized a/d; campaign has a random intercept. Both models use REML. ICC is campaign variance divided by total residual-plus-campaign variance. The original ANOVA ICC is retained as a separate descriptive continuity measure, not confused with the REML estimate.


| model | n_used | n_campaigns_used | anova_unadjusted_ICC_same_subset | design_adjusted | unadjusted |
| --- | --- | --- | --- | --- | --- |
| ACI | 42 | 6 | 0.4232 | 0.4725 | 0.4908 |
| fib14 | 53 | 8 | 0.3999 | 0.6475 | 0.4582 |
| ChenTeng | 53 | 8 | 0.4006 | 0.5680 | 0.4281 |
| Alzate | 53 | 8 | 0.5087 | 0.7334 | 0.5996 |


ACI excludes 11 zero predictions: all nine specimens in S1 and both specimens in S7. Its log-ratio analysis therefore uses 42 specimens from exactly six campaigns: S2, S3, S4, S5, S6 and S8. The other benchmarks use all 53 specimens from eight campaigns. This count is checked by joining on row_id.

Adjustment does not remove campaign dependence. The ICC ratio increases for fib, Chen–Teng and Alzate because both variance components change after adjustment; a rising ratio is not a claim that adjustment causes more error. With few, strongly confounded campaigns, these REML components are descriptive. They do not isolate a causal contribution of unmeasured campaign factors. All selected base fits converged with full fixed-design rank; optimizer alternatives and warnings are archived, and fixed-effect standard errors are descriptive rather than small-sample calibrated tests. Sources: `mixed_effects/mixed_effects_ICC.csv`, `mixed_effects_fixed_coefficients.csv`, `mixed_effects_excluded_records.csv`, and `mixed_effects_optimizer_attempts.json`.

## 9. Property conventions, harmonization sensitivities and heterogeneity

Seven documented input scenarios were propagated through all four mechanics implementations and through the same unadjusted/adjusted mixed-effects analysis. The S8 cube-to-cylinder factors 0.75, 0.80 and 0.85 are explicitly assumed sensitivities, not measured conversions. S5 source reconciliation is a separate scenario; the frozen dataset remains identifiable. The 1-mm FRP equivalent-resultant representation changes the separate thickness/modulus/strength conventions while preserving the physical resultants used by the benchmark equations.


| scenario | Ef_GPa | fc_MPa | ffu_MPa | frp_rigidity_fc | rho_s |
| --- | --- | --- | --- | --- | --- |
| FRP_1mm_equivalent_resultant_representation | 0.331101 | 0.957045 | 0.351203 | 0.399854 | 0.958091 |
| S5_source_and_S8_factor80_ASSUMED | 0.444348 | 0.941856 | 0.960988 | 0.411072 | 0.958091 |
| S5_source_sensitivity | 0.444348 | 0.952823 | 0.960988 | 0.416466 | 0.958091 |
| S8_cube_factor_75_ASSUMED | 0.444348 | 0.945439 | 0.960988 | 0.393354 | 0.958091 |
| S8_cube_factor_80_ASSUMED | 0.444348 | 0.946806 | 0.960988 | 0.394963 | 0.958091 |
| S8_cube_factor_85_ASSUMED | 0.444348 | 0.948899 | 0.960988 | 0.396392 | 0.958091 |
| frozen_as_reported | 0.444348 | 0.957045 | 0.960988 | 0.399854 | 0.958091 |


Adjusted random-intercept ICC by input scenario:

| scenario | ACI | Alzate | ChenTeng | fib14 |
| --- | --- | --- | --- | --- |
| FRP_1mm_equivalent_resultant_representation | 0.472453 | 0.733353 | 0.568040 | 0.647533 |
| S5_source_and_S8_factor80_ASSUMED | 0.472453 | 0.722921 | 0.558043 | 0.640238 |
| S5_source_sensitivity | 0.472453 | 0.733125 | 0.558043 | 0.640238 |
| S8_cube_factor_75_ASSUMED | 0.472453 | 0.720808 | 0.568040 | 0.647533 |
| S8_cube_factor_80_ASSUMED | 0.472453 | 0.723219 | 0.568040 | 0.647533 |
| S8_cube_factor_85_ASSUMED | 0.472453 | 0.725709 | 0.568040 | 0.647533 |
| frozen_as_reported | 0.472453 | 0.733353 | 0.568040 | 0.647533 |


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

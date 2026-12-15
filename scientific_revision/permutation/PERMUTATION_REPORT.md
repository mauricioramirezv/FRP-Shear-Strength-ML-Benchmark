# Restricted label permutation test of the small logistic pipeline

The completed test used 1,999 Monte Carlo permutations within `paper_ref`, independently retaining every campaign's number of rupture and debonding labels. It targets the explicitly specified logistic pipeline containing wrapping configuration and fibre angle, not the best classifier selected from the entire model catalogue.

## Result

| Quantity | Value |
|---|---:|
| Specimens / campaigns | 53 / 8 |
| Observed pooled LOSO balanced accuracy | 0.7721153846 |
| Restricted permutations | 1,999 |
| Null statistics at least as large, including ties | 41 |
| Plus-one Monte Carlo p-value | 0.021 |
| Minimum attainable p-value | 0.0005 |
| Null mean balanced accuracy | 0.5675996652 |
| Null standard deviation | 0.1678587607 |
| Null 2.5th / 97.5th percentiles | 0.3384615385 / 0.7586538462 |
| Distinct label vectors sampled | 1,989 |
| Possible conditional label vectors | 197,120 |

The p-value is `(41+1)/(1999+1)`. The null percentile range is a description of the randomization distribution, not a confidence interval for the observed classifier's performance.

## Procedure and reproducibility

The pipeline uses a fixed S/U/C vocabulary with S as reference, two wrapping indicator columns, and fibre angle scaled by the applicable training mean and population SD. Logistic regression uses the liblinear solver and training-dependent balanced class weights. C is selected from `[0.1, 1, 10]` by pooled inner five-group-fold balanced accuracy, separately for every outer LOSO fold and again for every permuted dataset. This includes the full nested tuning step; the observed-data C values are not reused under the null.

Fixed predictor preprocessing matrices are cached because they depend only on training X and the fixed group partition. Outcome-dependent class weights, logistic coefficients, predictions and C selection are recomputed for every fit. One-class training uses the observed training class as a constant prediction. Fit seed is 20261001. Each permutation index uses NumPy `default_rng(SeedSequence([20261214, index]))` so that execution order or worker count cannot change its labels.

The script is `restricted_logistic_permutation.py`. All primary results are under `final1999/`: frozen protocol and environment versions, campaign label composition, row IDs in every fold, observed predictions, selected C values, all null scores, SHA256 hashes and packed bit vectors for permuted labels and held-out predictions, and the summary JSON. The `smoke/` subdirectory is a preflight only; it is not the scientific result.

## Independent verification

The observed predictions match the unified engine's `Logistic_small__small` LOSO result exactly for all 53 specimens. The eight chosen C values and inner scores also match. `data/audit_revision_outputs.py` independently decoded all 1,999 label/prediction vectors, reproduced their random seeds, checked every within-campaign count, recomputed every BA, and confirmed the plus-one p-value. The matched observed records are in `final1999/independent_vs_engine_observed.csv`; machine-readable verification is in `data/audit/independent_output_audit.json`.

## Interpretation

The test supplies evidence against the restricted null of no relationship between the specified predictors and failure mode within exchangeable specimens of each campaign. It conditions on the campaign class composition. S1, S3, S7 and S8 contain only one class and therefore cannot change under this permutation. Their contributions remain in every statistic. It does not test an unconditional across-campaign chance baseline, and it does not establish superiority over the wrapping rule or other candidate classifiers.

Any later evidence-driven change to failure labels requires a separately identified sensitivity analysis and a new test on that version. The result here refers exactly to the frozen historical 53-row dataset with 40 debonding and 13 rupture labels.

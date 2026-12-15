# Independent audit of the unified model engine

Audit date: 14 December 2026. Code reviewed: `scientific_revision/engine/run_models.py` (SHA256 recorded in `independent_output_audit.json`). This is an independent computational review of implementation and stored outputs, not a new experimental data verification.

## Findings

The source inspection found no material train–test leakage in the specified pipeline. X2 is selected independently in every outer and inner training fold. Constant removal, correlation pruning and VIF filtering see training predictors only, follow fixed feature priority and do not use outcomes. Numeric imputation and scaling are refitted at the corresponding fold level. The categorical vocabulary S/U/C is an explicit physical definition rather than a category list discovered from held-out outcomes.

Both the outer and inner LOSO splits group by `paper_ref`. Hyperparameters are chosen using pooled inner validation predictions. Classification selection uses the balanced accuracy of the pooled predictions, avoiding an average of undefined or misleading single-class fold balanced accuracies. The model family and feature set for `NestedSelection` are chosen from these inner scores. Each outer test outcome is used only for evaluation.

Regression target centering and scaling use the target values of each training split and are reversed before prediction errors are computed. The dimensionless target is `1000*Vf_kN/(bw_mm*d_mm*fc_MPa)`: both numerator and denominator have force units N. Reconstructed predictions multiply the predicted ratio by each specimen's observed physical size/strength scale. This is a target transformation, not use of the held-out Vf. R² in the outputs is recomputed from kN outcomes and kN predictions. Classification imbalance weights are recalculated from each fitted training set, including the inner sets for XGBoost.

The fixed wrapping rule is clearly marked retrospective. The alternative wrapping rule is learned from outer-training labels only. Neither its exploratory result nor a bootstrap tail proportion should be represented as a formally prespecified superiority test.

## Completed numerical audit

`data/audit_revision_outputs.py` verified both completed 53-row scenarios independently of the model fitting code:

- 99 outer fitting tasks per scenario, 17,172 stored predictions per scenario, and complete expected candidate/repeat/row coverage.
- 1,211 preprocessing records per scenario: disjoint training/test IDs, grouping by paper_ref, inner samples restricted to outer training, and means/SDs recalculated from the recorded training IDs.
- Identical raw-versus-corrected partitions for all task/target/protocol combinations.
- Every recorded tuned score and chosen hyperparameter set agrees with the enumerated inner tuning table.
- Every nested-selected prediction exactly matches the candidate selected by its inner score, not by the outer error.
- Recalculated MAE, R² and balanced accuracy agree with the stored metric tables.
- The independently implemented small-logistic pipeline reproduces all 53 primary LOSO predictions and all eight chosen C values and inner scores exactly.
- All 1,999 restricted permutation label vectors, their deterministic seed construction, preserved campaign class counts and reported balanced accuracies were independently decoded and checked.

The audit result, input/output hashes and actual counts are in `independent_output_audit.json`. No failing checks were found in these completed scenarios.

The same audit was generalized to all 12 completed direct-model scenarios. Together they contain 502 outer tasks, 122,664 predictions and 6,665 preprocessing records. This includes the eight additional sensitivity scenarios for S3/S5 exclusion, FRP resultants, S5 source definitions, S8 conversion assumptions and their combination, as well as the original paired runs, enlarged compilation and S8 exclusion. All passed the coverage, partition, tuning and metric checks. The 331-row sensitivity has 148 outer tasks, 69,510 predictions and 2,095 preprocessing records; the S8-excluded classification has seven outer tasks, 752 predictions and 126 preprocessing records on 47 specimens. An additional hybrid audit checks all 14 newly declared configurations plus their nested selection (795 predictions), and independently recomputes 106 median-residual-control predictions. Its results are in `independent_hybrid_output_audit.json`.

The preserved workbook still has its original SHA256, `6ecb4c23c3a989baf96afb0d6fa918860ad4685b6faa7e12e1b2b600d4d47e3a`. Sensitivity datasets are separate files; no source-property assumption has silently updated v1.

## Implementation limitations to retain

The `.done.json` resume marker at audit time does not itself bind a completed fold to the input data hash or requested candidate list. Preflight and final runs therefore must use separate scenario directories. They did in the audited runs; completeness and manifests were independently checked. A future code release should validate this identity before accepting a resume marker.

`combine()` checks duplicates, but does not itself enforce all expected rows/folds/candidates. The independent audit above supplies that verification for all 12 completed direct-model scenarios. It must be rerun for any subsequently added or replaced scenario.

Single-class campaign BA and MCC now return missing values in the current code. This is appropriate; the overall held-out pooled metrics remain defined. Scikit-learn's arbitrary single-class MCC=0 is not interpreted as a campaign-level performance result.

The unified grids are newly specified compact grids. They are not claimed to regenerate the historical exhaustive search. Comparisons across raw/corrected scenarios are internally controlled under this fixed new protocol.

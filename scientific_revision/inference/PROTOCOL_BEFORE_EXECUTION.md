# Inference and clustering protocol — SCI-26-3516.R1

Configuration written before executing the new clustering or its association tests.
This is an analysis configuration, not an external preregistration.

## Data and representations

Use the 53 frozen verified rows and campaign labels S1–S8 supplied in
`../data/verified_53.csv`. Keep row order and identifiers. Do not use FM, V, Vf,
normalised Vf, audit fields, or campaign identity to construct/select clusters.
The legacy X1 and X2 lists are reproduced. X2 here is a historical unsupervised
sensitivity representation; it is not the revised supervised fold-specific X2.

The historical X3 description was not wholly dimensionless: rho_f E_f/f_c^(2/3)
has stress^(1/3) units, and ln(d) used d in mm. Execute it as X3_historical, and
separately execute X3_dimensionless = [rho_f E_f/f_c, Lmax/Le,
rho_sv f_vy/f_c, a/d, hf/d, wf/sf, beta (radians), f_fu/E_f, d/bw, WC].
Ratios stored in percent are divided by 100, and FRP modulus is converted from
GPa to MPa. Le=sqrt(E_f*t_f/sqrt(f_c)), Lmax=0.9d/sin(beta) for U and half
that for S. The U expression is extended to C as a descriptor only, not a
rupture or bond-capacity equation. Both X3 representations are coded explicitly
in features_x3.py. No descriptor definition is selected using observed errors.

## Clustering

- Same seed 20261001 and original estimator settings: KMeans n_init=50;
  Ward agglomeration; full-covariance GMM n_init=20, reg_covar=1e-6.
- Standardise numeric columns and one-hot WC on the unsupervised full X,
  reproducing the original preprocessing. Stability uses fixed transformed X,
  not a new scaler for each subsample; this matches the source notebook.
- Evaluate every combination of 4 representations, 3 algorithms and k=2..10:
  108 solutions; retain all rows, including small/fragile clusters and failures.
- Stability: 100 deterministic 80% subsamples, ARI against full-data labels.
- Repeat selection for original k=2..6 and extended k=2..10. Preserve the
  original mean-rank criterion: silhouette, Davies–Bouldin, Calinski–Harabasz,
  stability ARI; ties take minimum rank; exclude minimum cluster size <3.
  Show original pooled X1/X2 selection and selection within each representation.
- The new primary X3 analysis uses the original k=2..6 range. The extended
  range is sensitivity. Silhouette-only selection is also reported as secondary.

## Association tests

Freeze cluster solutions without FM. Generate 19,999 random permutations of
FM within campaign, preserving every campaign's rupture/debonding counts.
Use the same permutations for all selected solutions. Report pooled NMI with
FM and conditional mutual information I(cluster;FM|campaign), plus their
restricted-permutation p=(1+#null>=observed)/(B+1). Report raw and Holm-adjusted
p values over unique selected solutions as exploratory tests. Single-class
campaigns are unchanged by this permutation. NMI/AMI/ARI with campaign identity
are descriptive: permuting campaign labels within campaign cannot test them.

## Campaign uncertainty from predictions

Enumerate all C(2G-1,G-1) campaign multiplicity vectors (6435 for G=8), weighting
each by its multinomial probability G!/(product n_g!)*G^(-G), not uniformly.
Keep all predictions fixed; these are composition-sensitivity intervals, not
model-refitting or calibrated finite-sample confidence intervals. Use identical
campaign weights for all candidates and protocols. Random-split metrics average
the metric over complete repeats; never average predictions before calculating
MAE. Compute each candidate gap and the median gap within every resample.
Positive optimism = MAE_LOSO - MAE_random for regression and BA_random - BA_LOSO
for classification. Also report gap minus the corresponding dummy gap.
Return 2.5th/97.5th weighted quantiles, omitted-campaign ranges, and undefined
resampling probability (e.g., a resample without one classification class).
Do not call a bootstrap sign fraction a p-value.

## Error heterogeneity

For each mechanics model use log(Vf_exp/Vf_pred), excluding non-positive
predictions explicitly; list excluded IDs and remaining campaigns. Fit the
same positive-prediction subset using (i) random-intercept REML only and
(ii) fixed effects WC, centred/scaled ln(d), centred/scaled a/d plus campaign
random intercept. Report ICC=tau²/(tau²+sigma²), n, G, convergence, boundary
and optimiser diagnostics. Keep the unadjusted ANOVA ICC for continuity,
but compare adjusted and unadjusted REML on identical rows. With eight groups,
these are descriptive variance-component estimates and do not establish causality.

## Software references

- https://scikit-learn.org/stable/modules/generated/sklearn.metrics.silhouette_score.html
- https://scikit-learn.org/stable/modules/generated/sklearn.metrics.adjusted_rand_score.html
- https://scikit-learn.org/stable/modules/generated/sklearn.mixture.GaussianMixture.html
- https://www.statsmodels.org/stable/generated/statsmodels.regression.mixed_linear_model.MixedLM.fit.html
- https://www.statsmodels.org/stable/mixed_linear.html

Use the same installed versions as the unified revision environment; do not
install or silently update packages from these scripts.

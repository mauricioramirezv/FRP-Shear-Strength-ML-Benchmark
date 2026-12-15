# Mechanics, source verification and harmonization audit

Revision: SCI-26-3516.R1. Audit date: 14 December 2026.

## What is complete and what remains unresolved

The four historical mechanics benchmarks have been reconstructed in executable Python and recalculated for every frozen specimen. The resulting MAEs reproduce the historical benchmark values to their reported precision. A second implementation, using scalar arithmetic without importing the main implementation, independently reproduces all 212 predictions to within 5.69 × 10⁻¹⁴ kN; see `../data/independent_mechanics_check.md`. This establishes computational agreement with the stated equations. It does not establish that every archived input convention or each original published example has been reconciled.

Published numerical checks agree at the printed two-decimal precision for the Chen–Teng full-wrap rupture branch and within 0.02 kN for the ACI full-wrap strain cap and fib U-wrap branch. The causes of the remaining ACI/fib discrepancies have not been established. The fib side-bonded effective strains also match two values from an independent primary paper to six decimals. The Alzate W90S5 numerical example remains discrepant, and the ACI negative side-bonded strain example has a factor convention difference. The full original report for S3 and the full source/closure for S4 were not recovered. These issues must remain open rather than being reported as independently verified.

The source audit also found a new, material discrepancy in S5: the source reports concrete strength 34.7 MPa at 28 days and steel yield strength 400 MPa, while the frozen archive contains 26.7 MPa and 550 MPa. The latter is the source's ultimate steel strength. The frozen dataset is preserved; separately labeled source-value sensitivity datasets and calculations are supplied. One frozen S5 rupture label is not independently corroborated by the source's structural shear-failure code.

## Reproducible files

Run from this directory, using the project's pinned revision environment:

```bash
python mechanics_models.py
python harmonization_sensitivity.py
python primary_source_checks.py
python raw_vs_verified_mechanics.py
```

`mechanics_models.py` reads the exact frozen analysis layer in `../data/verified_53.csv`, converts stored percent ratios to fractions, uses mm/MPa/GPa explicitly and exports `benchmarks.csv`. This packaged CSV has been reconciled to the frozen workbook by the data audit; the script no longer depends on an external Git checkout. `historical_regression_metrics_reference.csv` is an unchanged copy of the earlier full-precision regression metric table, used only for the historical RF-versus-ACI rounding check. `harmonization_sensitivity.py` reads the same analysis CSV, preserves it, and creates separate scenarios. `primary_source_checks.py` exports successful and unsuccessful published-example comparisons and campaign audits. `supplement_mechanics_equations.tex` supplies the full English equation specification for manuscript integration; it does not change any manuscript automatically.

The most important result files are:

| File | Content |
|---|---|
| `benchmarks.csv` | 53 specimen predictions for all four models, IDs and audit intermediates. |
| `mechanics_metrics.csv` | Pooled MAE, RMSE, kN-scale R², bias and ratio denominators. |
| `mechanics_by_campaign.csv` | Campaign-specific results. |
| `mechanics_a_d_ge_2.csv` | Mechanical results for the 46 specimens with a/d ≥ 2. |
| `mechanics_sensitivity_metrics.csv` / `mechanics_sensitivity_predictions.csv` | Alternative depth, geometry ratio, longitudinal-steel and coefficient conventions. |
| `ACI_zero_predictions.csv` | The 11 clipped zero predictions and their raw negative bond factors. |
| `published_example_checks.csv` | Published source quantities, calculations, differences and limitations, including failures. |
| `harmonization.csv` | Eight-campaign source/definition/conversion decisions. |
| `harmonization_mechanics_metrics.csv` | Errors under all source and representation scenarios. |
| `harmonization_between_campaign_eta_squared.csv` | Campaign η² of inputs and signed log errors for each scenario. |
| `S3_record_audit.csv` | Original S3 values and implied controls; explicitly incomplete primary re-verification. |
| `S5_source_discrepancies.csv` | Eight source/archive comparisons, controls and failure-label limitations. |
| `mechanics_applicability_and_campaign_exclusion.csv` | Common ACI-positive cohort and exclusions of S3/S5; fixed-mechanics subset calculations. |
| `rounding_full_precision.csv` | Full-precision historical contrast checks. |
| `benchmarks_raw_matched_53.csv` / `raw_vs_verified_mechanics_paired.csv` | Original-input predictions and 212 paired changes in absolute error on the same specimens. |
| `raw_vs_verified_mechanics_metrics.csv` | Audit effect on errors and descriptive ranks. |
| `S7_bibliography_correction.tex` | Replacement campaign source reference. |

## Baseline calculations and their meaning

No coefficient is fitted to the 53 outcomes. Environmental, partial-resistance and model factors are set to one in the historical scientific comparison. This comparison is not a structural design implementation. ACI 440.2R-17 is retained only as a historical benchmark: the official ACI PRC-440.2-23 preview, printed page 1, explicitly states that the 2023 guide supersedes the 2017 guide. The 2023 shear procedure has not been silently substituted or claimed to have been implemented.

| Historical benchmark | MAE (kN) | RMSE (kN) | R², kN scale | Bias prediction − observation (kN) |
|---|---:|---:|---:|---:|
| ACI 440.2R-17 implementation | 37.045979 | 51.670459 | 0.518367 | −5.721306 |
| fib Bulletin 14 | 37.691712 | 57.362191 | 0.406414 | +11.138469 |
| Chen–Teng | 27.907087 | 48.366162 | 0.577997 | +3.075548 |
| Alzate, published Eq. 5.84 | 31.355454 | 49.511243 | 0.557779 | −16.759729 |

These are descriptive point estimates. Their ordering does not establish a statistically resolved difference between candidates; the separate campaign-resampling analysis provides uncertainty.

### Paired effect of the 29 archived corrections

The same four formulations were also evaluated on the uncorrected values of the same 53 specimen IDs. Targets are exactly unchanged. The errors and descriptive ranks are:

| Model | Original-input MAE (kN) | Verified-input MAE (kN) | Verified − original (kN) | Rank original → verified |
|---|---:|---:|---:|---:|
| ACI | 41.625757 | 37.045979 | −4.579778 | 4 → 3 |
| fib | 37.768102 | 37.691712 | −0.076390 | 3 → 4 |
| Chen–Teng | 24.617015 | 27.907087 | +3.290073 | 1 → 1 |
| Alzate | 32.731650 | 31.355454 | −1.376196 | 2 → 2 |

Consequently, source correction does not uniformly improve predictive metrics: Chen–Teng's error increases, while the other three decrease. The audit objective is fidelity to the experimental source, not a favorable score. ACI predictions change in 12 records; each other model changes in 21. The per-specimen paired differences are exported so uncertainty can be calculated by resampling campaigns rather than treating 53 dependent records as independent.

### ACI applicability and zero predictions

The side-bonded expression uses k₂ = 1 − 2Lₑ/d_fv. With the historical approximation d_fv = d, it becomes negative for nine S1 and two S7 specimens. The historical implementation clips k₂ to zero. This is an explicit convention for an extrapolation outside the usable bond geometry, not evidence that these physically strengthened beams have zero measured capacity. The raw negative k₂ values are retained in the archive.

The ratio or signed-log-error analysis cannot use zero predictions without changing its estimand. Here, those 11 cases are excluded without an arbitrary epsilon; **42 specimens from six campaigns** remain. ACI predictions exceed the observed Vf for 35.85% of all 53 records, or 45.24% of the 42 positive-prediction records. The denominator must accompany either percentage. MAE/RMSE retain all 53 records in the main historical comparison. A matched comparison restricted to the same 42 records is separately supplied.

Replacing d_fv by the archived FRP height changes ACI MAE to 41.273455 kN, a rise of 4.227476 kN, and reduces the number of zeros to two. The archived height has not been demonstrated to equal the code's effective shear depth for every specimen; this is a sensitivity scenario, not an authoritative geometric correction.

### Alzate variant and geometry

The original thesis explicitly provides a simplified model with longitudinal steel (Eq. 5.83) and a simplified model without it (Eq. 5.84). On printed page 105, the author states that longitudinal steel will be omitted in the subsequent treatment. Therefore, the Eq. 5.84 benchmark is a published variant, not a previously undocumented removal of a term by the present paper. Its exact equations, GPa stiffness units and bond length are given in the English supplement snippet. The manuscript should identify Eq. 5.84 and disclose its actual geometric and strain conventions.

Replacing Eq. 5.84 by the published longitudinal-steel variant changes MAE from 31.355454 to 30.220880 kN. Using 0.9d instead of the archived FRP height in the open-wrap Alzate branch gives 32.899383 kN. Taking Es = 210 rather than 200 GPa gives 31.574424 kN. These alternatives were evaluated without fitting their coefficients.

### FRP ratio definition

The historical calculations use the archived ratio. A separate scenario recomputes ρf = 2tf wf/(sf bw). It is consequential: MAEs become 37.242091, 40.466251, 36.308304 and 28.609535 kN for ACI, fib, Chen–Teng and Alzate, respectively. This scenario must not be mistaken for a completed source correction. For example, the frozen S6 W7 ratio differs from the value obtained using its listed geometry, and S2 contains orthogonal layers collapsed into a single stored angle. These definition issues require specimen-level interpretation rather than indiscriminate replacement.

### Subset and rounding checks

For a/d ≥ 2 (46 specimens), MAEs are ACI 36.811033, fib 37.053651, Chen–Teng 29.035608 and Alzate 32.422286 kN. The script filters the fixed mechanics predictions; it does not claim a retrained ML sensitivity.

Chen–Teng minus Alzate is −3.448366 kN, which correctly rounds to −3.4. The historical RF-X1 minus ACI contrast is +0.047523 kN, which correctly rounds to +0.0. The reverse orientation is negative. Subtracting already rounded displayed MAEs produces a different rounded answer; tables should use full-precision inputs and consistent contrast orientation. These checks concern the historical run, not the newly rerun ML metrics.

## Published numerical examples and limits

The thesis example inputs come from Figure 6.1, Table 6.2 and Table 6.6 (printed pages 109, 111 and 124). Figure 6.1 shows h = 420 mm, bw = 250 mm, four lower Ø20 bars centered 45 mm from the bottom and two Ø20 bars 40 mm above them. Thus d = 420 − (4×45 + 2×85)/6 = 361.6667 mm. Stirrups are Ø8 at 380 mm. The 530 g/m² fabric is 0.293 mm thick, Ef = 240 GPa, ffu = 4000 MPa, manufacturer ultimate strain 0.015; 300-mm bands have a 200-mm clear gap, giving sf = 500 mm. No dimensions were adjusted to match the numerical table.

| Model/example | Source output | Recalculation | Assessment |
|---|---:|---:|---|
| fib, U90S5-a | 126.23 kN | 126.214115 kN | Difference −0.015885 kN, 0.013%; agreement within 0.02 kN; discrepancy retained, cause not established. |
| Chen–Teng, W90S5 | 206.00 kN | 206.002440 kN | Same published two-decimal result; rupture branch only. |
| ACI, W90S5 | 122.09 kN | 122.075520 kN | Difference −0.014480 kN, 0.012%; agreement within 0.02 kN for the 0.004 cap; discrepancy retained, cause not established. |
| Alzate Eq. 5.84, W90S5, εfu = ffu/Ef | 128.35 kN | 141.444641 kN | Does not match. |
| Same Alzate equation, manufacturer εfu = 0.015 | 128.35 kN | 127.300177 kN | Material convention explains most, but not all, of the discrepancy; still not closed. |

The S7 authors' Table 4 provides two additional fib effective strains: calculations 0.003366612 and 0.003320442 match reported 0.003367 and 0.003320. For the raw negative ACI strain, the no-factor calculations are −0.007794961 and −0.007605096, versus −0.006624 and −0.006462 reported. Multiplying by 0.85 nearly reconciles these values, but that convention is inferred from the numerical comparison, not independently established from the authors' code. Neither example verifies a usable negative capacity.

Chen–Teng debonding equations were additionally checked algebraically against the authors' review, Teng and Chen (2009), equations 18–25. The implementation uses the mean coefficient 0.427; 0.315 is a design lower-bound sensitivity. Full-depth rupture uses Df = 0.5, corresponding to the explicit zt = 0 assumption in the source equation Df = (1 + zt/zb)/2. These checks do not establish that all specimens have that geometry.

## Source audit: S3, S5 and S7

### S3 remains a primary-source limitation

The original report is Pellegrino and Modena (2006), ACI Structural Journal 103(5):720–728, DOI 10.14359/16924. Its publisher metadata and the University of Padua record were found; the latter explicitly has no attached file. The four A-series records cannot be independently reverified from those metadata alone. The authors' full 2002 and 2008 articles concern other series and are not substitutes for the 2006 A-series report.

The retained raw and frozen S3 records agree. Their implied controls, V − Vf, are 198.2/198.1 kN for the two 17-cm-stirrup specimens and 203.4/203.5 kN for the two 20-cm specimens, consistent to rounding. That arithmetic does not independently establish the source definition of Vf or its inputs. The anomalous common overprediction therefore remains under investigation. Omitting S3 from the fixed mechanics evaluation gives MAEs ACI 33.989926, fib 36.645793, Chen–Teng 26.744085 and Alzate 31.781844 kN (n = 49). This is a sensitivity, not evidence that S3 is wrong.

### S5: exact source discrepancy and preserved audit trail

Kim, Sim and Oh (2008), DOI 10.1016/j.conbuildmat.2007.01.021, section 3.1 and Table 2, printed p.1262 (PDF page 2), give concrete strength 34.7 MPa at 28 days, steel yield 400 MPa and ultimate strength 550 MPa. Table 4, printed p.1266 (PDF page 6), corroborates the measured shears and controls used to obtain the eight archived Vf values. Source FRP product conventions also confirm the distinct laminate and fabric property pairs.

The frozen 26.7-MPa value and its use of 550 MPa as steel yield are not supported by an explanation found in Verification_Batch_13, Verification_Batch_15 or Final_Source_Traceability. A different testing age or conversion must not be invented. `S5_source_sensitivity.csv` substitutes 34.7 and 400 solely in S5, labels the scenario, and retains the original frozen file. Mechanical MAEs become ACI 37.967095, fib 39.027670, Chen–Teng 27.503243 and Alzate 31.295812 kN. The steel-yield change does not enter these four implementations directly but is material to the ML input audit.

For A1-153/CS3-VW, Table 4's S denotes structural shear failure, with web-crushing/diagonal-tension categories; it is not an explicit binary FRP rupture label. The frozen R is not independently verified from that code. No relabeling is made without specimen-specific evidence. This must be disclosed or tested as label uncertainty in classification.

### S7: campaign citation corrected

The two source specimens IIVSUA55 and IIIVSUA55 are found in Mostofinejad, Tabatabaei Kashani and Hosseini, *Design model for shear capacity of RC beams strengthened with two-side CFRP wraps based on effective FRP strain concept*, European Journal of Environmental and Civil Engineering 20(2):161–179, 2016 (online 2015), DOI 10.1080/19648189.2015.1021382. They are not sourced to the 2013 EBR/EBROG paper currently assigned to reference 41. The replacement is in `S7_bibliography_correction.tex`.

The source's Table 2 loads give Vf = (24.59 − 21.70)/2 = 1.445 kN and (24.95 − 21.91)/2 = 1.52 kN, matching archived rounded values. Two-side debonding is stated. Its Table 4 supplies the numerical effective-strain checks above. A separate inconsistency between its narrative a/d and geometry should not be silently converted into a new numerical correction.

## Harmonization scenarios

The recovered S1 report explicitly uses 100×200-mm cylinders. The S8 experimental section explicitly uses mean cube strengths 47 and 55 MPa; its later notation calls fc a cylinder strength, an internal source inconsistency. A unique specimen-specific conversion is not available. For the remaining campaigns, concrete specimen shape was not established from the recovered evidence; unknown means unknown.

S8 conversion factors 0.75, 0.80 and 0.85 are deliberately labeled analyst sensitivity assumptions. At factor 0.80, Alzate MAE becomes 30.952177 kN; the other three benchmark predictions are unchanged because the S8 closed-wrap branches or caps do not respond to this concrete change. The all-campaign concrete-strength η² changes from 0.957045 to 0.946806. Combining the S5 source scenario with S8 factor 0.80 gives η² = 0.941856. These calculations show that the evaluated conventions do not eliminate campaign heterogeneity; they do not complete measurement harmonization.

`FRP_1mm_equivalent_resultant_representation.csv` evaluates a purely algebraic common representation: tf* = 1 mm, Ef* = Ef tf/(1 mm), ffu* = ffu tf/(1 mm), ρf* = ρf (1 mm)/tf. This preserves Ef tf, ffu tf, ρf Ef and ffu/Ef. All four mechanical predictions are invariant to numerical precision. It is a representation of the same section resultants, not a newly measured cured laminate. No unreported fibre-volume fraction or product thickness has been invented.

## Review-comment disposition for this work package

| Comment | Completed work | Remaining limit |
|---|---|---|
| R1 major 7 / R2 major 8 | Equations/units; all four recalculated; ACI zeros and geometric sensitivity; published longitudinal Alzate alternative; independent computational implementation. | Complete published-example closure, particularly Alzate and ACI convention; specialist human audit is not claimed. |
| R1 major 2 | Original versus verified inputs rerun for all four mechanics formulations on the same 53 specimens; errors, ranks and paired differences exported. | Integrate with ML and campaign-level inference outputs. |
| R1 major 8 / R2 concrete-strength comment | Campaign definition table; source-based S5 scenario; S8 cube sensitivities; FRP resultant representation; errors/η² exported. | Unknown specimen shapes/product definitions and S5 discrepancy prevent a claim of fully harmonized measured inputs. |
| R1 minor 2 | Exact zero treatment, 42-specimen/six-campaign denominator, full-cohort vs conditional percentages. | None for the stated historical treatment. |
| R1 minor 4 | a/d ≥ 2 mechanics metrics produced. | Parent pipeline supplies corresponding ML results. |
| R2 major 10 | S3 arithmetic and exact-source search, raw/frozen agreement, n49 sensitivity. | Original 2006 primary experimental report needed to close re-verification. |
| R2 rounding comment | Full-precision contrasts and orientation checked. | Newly rerun tables must be generated from their own full-precision results. |
| R2 campaign-source/reference consistency | S7 source corrected from primary specimen match. | Integrate snippet and cross-reference once in shared bibliography. |

## Primary sources and locations

- ACI current-guide status, official preview, printed p.1/PDF p.3: https://www.concrete.org/Portals/0/Files/PDF/Previews/440.2-23_preview.pdf
- Alzate thesis repository: https://oa.upm.es/11336/ ; DOI 10.20868/UPM.thesis.11336. User-provided primary PDF in `sources/TesisAlbert.pdf`. Equations 4.25, 5.38, 5.43, 5.83–5.84; printed pp.102–105, Figure 6.1 p.109, Table 6.2 p.111, Table 6.6 p.124.
- Teng and Chen (2009), authors' manuscript, equations 18–25: https://www.pure.ed.ac.uk/ws/portalfiles/portal/8264047/stbu162_335.pdf ; DOI 10.1680/stbu.2009.162.5.335.
- Kim et al. (2008), original author-uploaded PDF, printed pp.1262 and 1266: https://www.researchgate.net/profile/Hongseob-Oh/publication/248541733_Shear_strength_of_strengthened_RC_beams_with_FRPs_in_shear/links/5c93a54fa6fdccd46030fddb/Shear-strength-of-strengthened-RC-beams-with-FRPs-in-shear.pdf
- Mostofinejad et al., primary author full text, Tables 1, 2 and 4: https://www.academia.edu/26845613/Design_model_for_shear_capacity_of_RC_beams_strengthened_with_two_side_CFRP_wraps_based_on_effective_FRP_strain_concept
- S3 publisher record: https://www.concrete.org/publications/internationalconcreteabstractsportal/m/details/id/16924 ; university record without file: https://research.unipd.it/handle/11577/2480046
- The eight campaign DOI/primary URLs and recovered material definitions are also provided in `harmonization.csv`.

This audit records actual calculations and accessible evidence. It is not a certification for design, a claim that the original experimental measurements were independently repeated, or a statement that all reviewer requirements are closed.

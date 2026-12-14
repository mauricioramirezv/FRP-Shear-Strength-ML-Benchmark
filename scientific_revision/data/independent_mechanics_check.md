# Independent computational cross-check of the four mechanics implementations

Audit date: 14 December 2026. The independent script `data/independent_mechanics_check.py` uses scalar arithmetic and does not import the implementation under review. All 212 frozen-cohort predictions (53 specimens × four models) agree with `mechanics/benchmarks.csv` to a maximum absolute difference of 5.69×10⁻¹⁴ kN. The complete values, source example calculations and implementation hash are in `data/audit/independent_mechanics_212_values.csv`, `independent_published_example_checks.csv` and `independent_mechanics_check.json`.

## Units and equation audit

Input lengths are mm; strengths are MPa; Ef in GPa is multiplied by 1,000 in stress/force and bond-length equations. Reinforcement percentages are divided by 100. Stress multiplied by area produces N, which is divided by 1,000 to report kN. The fib and Alzate fitted stiffness expressions use Ef in GPa as specified; their bond-length expressions use MPa. The archived FRP ratio and a ratio recomputed from thickness/width/spacing are different scenarios, not silently interchanged.

Chen–Teng debonding equations were checked against Teng and Chen's author manuscript, *Mechanics of debonding in FRP-plated RC beams*, DOI10.1680/stbu.2009.162.5.335, equations18–25. The implementation uses the mean coefficient0.427, not the design lower-bound coefficient0.315; both are separately considered in the sensitivity outputs. The short-bond tan-half-angle expression is algebraically equal to the source's sine/cosine expression, and both branches are continuous at λ=1. The width-factor lower bound is retained. For the rupture branch, the thesis review equations5.53–5.54 give Df=(1+zt/zb)/2 and the 1.5% strain cap. Df=0.5 therefore represents the explicit zt=0 geometric assumption; it is not a universal rupture distribution for every partial-height strengthening layout.

The Alzate thesis explicitly publishes both equation5.83 (including longitudinal steel stiffness) and equation5.84 (omitting it), with equation4.25 supplying the bond length. Thus the no-longitudinal-steel version is a published alternative, not a new undocumented deletion introduced by this manuscript. Its stiffness units, exponents and branch coefficients agree with the implementation. The text on printedp105 further states that subsequent work omits longitudinal steel. This identifies the intended simplified variant; it does not resolve the remaining numerical discrepancy in Table6.6.

## Published numerical checks

| Example | Source quantity | Independent calculation | Interpretation |
|---|---:|---:|---|
| W90S5, Chen–Teng, thesis Table6.6 | 206.00 kN | 206.00244 kN | Matches published two-decimal rounding. |
| W90S5, ACI, thesis Table6.6 | 122.09 kN | 122.07552 kN | Approximate agreement from printed rounded inputs; full-wrap cap only. |
| W90S5, Alzate, using εfu=fu/E | 128.35 kN | 141.44464 kN | Remains unreconciled; no coefficient was tuned to force agreement. |
| W90S5, Alzate, manufacturer εfu=0.015 | 128.35 kN | 127.30018 kN | Source-convention sensitivity reduces the difference but does not resolve it. |
| U90S5-a, fib, thesis Table6.6 | 126.23 kN | 126.21412 kN | Approximate agreement from printed rounded inputs; difference0.0126%. |
| IIVSUA55, fib strain, Mostofinejad et al. Table4 | 0.003367 | 0.003366612 | Matches printed six-decimal rounding. |
| IIIVSUA55, fib strain, same source | 0.003320 | 0.003320442 | Matches printed six-decimal rounding. |
| IIVSUA55, raw ACI strain | −0.006624 | −0.007794961 | Not an exact match; multiplying by0.85 nearly reconciles the convention. |
| IIIVSUA55, raw ACI strain | −0.006462 | −0.007605096 | Same convention issue; do not claim full worked-example closure. |

The ACI example uses a previously published version of the guide and a very shallow side-bonded beam where the extrapolated bond term is negative. Neither negative strain nor the current zero clipping is a measured capacity. In the frozen dataset, zero clipping affects exactly nine S1 and two S7 specimens. A log-ratio analysis that omits them has 42 specimens from six campaigns. Source strain/factor convention and original-author numerical example reconciliation remain explicit limitations; a claim that all four models were fully verified against matched original worked examples would be premature.

## Independent source check that reopens S5

Kim, Sim and Oh, DOI10.1016/j.conbuildmat.2007.01.021, section3.1 reports concrete strength34.7MPa and Table2 gives steel yield400MPa versus ultimate550MPa. Frozen S5 contains26.7MPa and fsy550MPa. Verification_Batch_13, Verification_Batch_15 and Final_Source_Traceability address control loads and FRP product mapping; no justification for a concrete conversion or use of ultimate steel strength as yield was found there. These discrepancies warrant a separately identified source-based sensitivity, preserving the frozen audit version.

Table4 corroborates the measured shear/control differences. For CS3-VW, however, its shear code and diagonal-tension prediction do not by themselves establish FRP rupture. The frozen R label is therefore not independently confirmed by that table. The paper's general description of the CFS failure mechanism does not provide an unambiguous per-specimen binary relabelling. Preserve its provenance and explicitly analyze uncertainty rather than inventing a label.

## Sources inspected

- Author copy of Teng and Chen2009: https://www.pure.ed.ac.uk/ws/portalfiles/portal/8264047/stbu162_335.pdf
- Local primary Alzate thesis: `mechanics/sources/TesisAlbert.pdf`; printed equations4.25,5.83,5.84 and Table6.6 (printedp124/PDFp156).
- Mostofinejad et al., DOI10.1080/19648189.2015.1021382, Tables1,2,4 and Figure2: https://www.academia.edu/26845613/Design_model_for_shear_capacity_of_RC_beams_strengthened_with_two_side_CFRP_wraps_based_on_effective_FRP_strain_concept
- Kim et al. author-uploaded text: https://www.researchgate.net/publication/248541733_Shear_strength_of_strengthened_RC_beams_with_FRPs_in_shear

This review is a second computational implementation and source cross-check. It is not an independent human audit of experimental observations, nor certification of the models for structural design.

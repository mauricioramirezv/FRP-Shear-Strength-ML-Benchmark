# Scientific reanalysis — SCI-26-3516.R1

This work branch contains the complete **new scientific reanalysis** of the FRP shear-strengthening case study. It is a review-stage research snapshot. It is not a final journal submission or an archival release, and no new Zenodo DOI is claimed.

The files in the repository outside `scientific_revision/` remain the original historical snapshot. The new calculations below use one explicitly pinned environment and a separately declared protocol; historical scores and new scores must not be pooled.

## What is available

- The unchanged public frozen workbook and 53 paired raw/corrected records; 29 differing cells are preserved in the audit trail.
- 12 complete direct-model scenarios, 14 declared hybrid configurations plus their nested selection pipeline, all outer-fold predictions, tuning and preprocessing records.
- A 331-record sensitivity compilation with retained/excluded comparisons; it is not described as a newly verified experimental dataset.
- Training-fold X2 selection, dimensionless regression, 1,999 within-campaign label permutations with refitting, campaign bootstrap comparisons, 108 clustering configurations, dimensionless X3, mixed-effects models and source-definition sensitivities.
- Four mechanical implementations, source/example checks, an independent scalar audit of 212 predictions, and all failed or ambiguous checks.
- Numerical result tables, inference figures, complete fold archives and checksum manifests. There are **3,096 scientific files** in the audited archive inventory. The results are stored in 20 standard ZIP archives split into small byte chunks; `restore_results.py` joins and validates them automatically.

The small `outputs/*/metrics_summary.csv` tables, mechanical results, frozen paired CSVs, code and protocol are directly browsable. Complete detailed outputs are restored as follows; the destination must not already exist:

```bash
python scientific_revision/restore_results.py --destination ../SCI_R1_restored --check-only
python scientific_revision/restore_results.py --destination ../SCI_R1_restored
```

The first command validates all checksums without writing files. The second restores all current folds and outputs. It changes only the data-location fields in restored run manifests, retaining original locations and checksums in `RESTORE_AUDIT.json`; numerical predictions and source values remain identical. The original manifests remain byte-for-byte preserved in the archive chunks.

## Recompute from source

Install the pinned environment separately; the scripts do not install dependencies or download sources. See [REPRODUCTION.md](REPRODUCTION.md) for exact scope and limitations.

```bash
python scientific_revision/reproduce_all.py --destination ../SCI_R1_new_run --dry-run
python scientific_revision/reproduce_all.py --destination ../SCI_R1_new_run --jobs 4
```

Every subprocess uses the same Python executable. Inputs are copied into a fresh isolated directory; archived predictions or fit caches are not copied into a new training run. The complete scientific plan has 31 stages. The inexpensive `--smoke-test` mode checks only data preparation and mechanics and is explicitly not a complete ML rerun.

The original experiment executions passed the numerical audits included here. The new isolated packaging check regenerated the 53 raw, 53 corrected, 331 broad and 49/45/47 exclusion CSVs identically and reproduced all 212 mechanics predictions with zero difference; the independent scalar implementation agreed within 5.69e-14 kN. This packaging check did not repeat all ML fits. Documentation records that distinction.

## Scientific issues that remain unresolved

1. **S3 primary source:** the exact Pellegrino–Modena 2006 experimental report (DOI 10.14359/16924) has not been recovered and inspected in this revision. Workbook arithmetic and the refitted exclusion sensitivity do not replace that source check.
2. **S5 materials and failure labels:** the recovered source reports concrete strength 34.7 MPa at 28 days and steel fy=400/fu=550 MPa, whereas the frozen archive has 26.7 MPa and fsy=550 MPa. The basis of the difference remains unexplained. A source-value scenario is reported separately. The structural shear-failure code does not by itself independently establish all specimen-level FRP D/R labels; no labels were silently changed.
3. **Alzate worked example:** published Eq. 5.84, with epsilon_fu=ffu/Ef, gives 141.4446 kN versus a published 128.35 kN for W90S5. Using the published manufacturer strain 0.015 yields 127.3002 kN, still not identical. No coefficient was fitted to conceal this discrepancy. ACI side-bonded example comparisons also retain an explicitly unresolved factor convention.
4. **Harmonization:** S8 cube-to-cylinder factors 0.75/0.80/0.85 are labeled assumptions, not measured cylinder strengths. Several original measurement/product conventions remain unknown. The sensitivities quantify consequences without certifying fully harmonized measured inputs.
5. **Inference:** eight experimental campaigns and few rupture events limit precision. Fixed-prediction campaign bootstrap intervals describe campaign composition and do not include the uncertainty of refitting every resample. A lower point MAE does not establish general model superiority.

The source v1 workbook remains unchanged (SHA256 `6ecb4c23c3a989baf96afb0d6fa918860ad4685b6faa7e12e1b2b600d4d47e3a`). The present branch preserves these limitations in its data, code, audit reports and result tables. It does not claim an independent human audit of every primary experimental source.

Private editorial correspondence, reviewer response drafts, manuscripts still under editorial QA, third-party article/thesis PDFs, pilot runs and superseded inference outputs are excluded. Generated scientific plot PDFs are included. The optional document-generation phase of the complete private author package is consequently unavailable in this public science-only snapshot; the default scientific workflow needs none of those private files.

## Lineage

This branch starts from original `main` commit `116a20521db577fdc87d6ed878247e02be8b9842`. The existing dataset record is [Zenodo 23987126](https://zenodo.org/records/23987126). This work branch is not a replacement for that archived record and has no new version DOI. `results_manifest.json` identifies every included scientific file and every archive chunk by SHA256.

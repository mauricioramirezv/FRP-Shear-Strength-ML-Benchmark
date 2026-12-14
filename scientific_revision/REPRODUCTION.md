# Reproducing the scientific revision

This directory contains the new reviewer-requested reanalysis for SCI-26-3516.R1. It is a reproducible case-study analysis with explicit source limitations. It does not certify that the original S3 experimental tables, all S5 material/failure definitions, or the unresolved Alzate worked example have been independently reconciled.

## Isolated execution

Use the Python environment pinned in `protocol/requirements.lock.txt` and `protocol/environment.json`. The reference execution used Python 3.12.16. The driver uses its own `sys.executable` for every child process, checks package versions, and fixes BLAS/OpenMP threads to one per worker. It installs nothing and contains no download or publication step.

Run these commands from the directory containing `scientific_revision`, replacing the example destination with a new sibling directory:

```bash
python scientific_revision/reproduce_all.py --destination ./SCI_R1_reproduction --dry-run
python scientific_revision/reproduce_all.py --destination ./SCI_R1_reproduction --jobs 4
```

The dry run validates inputs and prints all commands without creating the destination or fitting a model. The second command executes the complete scientific workflow. A destination that already exists is rejected, including an old reproduction directory. The driver does not erase or merge files. Failed stages preserve their logs and intermediate artifacts for diagnosis; use a different fresh directory for a new complete reproduction.

For an inexpensive isolation check, choose a separate new directory:

```bash
python scientific_revision/reproduce_all.py --destination ./SCI_R1_smoke --smoke-test
```

This runs only data preparation, generation of the campaign-exclusion inputs, the four mechanics implementations and sensitivities, paired raw/corrected mechanics, published-example/source checks, and the independent scalar mechanics check. It does **not** run ML, bootstrap inference, permutations, clustering, mixed models, or document generation. Completion of this check must not be described as a fresh full scientific reproduction.

`--prepare-only` copies source inputs/code and writes the complete execution plan without running any analysis. No existing fitted predictions, metrics, figures, caches, rendered manuscripts or source-article PDFs are copied. The explicitly retained historical metrics CSV is a documented input used only to audit the old table's rounding; it is never treated as a new model fit.

## Order and scope

The driver performs the following stages in their dependency order:

1. Extract the 53 verified and paired raw records from the checksum-locked Excel; reconstruct the larger compilation and included/excluded comparisons. Generate the S3-, S5-, and S8-exclusion cohorts by filtering campaign identity only.
2. Recalculate ACI, fib, Chen–Teng and the published simplified Alzate variant, raw/corrected comparisons, definition/depth/longitudinal sensitivities, published-example checks and an independent scalar implementation check. Source ambiguities remain explicitly flagged.
3. Run 12 direct-model scenarios: verified53, raw53, broad331, without S8, and the eight sensitivity scenarios declared in `protocol/sensitivity_inventory.json`. The raw and verified main cohorts use the same partition protocol. X2 preprocessing is learned inside each training fold.
4. Run all 14 declared hybrid configurations and their nested selection pipeline. The new inventory is not represented as recovery of an unavailable historical candidate archive.
5. Run 1,999 within-campaign label permutations with refitting, then audit the direct outputs, hybrid outputs and training-fold VIF values.
6. Run all 108 declared clustering configurations, the dimensionless X3 analyses, mixed-effects models, campaign bootstrap comparisons, raw/corrected and harmonization inference.
7. Regenerate the inferential figures and report from those outputs.

`reproduction_plan.json` records every command and SHA256 of every copied input. `reproduction_execution.json` records completion or failure, environment and elapsed time. Full process output is retained in `reproduction_logs/`. Newly trained manifests point to data files inside the new isolated directory, so later audits require no original workspace checkout.

## Optional documents, figures and paginated response

The public scientific branch excludes private editorial correspondence, reviewer responses and manuscripts still under editorial review. Its default scientific pipeline is complete without those files. The optional document phase below is available only in the separate complete author package, which contains the document inputs; the driver stops clearly if they are absent.

Add `--documents` to include the documentary phase after the science:

```bash
python scientific_revision/reproduce_all.py --destination ./SCI_R1_reproduction_docs --jobs 4 --documents
```

This builds the manuscript figures, clean manuscript and supplement Markdown, audits numerical consistency, creates the 40-comment closure matrix, converts clean/marked Word and LaTeX, renders PDFs, and generates the reviewer response using pages read from those rendered PDFs. The source text of the original manuscript is retained only as the baseline for unchanged prose and highlighted revisions. The authored response draft is a document input; it does not replace recalculated scientific outputs.

The additional Python dependencies are recorded in `protocol/documents.requirements.lock.txt`. **Pandoc** is required for TeX/Markdown conversion and editable Word/LaTeX generation. **LibreOffice/soffice** is required for PDF export; the renderer creates an isolated profile in the new document directory. The reference host used LibreOfficeDev 26.8.0.0.alpha0. The driver checks tool availability, and the renderer records its actual version. Page breaks may change with another build or fonts.

The PDF paths are:

- `documents/render_main/SCI_R1_Manuscrito_Limpio.pdf`
- `documents/render_supp/SCI_R1_Suplemento.pdf`
- `documents/render_marked/SCI_R1_Manuscrito_Cambios.pdf`
- `documents/render_response/SCI_R1_Respuesta_Revisores.pdf`

**Tectonic** is an optional alternative for compiling the supplied standalone LaTeX, not a dependency of the default Word/PDF workflow. Offline use requires a TeX bundle already cached and the `--only-cached` option. The driver does not invoke Tectonic or download a TeX bundle. A separately installed LaTeX distribution is also possible but was not validated as a replacement renderer here.

Machine generation does not replace visual review. Inspect table widths, equations, markers, reference cross-links, changed-text highlighting and the response's page references after the final render. The execution manifest never marks visual review as completed automatically. Publishing to GitHub/Zenodo, minting a version DOI and submitting to the journal are separate actions and are absent from this driver.

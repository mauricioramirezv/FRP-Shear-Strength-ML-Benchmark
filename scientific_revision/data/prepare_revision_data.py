#!/usr/bin/env python3
"""Reconstruct paired and larger-compilation R1 data without changing the workbook.

Run from the revision root, for example:
  python data/prepare_revision_data.py --workbook PATH_TO_FROZEN_XLSX --out data

The 53-row pair uses an exact row_id join. Duplicate study/specimen identifiers
are represented explicitly in the descriptive census and are excluded as a
whole from the broad model-sensitivity cohort. No experimental value is imputed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
from pathlib import Path

import numpy as np
import pandas as pd


STUDY_MAP = {63: "S1", 53: "S2", 41: "S3", 42: "S4", 56: "S5", 57: "S6", 59: "S7", 10: "S8"}
MODEL_FIELDS = [
    "bw_mm", "d_mm", "df_mm", "a_d", "fc_MPa", "fsy_MPa", "rho_s",
    "fvy_MPa", "rho_sv", "tf_mm", "wf_mm", "sf_mm", "ffu_MPa", "Ef_GPa",
    "rho_fv", "WC", "alpha_f_deg", "FM", "V_kN", "Vf_kN",
]
NUMERIC_FIELDS = [c for c in MODEL_FIELDS if c not in ("WC", "FM")]
POSITIVE_FIELDS = ["bw_mm", "d_mm", "df_mm", "a_d", "fc_MPa", "tf_mm", "wf_mm", "sf_mm", "ffu_MPa", "Ef_GPa", "rho_fv"]
NONNEGATIVE_FIELDS = ["fsy_MPa", "rho_s", "fvy_MPa", "rho_sv"]
KEY = ["paper_ref", "specimen"]
EXPECTED_WORKBOOK_SHA256 = "6ecb4c23c3a989baf96afb0d6fa918860ad4685b6faa7e12e1b2b600d4d47e3a"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def study_labels(frame: pd.DataFrame, version: str) -> pd.DataFrame:
    d = frame.copy()
    d["study_id"] = d.paper_ref.map(lambda x: STUDY_MAP.get(int(x), f"SRC{int(x)}"))
    d["analysis_data_version"] = version
    return d


def add_derived(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    d["Ef_MPa"] = d.Ef_GPa * 1000.0
    d["rho_fv_fraction"] = d.rho_fv / 100.0
    d["frp_axial_rigidity_index"] = d.rho_fv_fraction * d.Ef_MPa
    d["normalized_Vf_scaled"] = d.Vf_kN * 1000.0 / (d.bw_mm * d.d_mm * np.sqrt(d.fc_MPa))
    return d


def write_csv(d: pd.DataFrame, out: Path, name: str) -> None:
    d.to_csv(out / name, index=False)


def numeric_descriptives(groups: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for group, frame in groups.items():
        for col in NUMERIC_FIELDS:
            x = pd.to_numeric(frame[col], errors="raise")
            rows.append({
                "group": group, "variable": col, "n_records": len(frame),
                "n_nonmissing": int(x.notna().sum()), "missing": int(x.isna().sum()),
                "mean": x.mean(), "sd": x.std(ddof=1), "minimum": x.min(),
                "q25": x.quantile(.25), "median": x.median(), "q75": x.quantile(.75),
                "maximum": x.max(), "n_campaigns": int(frame.paper_ref.nunique()),
            })
    return pd.DataFrame(rows)


def categorical_descriptives(groups: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for group, frame in groups.items():
        for col, levels in [("WC", ["S", "U", "C"]), ("FM", ["D", "R"])]:
            for level in levels:
                count = int(frame[col].eq(level).sum())
                rows.append({"group": group, "variable": col, "level": level,
                             "n": count, "denominator": len(frame), "percent": 100 * count / len(frame)})
            rows.append({"group": group, "variable": col, "level": "MISSING_OR_OTHER",
                         "n": int((~frame[col].isin(levels)).sum()), "denominator": len(frame),
                         "percent": 100 * (~frame[col].isin(levels)).mean()})
    return pd.DataFrame(rows)


def descriptive_smd(raw_pair: pd.DataFrame, excluded_groups: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for group, frame in excluded_groups.items():
        for col in NUMERIC_FIELDS:
            a, b = raw_pair[col], frame[col]
            denominator = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
            rows.append({"comparison": f"retained_raw_53_minus_{group}", "variable": col,
                         "n_retained": len(a), "n_excluded": len(b),
                         "mean_difference": a.mean() - b.mean(),
                         "standardized_mean_difference": (a.mean() - b.mean()) / denominator if denominator > 0 else np.nan,
                         "interpretation": "Descriptive only; no specimen-level independence or significance assumed."})
    return pd.DataFrame(rows)


def markdown_table(d: pd.DataFrame) -> str:
    # No optional tabulate dependency.
    cells = [[str(z).replace("|", "\\|").replace("\n", " ") for z in row] for row in d.astype(object).values]
    return "\n".join(["| " + " | ".join(map(str, d.columns)) + " |", "|" + "---|" * len(d.columns)] +
                     ["| " + " | ".join(row) + " |" for row in cells])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workbook", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    audit = out / "audit"
    audit.mkdir(exist_ok=True)
    workbook = args.workbook.resolve()
    sha_before = digest(workbook)
    if sha_before != EXPECTED_WORKBOOK_SHA256:
        raise ValueError("The input differs from the reviewed frozen workbook; review the provenance before continuing.")

    xls = pd.ExcelFile(workbook)
    sheets = {name: pd.read_excel(xls, name) for name in xls.sheet_names}
    raw = sheets["Master_Data"].copy()
    frozen = sheets["Dataset_v1_FROZEN"].copy()
    assert len(raw) == 392 and len(frozen) == 53
    assert raw.row_id.is_unique and frozen.row_id.is_unique
    assert not frozen.duplicated(KEY).any()
    assert frozen.paper_ref.nunique() == 8
    raw_index = raw.set_index("row_id", verify_integrity=True)
    columns = [c for c in frozen.columns if c in raw.columns]
    pair = raw_index.loc[frozen.row_id].reset_index()[columns].copy()
    pair["verification_status"] = "RAW_COMPILATION_COUNTERFACTUAL"
    pair["verified_layer_note"] = "Original Master_Data values for a retained row_id; not the verified layer."
    pair = add_derived(pair)
    verified = study_labels(frozen, "verified_53")
    pair = study_labels(pair, "raw_matched_53")
    assert verified.row_id.equals(pair.row_id)
    assert verified[KEY].equals(pair[KEY])
    assert np.array_equal(verified.Vf_kN, pair.Vf_kN)
    assert np.array_equal(verified.FM, pair.FM)
    source_urls = sheets["Final_Source_Traceability"].set_index("paper_ref")["Primary source URL"].str.strip().to_dict()
    corrections = []
    for i, v in verified.iterrows():
        r = pair.iloc[i]
        for c in MODEL_FIELDS:
            if v[c] != r[c] and not (pd.isna(v[c]) and pd.isna(r[c])):
                corrections.append({"row_id": v.row_id, "paper_ref": int(v.paper_ref), "study_id": v.study_id,
                                    "specimen": v.specimen, "variable": c, "raw_value": r[c], "verified_value": v[c],
                                    "delta": float(v[c] - r[c]), "source_sheet": "Master_Data → Dataset_v1_FROZEN",
                                    "source_url": source_urls[int(v.paper_ref)], "verified_layer_note": v.verified_layer_note})
    differences = pd.DataFrame(corrections)
    assert len(differences) == 29 and differences.row_id.nunique() == 21
    assert differences.variable.value_counts().to_dict() == {"rho_fv": 13, "ffu_MPa": 8, "Ef_GPa": 8}
    assert int(verified[MODEL_FIELDS].isna().sum().sum()) == 0
    write_csv(verified, out, "verified_53.csv")
    write_csv(pair, out, "raw_matched_53.csv")
    write_csv(differences, out, "cell_differences.csv")

    # Duplicate groups are a provenance ambiguity, never independent records.
    raw["canonical_key"] = raw.paper_ref.astype(int).astype(str) + "::" + raw.specimen.astype(str)
    frozen_keys = set(zip(frozen.paper_ref, frozen.specimen))
    raw["retained_in_frozen"] = [k in frozen_keys for k in zip(raw.paper_ref, raw.specimen)]
    duplicate_keys = set(raw.loc[raw.duplicated(KEY, keep=False), "canonical_key"])
    duplicate_records = []
    for (paper_ref, specimen), g in raw.groupby(KEY, sort=False):
        if len(g) > 1:
            conflicts = [c for c in MODEL_FIELDS if g[c].nunique(dropna=False) > 1]
            duplicate_records.append({"paper_ref": int(paper_ref), "specimen": specimen,
                                      "canonical_key": g.iloc[0].canonical_key, "occurrences": len(g),
                                      "row_ids": ";".join(g.row_id), "tables": ";".join(g.dataset),
                                      "conflicting_fields": ";".join(conflicts),
                                      "included_in_53": bool(g.retained_in_frozen.any()),
                                      "model_sensitivity_decision": "EXCLUDE_ALL_OCCURRENCES_AMBIGUOUS_KEY"})
    duplicates = pd.DataFrame(duplicate_records)
    assert len(duplicates) == 28 and duplicates.occurrences.sum() == 56
    assert not duplicates.included_in_53.any()
    write_csv(duplicates, audit, "duplicate_identifier_audit.csv")

    # Historical categories are recorded as evidence labels, not a new physical audit.
    historical_sensitivity = sheets["Sensitivity_Set"].set_index("row_id")["reason_not_strict"].to_dict()
    historical_unresolved = sheets["Unresolved_Set"].set_index("row_id")["unresolved_reason"].to_dict()
    raw["historical_sensitivity_reason"] = raw.row_id.map(historical_sensitivity).fillna("")
    raw["historical_unresolved_reason"] = raw.row_id.map(historical_unresolved).fillna("")
    raw["current_retention_status"] = np.where(raw.retained_in_frozen, "RETAINED_FROZEN_V1", "NOT_RETAINED_FROZEN_V1")
    raw["duplicate_identifier"] = raw.canonical_key.isin(duplicate_keys)
    raw["minimal_domain_valid"] = ((raw[POSITIVE_FIELDS] > 0).all(axis=1) & (raw[NONNEGATIVE_FIELDS] >= 0).all(axis=1)
                                     & raw[MODEL_FIELDS].notna().all(axis=1) & np.isfinite(raw[NUMERIC_FIELDS]).all(axis=1)
                                     & raw.WC.isin(["S", "U", "C"]) & raw.FM.isin(["D", "R"]))
    raw["positive_compatible_target"] = (raw.Vf_kN > 0) & (raw.Vf_kN <= raw.V_kN)
    raw["broad_sensitivity_include"] = (~raw.duplicate_identifier) & raw.minimal_domain_valid & raw.positive_compatible_target
    raw["broad_sensitivity_exclusion_reason"] = [
        ";".join(reason for condition, reason in [(bool(row.duplicate_identifier), "AMBIGUOUS_DUPLICATE_IDENTIFIER"),
                                                 (not bool(row.minimal_domain_valid), "MISSING_OR_INVALID_REQUIRED_INPUT"),
                                                 (row.Vf_kN <= 0, "VF_NOT_POSITIVE"), (row.Vf_kN > row.V_kN, "VF_EXCEEDS_TOTAL_SHEAR")]
                 if condition)
        for row in raw.itertuples(index=False)]
    write_csv(raw, out, "raw_compilation_occurrences_392.csv")

    # Descriptive-only canonical representation: the first occurrence in the
    # published table order. Its choice is flagged; an A2-preferred alternative
    # is exported to show that no hidden resolution of conflicting values occurs.
    canon = raw.drop_duplicates(KEY, keep="first").copy()
    assert len(canon) == 364
    canon["representative_policy"] = "DESCRIPTIVE_ONLY_FIRST_OCCURRENCE_A1_BEFORE_A2"
    alias_map = raw.groupby(KEY, sort=False).row_id.agg(lambda z: ";".join(z)).to_dict()
    canon["all_occurrence_ids"] = [alias_map[k] for k in zip(canon.paper_ref, canon.specimen)]
    canon["retention_class"] = [
        "RETAINED" if r.retained_in_frozen else
        "NOT_RETAINED_AMBIGUOUS_IDENTIFIER" if r.duplicate_identifier else
        "NOT_RETAINED_DOCUMENTED_SENSITIVITY" if r.historical_sensitivity_reason else
        "NOT_RETAINED_UNRECONCILED_OR_INELIGIBLE"
        for r in canon.itertuples(index=False)]
    write_csv(canon, out, "canonical_compilation_364_descriptive.csv")
    alternate = raw.drop_duplicates(KEY, keep="last").copy()
    alternate["representative_policy"] = "DESCRIPTIVE_ONLY_LAST_OCCURRENCE_A2_PREFERRED"
    write_csv(alternate, out, "canonical_compilation_364_alternate_descriptive.csv")
    unambiguous = raw.loc[~raw.duplicate_identifier].copy()
    broad = raw.loc[raw.broad_sensitivity_include].copy()
    assert len(unambiguous) == 336 and len(broad) == 331
    assert broad.paper_ref.nunique() == 49 and broad.row_id.is_unique and not broad.duplicated(KEY).any()
    assert int(broad[MODEL_FIELDS].isna().sum().sum()) == 0
    assert frozen.row_id.isin(broad.row_id).all()
    broad = study_labels(add_derived(broad), "raw_compilation_broad_331")
    unambiguous = study_labels(add_derived(unambiguous), "raw_compilation_unambiguous_336")
    broad["scientific_status"] = "UNVERIFIED_COMPILATION_SENSITIVITY_ONLY"
    unambiguous["scientific_status"] = "UNVERIFIED_COMPILATION_DESCRIPTIVE_ONLY"
    write_csv(broad, out, "broad_compilation_331.csv")
    write_csv(unambiguous, out, "broad_compilation_336.csv")
    membership_columns = ["row_id", "paper_ref", "source", "specimen", "canonical_key", "current_retention_status",
                          "duplicate_identifier", "minimal_domain_valid", "positive_compatible_target", "broad_sensitivity_include",
                          "broad_sensitivity_exclusion_reason", "historical_sensitivity_reason", "historical_unresolved_reason"]
    write_csv(raw[membership_columns], audit, "broad_sensitivity_membership.csv")

    excluded = canon.loc[~canon.retained_in_frozen].copy()
    excluded_unambiguous = unambiguous.loc[~unambiguous.retained_in_frozen].copy()
    excluded_alt = alternate.loc[~alternate.retained_in_frozen].copy()
    assert len(excluded) == 311 and len(excluded_unambiguous) == 283
    groups = {"retained_raw_53": pair, "retained_verified_53": verified,
              "not_retained_canonical_311": excluded, "not_retained_unambiguous_283": excluded_unambiguous,
              "not_retained_alternate_311": excluded_alt, "raw_unambiguous_336": unambiguous,
              "raw_broad_331": broad}
    num = numeric_descriptives(groups)
    cat = categorical_descriptives(groups)
    write_csv(num, out, "retained_excluded_numeric.csv")
    write_csv(cat, out, "retained_excluded_categorical.csv")
    write_csv(descriptive_smd(pair, {"not_retained_canonical_311": excluded,
                                     "not_retained_unambiguous_283": excluded_unambiguous}), out, "retained_excluded_smd_descriptive.csv")

    campaigns = []
    for ref, c in canon.groupby("paper_ref"):
        orig = raw.loc[raw.paper_ref.eq(ref)]
        campaigns.append({"paper_ref": int(ref), "study_id": STUDY_MAP.get(int(ref), f"SRC{int(ref)}"),
                          "source": c.iloc[0].source, "compiled_occurrences": len(orig), "unique_identifiers": len(c),
                          "retained_identifiers": int(c.retained_in_frozen.sum()),
                          "not_retained_identifiers": int((~c.retained_in_frozen).sum()),
                          "ambiguous_identifiers": int(c.duplicate_identifier.sum()),
                          "broad_sensitivity_n": int(orig.broad_sensitivity_include.sum())})
    campaign_table = pd.DataFrame(campaigns)
    write_csv(campaign_table, out, "retention_by_source.csv")

    inventory = pd.DataFrame([{"sheet": s, "rows": len(d), "columns": len(d.columns),
                               "column_names": ";".join(map(str, d.columns))} for s, d in sheets.items()])
    write_csv(inventory, audit, "workbook_sheet_inventory.csv")
    historical_overlap = int(sheets["Unresolved_Set"].row_id.isin(frozen.row_id).sum())
    warnings = pd.DataFrame([
        {"item": "Global_Audit_Summary strict rows", "historical_value": "15", "current_evidence": "Dataset_v1_FROZEN: 53", "action": "Treat old summary as historical; use frozen membership."},
        {"item": "Global_Audit_Summary unique identifiers", "historical_value": "365", "current_evidence": "364 after 27 cross-table and one within-A1 repeated identifier", "action": "Use exact paper_ref/specimen key deduplication."},
        {"item": "Unresolved_Set", "historical_value": "343 occurrences", "current_evidence": f"Contains {historical_overlap} occurrences subsequently retained in the frozen table", "action": "Do not use the historical sheet as the current exclusion set."},
        {"item": "Claim of 43 records excluded pending reconciliation", "historical_value": "43 in current manuscript", "current_evidence": "No current 43-row hold register identified in workbook; source reference 52 has 43 raw occurrences, which alone does not establish that claim", "action": "Reconcile the exact claimed cohort or replace the unsupported global count with the reproducible 311 not-retained census."},
    ])
    write_csv(warnings, audit, "historical_register_warnings.csv")

    summary = {
        "workbook_sha256": sha_before, "n_sheets_read": len(sheets), "n_raw_occurrences": len(raw),
        "n_unique_identifiers": len(canon), "n_retained": len(verified), "n_retained_campaigns": 8,
        "n_not_retained_unique": len(excluded), "n_duplicate_identifiers": len(duplicates),
        "n_duplicate_occurrences": int(duplicates.occurrences.sum()), "n_unambiguous": len(unambiguous),
        "n_broad": len(broad), "n_broad_campaigns": int(broad.paper_ref.nunique()),
        "broad_failure_modes": {str(k): int(v) for k, v in broad.FM.value_counts().items()},
        "n_corrected_cells": len(differences), "n_corrected_records": int(differences.row_id.nunique()),
        "correction_fields": {str(k): int(v) for k, v in differences.variable.value_counts().items()},
        "target_and_failure_labels_unchanged": True, "study_map": STUDY_MAP,
        "paired_join": "Exact row_id, preserving Dataset_v1_FROZEN order; no duplicate retained key.",
        "broad_rule": "Exclude every occurrence of ambiguous paper_ref/specimen keys; require complete, finite, domain-valid X and known WC/FM; require 0 < Vf <= V.",
        "broad_interpretation": "Raw as-compiled source-labelled sensitivity; not primary-verified or guaranteed physically harmonized. Known experimental exclusions remain flags, not silently corrected data.",
        "descriptive_canonical_rule": "First raw table occurrence (A1 before A2), duplicate conflicts flagged; last-occurrence alternative and unambiguous-only tables also supplied.",
        "historical_unresolved_rows_now_retained": historical_overlap,
        "no_training_executed_by_data_preparation": True,
        "environment": {"python": platform.python_version(), "pandas": pd.__version__, "numpy": np.__version__},
    }
    (audit / "data_preparation_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    paired = {"n": 53, "campaigns": 8, "changes": 29, "rows_changed": 21,
              "differences_by_variable": summary["correction_fields"], "targets_and_labels_unchanged": True,
              "join": summary["paired_join"], "study_map": STUDY_MAP, "workbook_sha256": sha_before,
              "audited_fields": MODEL_FIELDS, "columns": verified.columns.tolist(), "raw_derived_fields_recomputed": True}
    (audit / "paired_data_validation.json").write_text(json.dumps(paired, indent=2, ensure_ascii=False))

    required = ["bw_mm", "d_mm", "df_mm", "a_d", "Vf_kN"]
    display_rows = []
    for c in required:
        row = {"Variable": c}
        for label, key in [("Retenidos, originales (n=53)", "retained_raw_53"), ("No retenidos (n=311)", "not_retained_canonical_311"),
                           ("No retenidos sin claves ambiguas (n=283)", "not_retained_unambiguous_283")]:
            z = num.loc[num.group.eq(key) & num.variable.eq(c)].iloc[0]
            row[label] = f"{z['median']:.3g} [{z.q25:.3g}, {z.q75:.3g}]"
        display_rows.append(row)
    n_broad_documented_exceptions = int(broad.historical_sensitivity_reason.ne("").sum())
    report = f"""# Preparación científica de los datos — SCI-26-3516.R1

## 1. Resultados comprobados

Se leyeron las {len(sheets)} hojas del Excel congelado, sin modificarlo. SHA-256: `{sha_before}`.

La unión exacta por `row_id` recuperó los mismos 53 especímenes originales y corregidos, en el mismo orden. Se comprobaron 29 diferencias en 21 especímenes: 8 valores de resistencia FRP, 8 de módulo FRP y 13 de cuantía FRP. Los valores de `Vf_kN` y `FM` son idénticos en ambas versiones. Los campos derivados de la versión original se recalcularon desde sus propios datos para evitar mezclar capas.

`verified_53.csv` reproduce los datos de `Dataset_v1_FROZEN`; `raw_matched_53.csv` usa `Master_Data` para esos mismos IDs. No se agregaron ni eliminaron especímenes del conjunto congelado. `cell_differences.csv` contiene cada cambio, la nota de la capa verificada y el enlace de fuente que conserva el Excel. Estos enlaces documentan la auditoría previa; su presencia no constituye una nueva inspección independiente de los informes experimentales.

El código de campaña `study_id` reproduce Tabla S1: 63→S1, 53→S2, 41→S3, 42→S4, 56→S5, 57→S6, 59→S7, 10→S8. `paper_ref` es la variable de agrupación numérica; ambos identificadores están excluidos de los predictores.

## 2. Selección y duplicados

Hay 392 ocurrencias de 49 referencias, pero 364 claves únicas `(paper_ref, specimen)`. Son 27 claves repetidas entre A1/A2 y una clave repetida dentro de A1, B20-02. Las 28 claves tienen diferencias en al menos un campo auditado; ninguna forma parte del conjunto retenido de 53.

Quedan **311 identificadores no retenidos**, incluyendo 28 con representaciones conflictivas y 283 sin ese tipo de ambigüedad. Los descriptivos de los 311 usan explícitamente la primera ocurrencia por orden de la compilación (A1 antes de A2); no se interpreta esta elección como una reconciliación. Se entregan también la alternativa con última ocurrencia y el subconjunto de 283 sin claves repetidas.

El registro histórico `Unresolved_Set` no es una lista actual de exclusiones: incluye {historical_overlap} filas que se incorporaron después al congelado. `Global_Audit_Summary` también conserva cifras de una etapa anterior (15 estrictos; 365 identificadores). Se registra esa diferencia de versiones y no se sobrescriben las hojas históricas.

No se identificó en las hojas del Excel un registro actual que delimite exactamente los **43 pendientes** mencionados en el manuscrito. La referencia 52, Alzate et al., tiene 43 ocurrencias, pero esa coincidencia no demuestra el alcance de la afirmación. Debe conciliarse ese subconjunto o sustituirse la afirmación global por el censo verificable de 53 retenidos y 311 no retenidos.

## 3. Retenidos y no retenidos

La comparación principal usa los **valores originales** para ambos grupos y presenta por separado los 53 corregidos. Así no se confunde el efecto de selección con el efecto de corrección. No hay valores ausentes en los 20 campos auditados. Los estadísticos son descriptivos; no se asume independencia entre especímenes de una campaña ni se calculan p-valores de selección.

Mediana [percentil 25, percentil 75]:

{markdown_table(pd.DataFrame(display_rows))}

Las tablas `retained_excluded_numeric.csv`, `retained_excluded_categorical.csv` y `retained_excluded_smd_descriptive.csv` contienen geometría, propiedades, configuración de envoltura, modo de fallo y `Vf`. `retention_by_source.csv` conserva el denominador y número retenido por referencia. Las observaciones no retenidas conservan las limitaciones de las respuestas y definiciones originales; estos descriptivos no las convierten en mediciones verificadas.

## 4. Cohorte ampliada para sensibilidad

**`broad_compilation_331.csv`: 331 registros únicos de 49 referencias.** Se aplicaron criterios explícitos antes de entrenar: excluir las 56 ocurrencias de las 28 claves ambiguas; exigir predictores completos, finitos y en dominio, códigos WC/FM válidos y `0 < Vf <= V`. Las dimensiones, `fc`, propiedades FRP y separación son estrictamente positivas; los parámetros de acero que admiten ausencia son no negativos. Después de retirar las claves ambiguas quedaron 336 registros; se excluyeron cuatro con `Vf=0` y uno con `Vf>V` para la cohorte 331. No se corrigió ningún valor de esa compilación.

La cohorte contiene 234 casos D y 97 R. Todos los 53 retenidos aparecen en ella con sus valores **originales**, lo que permite comparar el efecto de ampliar la compilación sin mezclar versiones del conjunto pequeño.

Esta cohorte es una **sensibilidad de la compilación no verificada**, no una ampliación del dataset experimental auditado. Conserva {n_broad_documented_exceptions} registros que las hojas históricas marcaron explícitamente como sensibles por diferencias de elegibilidad/estado de carga; sus motivos acompañan cada fila. También puede contener discrepancias de unidades o definiciones no detectables por filtros algebraicos. Los resultados de esta sensibilidad deben interpretarse como contraste de protocolos bajo la compilación publicada, sin sustituir las conclusiones del conjunto verificado.

`broad_compilation_336.csv` conserva los cuatro ceros y el valor `Vf>V` sólo para descripción; no es la cohorte principal de entrenamiento. El archivo de membresía explica la decisión para cada una de las 392 ocurrencias. Los 49 grupos son referencias de procedencia; no se garantiza independencia entre publicaciones que puedan haber reutilizado campañas.

## 5. Reproducibilidad y alcance

Ejecutar `python data/prepare_revision_data.py --workbook RUTA_EXCEL --out data` desde la carpeta de revisión. Se exige la huella del Excel auditado. El manifiesto registra las huellas de salidas y código.

Este trabajo cierra la reconstrucción emparejada y los descriptivos de retención. El cierre de R1-M2 exige además comparar modelos entrenados sobre ambas versiones; el de R1-M3 exige además el contraste aleatorio–LOSO en la cohorte ampliada. Estas dos ejecuciones corresponden al motor de modelos de la revisión y no se afirman realizadas por este script.
"""
    (out / "DATA_AUDIT_R1.md").write_text(report, encoding="utf-8")
    assert digest(workbook) == sha_before
    manifest = {str(p.relative_to(out)): digest(p) for p in sorted(out.rglob("*"))
                if p.is_file() and p.name != "SHA256SUMS.json"}
    (audit / "SHA256SUMS.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()

# Preparación científica de los datos — SCI-26-3516.R1

## 1. Resultados comprobados

Se leyeron las 76 hojas del Excel congelado, sin modificarlo. SHA-256: `6ecb4c23c3a989baf96afb0d6fa918860ad4685b6faa7e12e1b2b600d4d47e3a`.

La unión exacta por `row_id` recuperó los mismos 53 especímenes originales y corregidos, en el mismo orden. Se comprobaron 29 diferencias en 21 especímenes: 8 valores de resistencia FRP, 8 de módulo FRP y 13 de cuantía FRP. Los valores de `Vf_kN` y `FM` son idénticos en ambas versiones. Los campos derivados de la versión original se recalcularon desde sus propios datos para evitar mezclar capas.

`verified_53.csv` reproduce los datos de `Dataset_v1_FROZEN`; `raw_matched_53.csv` usa `Master_Data` para esos mismos IDs. No se agregaron ni eliminaron especímenes del conjunto congelado. `cell_differences.csv` contiene cada cambio, la nota de la capa verificada y el enlace de fuente que conserva el Excel. Estos enlaces documentan la auditoría previa; su presencia no constituye una nueva inspección independiente de los informes experimentales.

El código de campaña `study_id` reproduce Tabla S1: 63→S1, 53→S2, 41→S3, 42→S4, 56→S5, 57→S6, 59→S7, 10→S8. `paper_ref` es la variable de agrupación numérica; ambos identificadores están excluidos de los predictores.

## 2. Selección y duplicados

Hay 392 ocurrencias de 49 referencias, pero 364 claves únicas `(paper_ref, specimen)`. Son 27 claves repetidas entre A1/A2 y una clave repetida dentro de A1, B20-02. Las 28 claves tienen diferencias en al menos un campo auditado; ninguna forma parte del conjunto retenido de 53.

Quedan **311 identificadores no retenidos**, incluyendo 28 con representaciones conflictivas y 283 sin ese tipo de ambigüedad. Los descriptivos de los 311 usan explícitamente la primera ocurrencia por orden de la compilación (A1 antes de A2); no se interpreta esta elección como una reconciliación. Se entregan también la alternativa con última ocurrencia y el subconjunto de 283 sin claves repetidas.

El registro histórico `Unresolved_Set` no es una lista actual de exclusiones: incluye 38 filas que se incorporaron después al congelado. `Global_Audit_Summary` también conserva cifras de una etapa anterior (15 estrictos; 365 identificadores). Se registra esa diferencia de versiones y no se sobrescriben las hojas históricas.

No se identificó en las hojas del Excel un registro actual que delimite exactamente los **43 pendientes** mencionados en el manuscrito. La referencia 52, Alzate et al., tiene 43 ocurrencias, pero esa coincidencia no demuestra el alcance de la afirmación. Debe conciliarse ese subconjunto o sustituirse la afirmación global por el censo verificable de 53 retenidos y 311 no retenidos.

## 3. Retenidos y no retenidos

La comparación principal usa los **valores originales** para ambos grupos y presenta por separado los 53 corregidos. Así no se confunde el efecto de selección con el efecto de corrección. No hay valores ausentes en los 20 campos auditados. Los estadísticos son descriptivos; no se asume independencia entre especímenes de una campaña ni se calculan p-valores de selección.

Mediana [percentil 25, percentil 75]:

| Variable | Retenidos, originales (n=53) | No retenidos (n=311) | No retenidos sin claves ambiguas (n=283) |
|---|---|---|---|
| bw_mm | 150 [75, 250] | 150 [150, 250] | 152 [150, 250] |
| d_mm | 250 [155, 303] | 265 [233, 362] | 280 [250, 362] |
| df_mm | 300 [180, 350] | 300 [250, 350] | 300 [300, 360] |
| a_d | 2.95 [2.2, 3.2] | 2.9 [2.6, 3.5] | 3 [2.7, 3.5] |
| Vf_kN | 49.1 [15.4, 77] | 52.8 [34.8, 82.4] | 55.9 [35, 85.5] |

Las tablas `retained_excluded_numeric.csv`, `retained_excluded_categorical.csv` y `retained_excluded_smd_descriptive.csv` contienen geometría, propiedades, configuración de envoltura, modo de fallo y `Vf`. `retention_by_source.csv` conserva el denominador y número retenido por referencia. Las observaciones no retenidas conservan las limitaciones de las respuestas y definiciones originales; estos descriptivos no las convierten en mediciones verificadas.

## 4. Cohorte ampliada para sensibilidad

**`broad_compilation_331.csv`: 331 registros únicos de 49 referencias.** Se aplicaron criterios explícitos antes de entrenar: excluir las 56 ocurrencias de las 28 claves ambiguas; exigir predictores completos, finitos y en dominio, códigos WC/FM válidos y `0 < Vf <= V`. Las dimensiones, `fc`, propiedades FRP y separación son estrictamente positivas; los parámetros de acero que admiten ausencia son no negativos. Después de retirar las claves ambiguas quedaron 336 registros; se excluyeron cuatro con `Vf=0` y uno con `Vf>V` para la cohorte 331. No se corrigió ningún valor de esa compilación.

La cohorte contiene 234 casos D y 97 R. Todos los 53 retenidos aparecen en ella con sus valores **originales**, lo que permite comparar el efecto de ampliar la compilación sin mezclar versiones del conjunto pequeño.

Esta cohorte es una **sensibilidad de la compilación no verificada**, no una ampliación del dataset experimental auditado. Conserva 16 registros que las hojas históricas marcaron explícitamente como sensibles por diferencias de elegibilidad/estado de carga; sus motivos acompañan cada fila. También puede contener discrepancias de unidades o definiciones no detectables por filtros algebraicos. Los resultados de esta sensibilidad deben interpretarse como contraste de protocolos bajo la compilación publicada, sin sustituir las conclusiones del conjunto verificado.

`broad_compilation_336.csv` conserva los cuatro ceros y el valor `Vf>V` sólo para descripción; no es la cohorte principal de entrenamiento. El archivo de membresía explica la decisión para cada una de las 392 ocurrencias. Los 49 grupos son referencias de procedencia; no se garantiza independencia entre publicaciones que puedan haber reutilizado campañas.

## 5. Reproducibilidad y alcance

Ejecutar `python data/prepare_revision_data.py --workbook RUTA_EXCEL --out data` desde la carpeta de revisión. Se exige la huella del Excel auditado. El manifiesto registra las huellas de salidas y código.

Este trabajo cierra la reconstrucción emparejada y los descriptivos de retención. El cierre de R1-M2 exige además comparar modelos entrenados sobre ambas versiones; el de R1-M3 exige además el contraste aleatorio–LOSO en la cohorte ampliada. Estas dos ejecuciones corresponden al motor de modelos de la revisión y no se afirman realizadas por este script.

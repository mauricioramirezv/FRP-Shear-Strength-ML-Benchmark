# Versionamiento

## Identidades

| Identidad | Valor | Significado |
| --- | --- | --- |
| Paquete | `1.0.0-rc.1` | Primera candidata organizada para Codex/GitHub. |
| Etiqueta prevista | `v1.0.0-rc.1` | Nombre para un commit cuando se cree realmente; todavía no se creó. |
| Datos | `v1` | Excel histórico de 53 registros, con hash conservado. |
| Revisión | `SCI-26-3516.R1` | Revisión científica/editorial. |
| Base Git | `116a20521db577fdc87d6ed878247e02be8b9842` | Commit real existente. |

`rc.1` identifica una candidata previa a una versión estable conforme al formato de [Semantic Versioning](https://semver.org/spec/v2.0.0.html). No se presume una versión 1.0.0 previa.

## Contrato público

La interfaz versionada comprende opciones documentadas de los cinco helpers, esquema del manifiesto y rutas públicas. La investigación conserva además protocolos, datos y hashes propios.

| Cambio | Siguiente versión de ejemplo |
| --- | --- |
| Ajustes en fase candidata | `1.0.0-rc.2` |
| Primera versión estable del contrato técnico | `1.0.0` |
| Corrección compatible posterior | `1.0.1` |
| Función compatible nueva | `1.1.0` |
| Cambio incompatible de CLI/esquema/estructura | `2.0.0` |

La estabilidad técnica no significa aceptación editorial ni resolución de discrepancias experimentales.

## Nueva versión

1. Trabajar en rama y registrar cambios conservando evidencia anterior.
2. Actualizar `VERSION`, `CHANGELOG.md` y versión/campos de `package_manifest.json`.
3. Comprobar los manifiestos históricos y científicos. Una investigación modificada se conserva como una nueva revisión, con protocolo propio.
4. Regenerar deliberadamente el inventario de entrega para las rutas públicas revisadas, con tamaño y SHA-256. Excluir entornos, privados y resultados temporales. El manifiesto omite su propio hash para evitar autorreferencia.
5. Verificar, crear el commit y revisar su contenido. La etiqueta identifica ese commit exacto cuando se publique esa versión.
6. Registrar URLs/DOI solo después de verificar que la release/archivo existen. Un DOI antiguo de datos no identifica nuevos resultados.

El ZIP tiene además un SHA-256 externo. Los hashes detectan modificaciones, pero no son una firma de identidad del autor.

## Commits

Usar mensajes concretos: `chore: prepare R1 Codex project v1.0.0-rc.1`, `docs: clarify S5 limitations`, `fix: preserve UTF-8 in subprocesses`. Utilizar la identidad Git real. El historial se obtiene mediante clonación; no se reconstruyen commits ficticios.

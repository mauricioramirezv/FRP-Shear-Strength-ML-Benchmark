# Prompt para preparar el proyecto local

Copie el bloque siguiente en Codex después de abrir la carpeta extraída.

```text
Trabaja con este proyecto Paper Structures / FRP-Shear-Strength-ML-Benchmark.

Lee AGENTS.md, README.md, INICIO_CODEX.md, docs/VERSIONING.md, docs/KNOWN_LIMITATIONS.md y package_manifest.json. El paquete ya contiene el código, los datos y los resultados científicos; continúa a partir de ellos.

Mi objetivo en esta tarea es dejar el proyecto local listo para trabajar y posteriormente subirlo a GitHub con su README y versionamiento.

1. Identifica la raíz del paquete y comprueba Python y Git. Ejecuta scripts/verify_project.py y scripts/check_environment.py. No instales paquetes ni ejecutes entrenamientos completos para esta preparación.
2. Si esta carpeta todavía no es un clon Git, ejecuta primero scripts/prepare_git.py --destination ../FRP-git --plan y después el mismo comando sin --plan. Si ../FRP-git ya existe, comprueba su estado y utiliza --existing solamente si es el clon correcto y está limpio. No sobrescribas cambios ni reinicies el historial.
3. El repositorio es https://github.com/mauricioramirezv/FRP-Shear-Strength-ML-Benchmark.git. La base documentada es 116a20521db577fdc87d6ed878247e02be8b9842. La rama de trabajo es sci-r1-scientific-revision-2026-12-14 y la versión preparada es 1.0.0-rc.1. Si la base cambió, revisa las diferencias y explica la integración necesaria conservando el trabajo existente.
4. Continúa las verificaciones en el clon preparado: scripts/verify_project.py, python -m unittest discover -s tests -v y git diff --check. Si el entorno coincide exactamente, puedes ejecutar el plan y las siete etapas smoke en destinos nuevos. Mantén los archivos científicos originales y los hashes.
5. Comprueba README, VERSION, CHANGELOG y los manifiestos. Conserva los pendientes S3/S5, ejemplos Alzate/ACI y supuestos de armonización. Distingue restauración de resultados, smoke y entrenamiento completo.
6. Deja los cambios locales listos para revisión. No publiques en esta tarea. Informa la ruta exacta que debo abrir después, rama, commit base, archivos cambiados, pruebas realizadas y cualquier discrepancia del entorno.

Puedes realizar todas las acciones locales descritas sin pedirme confirmaciones adicionales. Si un paso falla, conserva los archivos y explica el error observado.
```

El prompt específico para publicar después está en `docs/GITHUB_WORKFLOW.md`.

# Abrir el proyecto en Codex y continuar en GitHub

**Proyecto:** Paper Structures / FRP-Shear-Strength-ML-Benchmark.

**Versión preparada:** `1.0.0-rc.1`.

**Repositorio existente:** https://github.com/mauricioramirezv/FRP-Shear-Strength-ML-Benchmark

## 1. Extraer y abrir

Extraiga el ZIP en una ruta corta, por ejemplo `C:\Proyectos\FRP_Entrega`. Abra en Visual Studio Code la carpeta que contiene `README.md`, `AGENTS.md`, `VERSION` y `scientific_revision`. Puede abrir también `FRP_Structures.code-workspace`. No necesita crear otro proyecto vacío ni copiar archivos a mano.

Abra Codex y pegue el contenido de `PROMPT_CODEX.md`. Git y Python deben estar instalados para preparar el repositorio. Python 3.10 o superior basta para los helpers; el entrenamiento usa una versión exacta diferente, explicada más abajo.

Las tareas incluidas en VS Code usan el comando `python` disponible en PATH. Para comprobar o ejecutar el entorno científico seleccionado, use el ejecutable explícito de `.venv` de los ejemplos siguientes.

La documentación oficial explica [Codex en VS Code](https://learn.chatgpt.com/docs/codex/ide) y [AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md).

## 2. Lo que hará Codex

1. Leer las instrucciones y verificar los archivos y los resultados archivados.
2. Clonar el repositorio existente en una carpeta vecina nueva, por ejemplo `C:\Proyectos\FRP-git`.
3. Comprobar que `main` sigue en la base documentada y crear la rama `sci-r1-scientific-revision-2026-12-14`.
4. Incorporar los archivos de esta entrega conservando el historial anterior.
5. Mostrar el estado Git, las verificaciones y la ruta de la carpeta preparada.

El clon nuevo fija `core.autocrlf=false` solo en ese repositorio para conservar los hashes al trabajar en Windows.

La carpeta del ZIP permite inspeccionar todo el código sin conexión. La carpeta `FRP-git` es la copia con el historial Git real. Una vez preparada, abra **esa carpeta** para continuar. Las modificaciones quedan pendientes de commit; la preparación no sube archivos.

Si prefiere ejecutarlo usted, desde la carpeta extraída:

```powershell
python scripts/verify_project.py
python scripts/prepare_git.py --destination ../FRP-git --plan
python scripts/prepare_git.py --destination ../FRP-git
```

Para un clon ya existente y limpio:

```powershell
python scripts/prepare_git.py --existing C:/Proyectos/FRP-git --plan
python scripts/prepare_git.py --existing C:/Proyectos/FRP-git
```

No use `git init` para reemplazar el historial existente. Si el destino contiene cambios, existe la rama o `origin/main` avanzó, el helper explica la situación y evita la importación automática. Codex puede revisar el caso conservando el trabajo local.

## 3. Comprobar el entorno de análisis

Abrir, verificar y restaurar no requiere instalar paquetes científicos:

```powershell
python scripts/check_environment.py
python scripts/run_science.py restore --destination ../FRP_R1_restored
```

Para volver a ejecutar análisis, se exige **Python 3.12.16** y las 19 versiones del archivo `scientific_revision/protocol/requirements.lock.txt`. Con el intérprete exacto instalado:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip install -r scientific_revision/protocol/requirements.lock.txt
.\.venv\Scripts\python.exe scripts/check_environment.py --strict
.\.venv\Scripts\python.exe scripts/run_science.py plan --destination ../FRP_R1_plan
.\.venv\Scripts\python.exe scripts/run_science.py smoke --destination ../FRP_R1_smoke
```

La selección `py -3.12` no garantiza el parche 3.12.16: compruebe la salida. Si la versión exacta o un paquete no está disponible, registre la discrepancia. El paquete puede abrirse y verificarse mientras se resuelve ese entorno. La instalación desde cero y la ejecución nativa en Windows no se probaron en esta entrega.

Los wrappers propagan `PYTHONUTF8=1` a los subprocesos. Si ejecuta directamente los scripts originales en PowerShell, establezca antes `$env:PYTHONUTF8 = "1"`. Use una ruta corta, porque los resultados restaurados tienen subdirectorios.

El modo `smoke` ejecuta siete etapas de datos y mecánica. Para volver a entrenar y ejecutar las 31 etapas:

```powershell
.\.venv\Scripts\python.exe scripts/run_science.py reproduce --destination ../FRP_R1_nueva_ejecucion --jobs 4
```

Cada destino debe ser nuevo. El entrenamiento completo no es necesario para comprobar la integridad de esta entrega.

## 4. Subir después a GitHub

Abra `docs/GITHUB_WORKFLOW.md`. Allí están los comandos y un segundo prompt que pide a Codex crear el commit y subir los archivos concretos a la rama indicada. El flujo conserva `main` y permite revisar los cambios antes de integrarlos.

`VERSION` y `CHANGELOG.md` ya están preparados. La etiqueta candidata será `v1.0.0-rc.1` cuando se cree sobre el commit real. No existe un DOI nuevo por el hecho de tener un número de versión.

## 5. Qué contiene y qué se verificó

Incluye el material histórico recuperado de GitHub y el paquete científico R1 completo, con 3.096 entradas científicas archivadas. La entrega agrega README, guía, prompt, instrucciones de agente, controles Git, entorno e integridad.

Se comprobó la restauración de los 3.096 archivos, el plan de 31 etapas y siete etapas de datos/mecánica. Se conservan los resultados de entrenamiento archivados; no se ejecutó aquí un reentrenamiento completo. Los detalles y límites están en `provenance/HANDOFF_VALIDATION.json` y `docs/KNOWN_LIMITATIONS.md`.

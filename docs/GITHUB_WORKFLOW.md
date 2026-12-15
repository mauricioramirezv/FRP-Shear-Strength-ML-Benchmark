# Integrar y publicar la versión desde Codex

## Destino

- Repositorio existente: https://github.com/mauricioramirezv/FRP-Shear-Strength-ML-Benchmark
- Rama preparada: `sci-r1-scientific-revision-2026-12-14`.
- Versión del paquete: `1.0.0-rc.1`.
- Etiqueta candidata, cuando se cree: `v1.0.0-rc.1`.

La carpeta extraída no contiene `.git`. `scripts/prepare_git.py` clona o utiliza un clon limpio y conserva su historial. Al terminar, trabaje desde ese clon. La base que se inspeccionó el 14 de diciembre de 2026 es `116a20521db577fdc87d6ed878247e02be8b9842`.

## 1. Verificar y preparar el commit

Desde la raíz del clon preparado:

```powershell
git status --short
git branch --show-current
git remote -v
python scripts/verify_project.py
python -m unittest discover -s tests -v
git diff --check
python scripts/stage_project.py
python scripts/stage_project.py --stage
git diff --cached --stat
git diff --cached --check
```

El staging usa exclusivamente las rutas del manifiesto y el manifiesto mismo. Primero imprime el plan; `--stage` las incorpora al índice. Rechaza un índice que ya contiene otro trabajo. Revise el diff antes del commit.

```powershell
git config --get user.name
git config --get user.email
git commit -m "chore: prepare R1 Codex project v1.0.0-rc.1"
```

Utilice su identidad real de Git. Si no está configurada, establézcala localmente con su nombre y correo antes del commit. El paquete no inventa ni configura esa identidad.

## 2. Subir la rama

Cuando decida publicar este contenido:

```powershell
git push -u origin sci-r1-scientific-revision-2026-12-14
```

Compruebe en GitHub que la rama y el commit existen y que el README se visualiza correctamente. Para integrar después, abra un pull request hacia `main` y revise el diff. Los comandos anteriores no modifican `main` ni hacen merge.

Si el push falla por autenticación, acceso, cambios remotos o una revisión de aprobación, conserve el commit local y resuelva el error concreto. No use force-push ni otra vía para eludir una denegación.

## 3. Etiqueta y release

Crear la etiqueta identifica un commit; publicar una release añade una entrega en GitHub. Son acciones separadas. Cuando decida archivar la candidata ya subida, compruebe antes que el árbol esté limpio y que no exista el nombre:

```powershell
git status --short
git log -1 --oneline
git tag --list v1.0.0-rc.1
git ls-remote --tags origin refs/tags/v1.0.0-rc.1
git tag -a v1.0.0-rc.1 -m "FRP scientific revision R1 - candidate 1.0.0-rc.1"
git push origin refs/tags/v1.0.0-rc.1
```

Los dos últimos comandos solo corresponden si las verificaciones anteriores muestran un árbol limpio y ninguna etiqueta existente. Si el nombre ya existe, compruebe a qué commit apunta en lugar de moverlo o recrearlo. En GitHub puede crear una **pre-release** asociada a esa etiqueta y usar `CHANGELOG.md` como base de sus notas. El nombre rc.1 no debe presentarse como versión científica sin limitaciones.

La versión Zenodo y su DOI se registran únicamente después de que esa versión específica se haya archivado. No hay automatización de publicación ni generación de DOI en este paquete.

## Prompt para que Codex publique la rama

Copie este texto cuando esté trabajando en el clon y quiera realizar la subida:

```text
Publica los archivos de este proyecto enumerados en package_manifest.json y el propio manifiesto en el repositorio público https://github.com/mauricioramirezv/FRP-Shear-Strength-ML-Benchmark, rama sci-r1-scientific-revision-2026-12-14.

Lee AGENTS.md y docs/GITHUB_WORKFLOW.md. Esta instrucción incluye el código, datos, documentación, tablas y archivos de resultados científicos identificados en ese manifiesto. Usa la identidad Git real que tengo configurada.

Comprueba origin, rama, base y estado del árbol. Ejecuta la verificación de integridad y las pruebas del helper; no reentrenes modelos. Prepara únicamente las rutas del manifiesto con scripts/stage_project.py, revisa el diff, crea el commit de 1.0.0-rc.1 y haz push de la rama. Si el commit ya existe y coincide, continúa con la subida sin duplicarlo.

Conserva el historial, los datos congelados y las limitaciones científicas. Mantén main como está. No incluyas otros archivos locales ni crees una release, una etiqueta o un DOI en esta tarea. No realices force-push.

Verifica la rama y el commit en GitHub y devuélveme su URL, SHA y las comprobaciones realizadas. Si una revisión automática o la autenticación rechaza la acción, informa exactamente del rechazo y conserva el commit local.
```

## Alcance de las comprobaciones de esta entrega

El repositorio remoto se inspeccionó mediante su API y se verificaron los 13 blobs históricos. En el entorno de preparación, el intento de `git clone` por HTTPS no se completó debido a un certificado de la cadena TLS no reconocido. No se deshabilitó TLS. El flujo del helper se prueba con repositorios locales aislados; la conexión HTTPS del equipo del autor se comprueba al ejecutarlo allí. No se han creado nuevos objetos, ramas, tags o releases en GitHub durante esta entrega.

Referencias: [git clone](https://git-scm.com/docs/git-clone), [git push](https://git-scm.com/docs/git-push), [git tag](https://git-scm.com/docs/git-tag).

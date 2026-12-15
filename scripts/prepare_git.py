#!/usr/bin/env python3
"""Import the verified delivery into the real Git history without publishing it.

This helper uses only the Python standard library. It never stages, commits,
pushes, tags, changes Git identity, or initializes a replacement Git history.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Sequence
from urllib.parse import urlsplit


MANIFEST_NAME = "package_manifest.json"
EXPECTED_REPOSITORY = "mauricioramirezv/frp-shear-strength-ml-benchmark"
ALLOWED_REPLACEMENTS = frozenset({"README.md", ".gitignore"})
_DEVICE_NAMES = {"CON", "PRN", "AUX", "NUL", "CLOCK$"} | {
    prefix + suffix
    for prefix in ("COM", "LPT")
    for suffix in tuple("123456789") + ("¹", "²", "³")
}
_SEMVER = re.compile(
    r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
    r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?\Z"
)


class PrepareError(RuntimeError):
    """A validation failure; no destructive recovery is attempted."""


@dataclass(frozen=True)
class Artifact:
    path: str
    size_bytes: int
    sha256: str


@dataclass(frozen=True)
class Package:
    source: Path
    version: str
    repository: str
    base_commit: str
    branch: str
    files: tuple[Artifact, ...]
    manifest_bytes: bytes

    @property
    def artifacts(self) -> tuple[Artifact, ...]:
        manifest = Artifact(
            MANIFEST_NAME,
            len(self.manifest_bytes),
            hashlib.sha256(self.manifest_bytes).hexdigest(),
        )
        return self.files + (manifest,)


class Git:
    """Git subprocess adapter. Extra arguments are used by offline tests only."""

    def __init__(self, *, _extra_arguments: Sequence[str] = ()) -> None:
        executable = shutil.which("git")
        if not executable:
            raise PrepareError("Git no está instalado o no está disponible en PATH.")
        self.command = [executable, "--no-optional-locks", *_extra_arguments]

    def run(
        self,
        arguments: Sequence[str],
        *,
        cwd: Path | None = None,
        check: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        try:
            result = subprocess.run(
                [*self.command, *arguments],
                cwd=cwd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
        except OSError as exc:
            raise PrepareError("No se pudo ejecutar Git.") from exc
        if check and result.returncode:
            # Do not echo arbitrary remote URLs or credential-helper output.
            operation = arguments[0] if arguments else "comando"
            reason = _git_failure_reason(result.stderr, result.stdout)
            raise PrepareError(
                f"Git no pudo completar {operation!r} (código {result.returncode}). "
                f"{reason} "
                "El programa no elimina ni reinicia carpetas tras un error."
            )
        return result


def _git_failure_reason(stderr: str, stdout: str) -> str:
    """Describe observed failures without relaying arbitrary credential text."""
    output = (stderr + "\n" + stdout).casefold()
    groups = (
        (("ssl certificate problem", "server certificate verification failed", "certificate verify failed",
          "ssl peer certificate", "unable to get local issuer", "tls handshake", "ssl connect error"),
         "Git informó un error de certificado o de negociación TLS."),
        (("authentication failed", "could not read username", "could not read password",
          "permission denied (publickey)", "http basic: access denied", "terminal prompts disabled",
          "invalid username or password", "returned error: 401"),
         "Git informó un error de autenticación o de acceso a las credenciales."),
        (("returned error: 403", "you are not allowed to access", "access denied"),
         "Git informó que el servidor rechazó el acceso al repositorio."),
        (("repository not found", "does not appear to be a git repository"),
         "Git no encontró el repositorio o la cuenta utilizada no tiene acceso."),
        (("could not resolve host", "could not resolve hostname"),
         "Git no pudo resolver el nombre del servidor."),
        (("failed to connect", "connection timed out", "couldn't connect", "connection refused",
          "network is unreachable"),
         "Git informó un fallo de conexión con el servidor."),
        (("no space left on device",), "Git informó que no queda espacio en el dispositivo."),
        (("permission denied", "access is denied"), "Git informó un error de permisos de acceso."),
    )
    for fragments, reason in groups:
        if any(fragment in output for fragment in fragments):
            return reason
    return "Revise el estado del clon; Git no devolvió una causa clasificable en este resumen."


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise PrepareError(f"Clave JSON duplicada en el manifiesto: {key!r}.")
        result[key] = value
    return result


def _repository_identity(url: str) -> str | None:
    """Accept the equivalent credential-free HTTPS and SSH GitHub origins."""
    if not isinstance(url, str):
        return None
    scp = re.fullmatch(r"git@github\.com:([^\s?#]+)", url, flags=re.IGNORECASE)
    if scp:
        path = scp.group(1)
    else:
        try:
            parsed = urlsplit(url)
            if parsed.hostname is None or parsed.hostname.casefold() != "github.com":
                return None
            if parsed.query or parsed.fragment or parsed.password:
                return None
            if parsed.scheme == "https":
                if parsed.username or parsed.port not in (None, 443):
                    return None
            elif parsed.scheme == "ssh":
                if parsed.username != "git" or parsed.port not in (None, 22):
                    return None
            else:
                return None
            path = parsed.path.lstrip("/")
        except ValueError:
            return None
    path = path.rstrip("/")
    if path.casefold().endswith(".git"):
        path = path[:-4]
    parts = path.split("/")
    if len(parts) != 2 or not all(re.fullmatch(r"[A-Za-z0-9_.-]+", p) for p in parts):
        return None
    return path.casefold()


def _validate_relative_path(value: Any) -> str:
    if not isinstance(value, str) or value in ("", ".") or "\\" in value:
        raise PrepareError("El manifiesto contiene una ruta vacía o no portable.")
    path = PurePosixPath(value)
    if path.is_absolute() or path.as_posix() != value:
        raise PrepareError(f"Ruta no relativa o no normalizada: {value!r}.")
    for part in path.parts:
        if part in (".", "..") or part.casefold() == ".git":
            raise PrepareError(f"Ruta no permitida: {value!r}.")
        if part != part.strip() or part.endswith("."):
            raise PrepareError(f"Ruta incompatible con Windows: {value!r}.")
        if any(ord(c) < 32 or c in '<>:"|?*' for c in part):
            raise PrepareError(f"Caracteres no permitidos en la ruta: {value!r}.")
        if part.split(".", 1)[0].rstrip().upper() in _DEVICE_NAMES:
            raise PrepareError(f"Nombre reservado de Windows: {value!r}.")
    return value


def _validate_path_set(paths: Sequence[str]) -> None:
    components: dict[str, str] = {}
    files: set[str] = set()
    for path in paths:
        folded = path.casefold()
        if folded in files:
            raise PrepareError(f"Ruta duplicada, incluso por mayúsculas: {path!r}.")
        files.add(folded)
        parts = PurePosixPath(path).parts
        for count in range(1, len(parts) + 1):
            prefix = "/".join(parts[:count])
            old = components.setdefault(prefix.casefold(), prefix)
            if old != prefix:
                raise PrepareError(f"Colisión de mayúsculas en rutas: {old!r}, {prefix!r}.")
    for path in paths:
        parts = PurePosixPath(path).parts
        if any("/".join(parts[:n]).casefold() in files for n in range(1, len(parts))):
            raise PrepareError(f"Un archivo ocupa una carpeta requerida: {path!r}.")


def _safe_file(root: Path, relative: str) -> Path:
    current = root
    parts = PurePosixPath(relative).parts
    for index, part in enumerate(parts):
        if current.exists() and not current.is_dir():
            raise PrepareError(f"Una carpeta requerida es un archivo: {relative!r}.")
        if current.is_dir():
            matches = [p.name for p in current.iterdir() if p.name.casefold() == part.casefold()]
            if any(name != part for name in matches):
                raise PrepareError(f"Colisión de mayúsculas en el disco: {relative!r}.")
        current = current / part
        if current.is_symlink():
            raise PrepareError(f"No se admiten enlaces simbólicos: {relative!r}.")
        if index < len(parts) - 1 and current.exists() and not current.is_dir():
            raise PrepareError(f"Una carpeta requerida es un archivo: {relative!r}.")
    if current.exists() and not current.is_file():
        raise PrepareError(f"La ruta no es un archivo regular: {relative!r}.")
    return current


def _file_signature(path: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            size += len(block)
            digest.update(block)
    return size, digest.hexdigest()


def verify_source(package: Package) -> None:
    for artifact in package.artifacts:
        path = _safe_file(package.source, artifact.path)
        if not path.is_file() or _file_signature(path) != (artifact.size_bytes, artifact.sha256):
            raise PrepareError(f"Integridad incorrecta o archivo ausente: {artifact.path}.")


def load_package(source: Path) -> Package:
    source = Path(source).expanduser().absolute()
    if source.is_symlink() or not source.is_dir():
        raise PrepareError("La carpeta de origen debe existir y no puede ser un enlace simbólico.")
    source = source.resolve()
    manifest = _safe_file(source, MANIFEST_NAME)
    try:
        raw = manifest.read_bytes()
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PrepareError("No se pudo leer package_manifest.json como JSON UTF-8.") from exc
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise PrepareError("Versión de esquema del manifiesto no admitida.")
    version = data.get("version")
    if not isinstance(version, str) or not _SEMVER.fullmatch(version):
        raise PrepareError("El manifiesto debe declarar una versión SemVer válida.")
    prerelease = version.split("+", 1)[0].partition("-")[2]
    if any(part.isdigit() and len(part) > 1 and part.startswith("0") for part in prerelease.split(".")):
        raise PrepareError("Los identificadores numéricos de prerelease no admiten ceros iniciales.")
    repository = data.get("repository")
    if _repository_identity(repository) != EXPECTED_REPOSITORY:
        raise PrepareError("El manifiesto no corresponde al repositorio FRP esperado.")
    base = data.get("base_commit")
    if not isinstance(base, str) or not re.fullmatch(r"[0-9a-f]{40}", base):
        raise PrepareError("base_commit debe ser el SHA completo de 40 caracteres.")
    branch = data.get("branch")
    if not isinstance(branch, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", branch):
        raise PrepareError("Nombre de rama no válido en el manifiesto.")
    records = data.get("files")
    if not isinstance(records, list) or not records:
        raise PrepareError("El manifiesto debe enumerar al menos un archivo.")
    files: list[Artifact] = []
    for record in records:
        if not isinstance(record, dict):
            raise PrepareError("Entrada de archivo no válida en el manifiesto.")
        path = _validate_relative_path(record.get("path"))
        size = record.get("bytes")
        digest = record.get("sha256")
        if type(size) is not int or size < 0 or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise PrepareError(f"Tamaño o SHA-256 no válido para {path!r}.")
        files.append(Artifact(path, size, digest))
    _validate_path_set([a.path for a in files] + [MANIFEST_NAME])
    package = Package(source, version, repository, base, branch, tuple(files), raw)
    verify_source(package)
    return package


def _require_repository(git: Git, destination: Path) -> None:
    if destination.is_symlink() or (destination / ".git").is_symlink() or not destination.is_dir():
        raise PrepareError("El destino debe ser un clon real, sin enlaces simbólicos en su raíz.")
    top = git.run(["rev-parse", "--show-toplevel"], cwd=destination).stdout.strip()
    if Path(top).resolve() != destination.resolve():
        raise PrepareError("Indique la raíz del clon, no una subcarpeta.")
    urls = git.run(["config", "--get-all", "remote.origin.url"], cwd=destination).stdout.splitlines()
    if len(urls) != 1 or _repository_identity(urls[0]) != EXPECTED_REPOSITORY:
        raise PrepareError("origin no corresponde al repositorio FRP esperado.")
    push_urls = git.run(["config", "--get-all", "remote.origin.pushurl"], cwd=destination, check=False)
    if push_urls.returncode not in (0, 1):
        raise PrepareError("No se pudo comprobar la configuración de origin.")
    if push_urls.returncode == 0:
        values = push_urls.stdout.splitlines()
        if len(values) != 1 or _repository_identity(values[0]) != EXPECTED_REPOSITORY:
            raise PrepareError("El destino pushurl de origin no corresponde al repositorio FRP.")


def _require_clean(git: Git, destination: Path) -> None:
    status = git.run(["status", "--porcelain=v1", "--untracked-files=all"], cwd=destination).stdout
    if status:
        raise PrepareError("El clon tiene cambios o archivos sin seguimiento. Consérvelos y use un clon limpio.")


def _require_branch_absent(git: Git, destination: Path, branch: str) -> None:
    for ref in (f"refs/heads/{branch}", f"refs/remotes/origin/{branch}"):
        result = git.run(["show-ref", "--verify", "--quiet", ref], cwd=destination, check=False)
        if result.returncode == 0:
            raise PrepareError(f"La rama {branch!r} ya existe localmente o como referencia remota.")
        if result.returncode != 1:
            raise PrepareError("No se pudo comprobar la ausencia de la rama.")


def _require_base(git: Git, destination: Path, base: str) -> None:
    remote = git.run(["rev-parse", "--verify", "refs/remotes/origin/main^{commit}"], cwd=destination).stdout.strip()
    if remote != base:
        raise PrepareError(
            "origin/main no coincide con la base histórica del paquete. "
            "El clon se conserva; Codex debe revisar sus diferencias antes de importar. "
            "No se copió el paquete ni se creó la rama R1."
        )
    head = git.run(["rev-parse", "--verify", "HEAD^{commit}"], cwd=destination).stdout.strip()
    if head != base:
        raise PrepareError("HEAD no coincide con la base del paquete. Use un clon limpio situado en esa base.")


def _inspect_collisions(package: Package, destination: Path) -> tuple[dict[str, tuple[int, str] | None], list[str]]:
    states: dict[str, tuple[int, str] | None] = {}
    replacements: list[str] = []
    for artifact in package.artifacts:
        target = _safe_file(destination, artifact.path)
        state = _file_signature(target) if target.is_file() else None
        states[artifact.path] = state
        if state is not None and state != (artifact.size_bytes, artifact.sha256):
            if artifact.path not in ALLOWED_REPLACEMENTS:
                if _same_text_with_normalized_newlines(_safe_file(package.source, artifact.path), target):
                    raise PrepareError(
                        f"{artifact.path}: los bytes difieren únicamente por finales de línea "
                        "(por ejemplo, una conversión de core.autocrlf). No se cambió la "
                        "configuración del clon ni se copiaron archivos. Use --destination "
                        "con una carpeta nueva; ese clon fija core.autocrlf=false solo para "
                        "su repositorio y conserva los bytes del paquete."
                    )
                raise PrepareError(f"Colisión de contenido no autorizada: {artifact.path}.")
            replacements.append(artifact.path)
    return states, replacements


def _same_text_with_normalized_newlines(first: Path, second: Path) -> bool:
    """Recognize an EOL-only checkout conversion without loading large files."""
    try:
        with first.open("r", encoding="utf-8", newline=None) as a, second.open("r", encoding="utf-8", newline=None) as b:
            while True:
                left = a.read(1024 * 1024)
                right = b.read(1024 * 1024)
                if left != right or "\x00" in left:
                    return False
                if not left:
                    return True
    except UnicodeError:
        return False


def prepare_project(
    package: Package,
    *,
    destination: Path | None = None,
    existing: Path | None = None,
    plan: bool = False,
    _git: Git | None = None,
) -> dict[str, Any]:
    if (destination is None) == (existing is None):
        raise PrepareError("Indique exactamente uno de --destination o --existing.")
    target = Path(existing if existing is not None else destination).expanduser().absolute()
    resolved = target.resolve()
    if resolved == package.source or resolved in package.source.parents or package.source in resolved.parents:
        raise PrepareError("Las carpetas de origen y destino no pueden coincidir ni contenerse.")
    if target.is_symlink():
        raise PrepareError("La carpeta de destino no puede ser un enlace simbólico.")
    verify_source(package)
    git = _git or Git()
    git.run(["--version"])
    git.run(["check-ref-format", "--branch", package.branch])
    report: dict[str, Any] = {
        "mode": "plan" if plan else "prepared",
        "version": package.version,
        "source": str(package.source),
        "destination": str(target),
        "repository": package.repository,
        "base_commit": package.base_commit,
        "branch": package.branch,
        "verified_source_files": len(package.artifacts),
        "publication_performed": False,
        "pending_checks": [],
    }
    if existing is None:
        if target.exists() and (not target.is_dir() or any(target.iterdir())):
            raise PrepareError("El destino nuevo debe estar ausente o ser una carpeta vacía.")
        if plan:
            report["pending_checks"] = [
                "Live origin/main and remote branch existence (no network in --plan).",
                "Destination collisions after cloning.",
            ]
            report["files_to_consider"] = [a.path for a in package.artifacts]
            return report
        # The package verifies exact bytes, including notebooks and CSV files.
        # Set this only in the new repository; never alter an existing clone's
        # configuration or the user's global configuration.
        git.run([
            "clone", "--config", "core.autocrlf=false", "--no-tags", "--branch", "main",
            "--origin", "origin", "--", package.repository, str(target),
        ])
    else:
        _require_repository(git, target)
        _require_clean(git, target)
        _require_branch_absent(git, target, package.branch)
        if not plan:
            # Explicit heads ensure the selected R1 branch is checked, even if
            # this clone originally used a narrow single-branch fetch refspec.
            git.run(["fetch", "--no-tags", "origin", "refs/heads/*:refs/remotes/origin/*"], cwd=target)
    _require_repository(git, target)
    _require_clean(git, target)
    _require_branch_absent(git, target, package.branch)
    _require_base(git, target, package.base_commit)
    states, replacements = _inspect_collisions(package, target)
    report["replaced_files"] = replacements
    report["preserved_identical_files"] = [
        a.path for a in package.artifacts if states[a.path] == (a.size_bytes, a.sha256)
    ]
    if plan:
        report["pending_checks"] = ["Live remote references: --plan uses only the cached origin refs."]
        report["files_to_consider"] = [a.path for a in package.artifacts]
        return report
    verify_source(package)
    # Stage and recheck the complete payload before creating the R1 branch.
    with tempfile.TemporaryDirectory(prefix=".frp-payload-", dir=target.parent) as temporary:
        staging = Path(temporary)
        for artifact in package.artifacts:
            staged = staging.joinpath(*PurePosixPath(artifact.path).parts)
            staged.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(_safe_file(package.source, artifact.path), staged)
            if _file_signature(staged) != (artifact.size_bytes, artifact.sha256):
                raise PrepareError(f"El origen cambió durante la preparación: {artifact.path}.")
        _require_clean(git, target)
        _require_branch_absent(git, target, package.branch)
        _require_base(git, target, package.base_commit)
        git.run(["switch", "--no-track", "-c", package.branch, package.base_commit], cwd=target)
        copied: list[str] = []
        try:
            for artifact in package.artifacts:
                path = _safe_file(target, artifact.path)
                current = _file_signature(path) if path.is_file() else None
                if current != states[artifact.path]:
                    raise PrepareError(f"El destino cambió durante la preparación: {artifact.path}.")
                if current == (artifact.size_bytes, artifact.sha256):
                    continue
                path.parent.mkdir(parents=True, exist_ok=True)
                staged = staging.joinpath(*PurePosixPath(artifact.path).parts)
                staged.replace(path)
                copied.append(artifact.path)
        except (OSError, PrepareError) as exc:
            raise PrepareError(
                "La rama R1 se creó, pero la copia no terminó. Conserve el clon y revise "
                "git status antes de continuar; no se hizo commit ni push. "
                f"Archivos instalados antes del error: {len(copied)}."
            ) from exc
    for artifact in package.artifacts:
        if _file_signature(_safe_file(target, artifact.path)) != (artifact.size_bytes, artifact.sha256):
            raise PrepareError(f"La verificación final falló: {artifact.path}. No se hizo commit ni push.")
    report["copied_files"] = copied
    report["upstream"] = None
    report["next_step"] = "Open this destination in Codex; inspect git status and diff before committing or publishing."
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Preparar el proyecto FRP conservando su historial Git real.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--destination", type=Path, help="Carpeta nueva o vacía donde clonar el repositorio.")
    target.add_argument("--existing", type=Path, help="Raíz de un clon existente, limpio y en la base esperada.")
    parser.add_argument("--plan", action="store_true", help="Validar y describir; no escribir archivos, cambiar Git ni acceder a la red.")
    args = parser.parse_args(argv)
    try:
        package = load_package(Path(__file__).resolve().parents[1])
        report = prepare_project(package, destination=args.destination, existing=args.existing, plan=args.plan)
    except (PrepareError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Offline integration tests: no GitHub writes and no network transfers.

The Git URL rewrite is passed on each test command; it does not alter global or
user configuration. The helper still sees the expected GitHub origin URL.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import prepare_git as subject  # noqa: E402


PUBLIC = "https://github.com/mauricioramirezv/FRP-Shear-Strength-ML-Benchmark.git"
BRANCH = "sci-r1-scientific-revision-2026-12-14"


class RecordingGit(subject.Git):
    def __init__(self, arguments: tuple[str, ...]) -> None:
        super().__init__(_extra_arguments=arguments)
        self.calls: list[list[str]] = []

    def run(self, arguments, **kwargs):
        self.calls.append(list(arguments))
        return super().run(arguments, **kwargs)


def snapshot(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in root.rglob("*")
        if path.is_file() and not path.is_symlink()
    }


@unittest.skipUnless(shutil.which("git"), "Git is required for the offline integration tests.")
class PrepareGitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="frp-bootstrap-tests-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.history = self.root / "history"
        self.bare = self.root / "remote.git"
        self.source = self.root / "delivery"
        self.source.mkdir()
        self.raw_git("init", "--initial-branch=main", str(self.history))
        self.base_contents = {
            "README.md": b"# Historical README\n",
            ".gitignore": b".venv/\n",
            "data/dataset.csv": b"specimen,value\nS1,12.5\n",
            "notebooks/historical.ipynb": b'{"cells": [], "metadata": {}, "nbformat": 4}\n',
            "requirements.txt": b"numpy==2.1.3\npandas==2.2.3\n",
            "untouched.txt": b"historical evidence\n",
            "collision.txt": b"keep this original content\n",
        }
        for relative, content in self.base_contents.items():
            path = self.history / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        self.raw_git("add", ".", cwd=self.history)
        self.raw_git("commit", "--no-gpg-sign", "-m", "Fixture historical evidence", cwd=self.history)
        self.base = self.raw_git("rev-parse", "HEAD", cwd=self.history).stdout.strip()
        self.raw_git("clone", "--bare", str(self.history), str(self.bare))
        self.git = RecordingGit((
            "-c", f"url.{self.bare.as_uri()}.insteadOf={PUBLIC}",
            "-c", "protocol.file.allow=always",
            "-c", "core.autocrlf=false",
            "-c", f"core.hooksPath={os.devnull}",
        ))
        self.payload = {
            "README.md": b"# Scientific revision R1\n",
            ".gitignore": b".venv/\nprivate/\n",
            "data/dataset.csv": self.base_contents["data/dataset.csv"],
            "notebooks/historical.ipynb": self.base_contents["notebooks/historical.ipynb"],
            "requirements.txt": self.base_contents["requirements.txt"],
            "scientific_revision/code/entry.py": b"print('scientific source fixture')\n",
            "VERSION": b"1.0.0-rc.1\n",
        }
        self.write_package()

    def raw_git(self, *arguments: str, cwd: Path | None = None):
        return subprocess.run(
            [
                "git", "--no-optional-locks",
                "-c", "user.name=FRP Test Fixture",
                "-c", "user.email=fixture@example.invalid",
                "-c", "core.autocrlf=false",
                "-c", f"core.hooksPath={os.devnull}",
                *arguments,
            ],
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )

    def write_package(self) -> None:
        records = []
        for relative, content in self.payload.items():
            path = self.source / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            records.append({"path": relative, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()})
        self.manifest = {
            "schema_version": 1,
            "version": "1.0.0-rc.1",
            "repository": PUBLIC,
            "base_commit": self.base,
            "branch": BRANCH,
            "files": records,
        }
        self.write_manifest()

    def write_manifest(self) -> None:
        (self.source / "package_manifest.json").write_text(
            json.dumps(self.manifest, indent=2) + "\n", encoding="utf-8"
        )

    def package(self) -> subject.Package:
        return subject.load_package(self.source)

    def clone(self, name: str = "existing", *, narrow: bool = False) -> Path:
        destination = self.root / name
        arguments = ["clone", "--no-tags", "--branch", "main"]
        if narrow:
            arguments.append("--single-branch")
        self.git.run([*arguments, PUBLIC, str(destination)])
        return destination

    def assert_no_import(self, destination: Path) -> None:
        self.assertFalse((destination / "scientific_revision").exists())
        self.assertFalse((destination / "package_manifest.json").exists())
        self.assertEqual(
            self.raw_git("rev-parse", "--abbrev-ref", "HEAD", cwd=destination).stdout.strip(), "main"
        )

    def test_new_clone_preserves_history_imports_exact_manifest_and_does_not_publish(self) -> None:
        # Files absent from the manifest must never be swept into the project.
        (self.source / "DO_NOT_COPY.env").write_text("private local note\n", encoding="utf-8")
        destination = self.root / "new clone with spaces"
        result = subject.prepare_project(self.package(), destination=destination, _git=self.git)
        self.assertEqual(result["mode"], "prepared")
        self.assertFalse(result["publication_performed"])
        self.assertEqual(self.raw_git("rev-parse", "HEAD", cwd=destination).stdout.strip(), self.base)
        self.assertEqual(self.raw_git("rev-list", "--count", "HEAD", cwd=destination).stdout.strip(), "1")
        self.assertEqual(self.raw_git("rev-parse", "refs/heads/main", cwd=destination).stdout.strip(), self.base)
        self.assertEqual(self.raw_git("rev-parse", "--abbrev-ref", "HEAD", cwd=destination).stdout.strip(), BRANCH)
        self.assertEqual((destination / "untouched.txt").read_bytes(), self.base_contents["untouched.txt"])
        for artifact in self.package().artifacts:
            content = (destination / artifact.path).read_bytes()
            self.assertEqual(len(content), artifact.size_bytes)
            self.assertEqual(hashlib.sha256(content).hexdigest(), artifact.sha256)
        self.assertFalse((destination / "DO_NOT_COPY.env").exists())
        self.assertEqual(self.raw_git("diff", "--cached", "--name-only", cwd=destination).stdout, "")
        upstream = self.git.run(["rev-parse", "--verify", "@{upstream}"], cwd=destination, check=False)
        self.assertNotEqual(upstream.returncode, 0)
        self.assertEqual(self.raw_git("for-each-ref", "--format=%(refname)", cwd=self.bare).stdout.strip(), "refs/heads/main")
        self.assertFalse(any(call[0] in {"push", "commit", "add", "tag", "init"} for call in self.git.calls))

    def test_existing_clean_clone_is_imported_without_new_commits(self) -> None:
        destination = self.clone()
        result = subject.prepare_project(self.package(), existing=destination, _git=self.git)
        self.assertEqual(result["replaced_files"], ["README.md", ".gitignore"])
        self.assertIn("data/dataset.csv", result["preserved_identical_files"])
        self.assertEqual(self.raw_git("rev-parse", "HEAD", cwd=destination).stdout.strip(), self.base)
        self.assertEqual(self.raw_git("diff", "--cached", "--name-only", cwd=destination).stdout, "")

    def test_fresh_clone_preserves_bytes_with_inherited_autocrlf_true(self) -> None:
        global_config = self.root / "fixture-global.gitconfig"
        global_config.write_text("[core]\n\tautocrlf = true\n", encoding="utf-8")
        inherited_git = RecordingGit((
            "-c", f"url.{self.bare.as_uri()}.insteadOf={PUBLIC}",
            "-c", "protocol.file.allow=always",
            "-c", f"core.hooksPath={os.devnull}",
        ))
        with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(global_config)}):
            # Establish that this fixture really reproduces a CRLF checkout.
            converted = self.root / "ordinary CRLF clone"
            inherited_git.run(["clone", PUBLIC, str(converted)])
            self.assertIn(b"\r\n", (converted / "notebooks/historical.ipynb").read_bytes())
            self.assertIn(b"\r\n", (converted / "data/dataset.csv").read_bytes())
            self.assertEqual(inherited_git.run(["status", "--porcelain"], cwd=converted).stdout, "")
            destination = self.root / "byte preserving clone"
            subject.prepare_project(self.package(), destination=destination, _git=inherited_git)
            self.assertEqual(
                inherited_git.run(["config", "--local", "--get", "core.autocrlf"], cwd=destination).stdout.strip(),
                "false",
            )
            for artifact in self.package().artifacts:
                content = (destination / artifact.path).read_bytes()
                self.assertEqual(hashlib.sha256(content).hexdigest(), artifact.sha256)
            for relative, content in self.base_contents.items():
                if relative not in subject.ALLOWED_REPLACEMENTS:
                    self.assertEqual((destination / relative).read_bytes(), content)
            self.assertEqual(global_config.read_text(encoding="utf-8"), "[core]\n\tautocrlf = true\n")

    def test_existing_crlf_clone_gets_specific_error_without_config_or_worktree_changes(self) -> None:
        global_config = self.root / "fixture-global.gitconfig"
        global_config.write_text("[core]\n\tautocrlf = true\n", encoding="utf-8")
        inherited_git = RecordingGit((
            "-c", f"url.{self.bare.as_uri()}.insteadOf={PUBLIC}",
            "-c", "protocol.file.allow=always",
            "-c", f"core.hooksPath={os.devnull}",
        ))
        with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(global_config)}):
            destination = self.root / "existing CRLF clone"
            inherited_git.run(["clone", PUBLIC, str(destination)])
            config_before = (destination / ".git/config").read_bytes()
            worktree_before = {path: data for path, data in snapshot(destination).items() if not path.startswith(".git/")}
            with self.assertRaisesRegex(subject.PrepareError, "finales de línea.*--destination"):
                subject.prepare_project(self.package(), existing=destination, _git=inherited_git)
            self.assertEqual((destination / ".git/config").read_bytes(), config_before)
            self.assertEqual(
                {path: data for path, data in snapshot(destination).items() if not path.startswith(".git/")},
                worktree_before,
            )
            self.assert_no_import(destination)

    def test_plan_new_destination_is_read_only_and_has_no_network(self) -> None:
        before = snapshot(self.root)
        destination = self.root / "not created" / "nested"
        result = subject.prepare_project(self.package(), destination=destination, plan=True, _git=self.git)
        self.assertEqual(result["mode"], "plan")
        self.assertTrue(result["pending_checks"])
        self.assertFalse(destination.parent.exists())
        self.assertEqual(snapshot(self.root), before)
        self.assertFalse(any(call[0] in {"clone", "fetch", "ls-remote", "switch"} for call in self.git.calls))

    def test_plan_existing_clone_changes_neither_files_nor_git_metadata(self) -> None:
        destination = self.clone()
        before = snapshot(self.root)
        self.git.calls.clear()
        result = subject.prepare_project(self.package(), existing=destination, plan=True, _git=self.git)
        self.assertEqual(result["mode"], "plan")
        self.assertEqual(snapshot(self.root), before)
        self.assertFalse(any(call[0] in {"clone", "fetch", "ls-remote", "switch"} for call in self.git.calls))

    def test_dirty_existing_clone_is_not_overwritten_or_fetched(self) -> None:
        destination = self.clone()
        (destination / "README.md").write_bytes(b"the user's uncommitted work\n")
        before = snapshot(destination)
        self.git.calls.clear()
        with self.assertRaisesRegex(subject.PrepareError, "cambios"):
            subject.prepare_project(self.package(), existing=destination, _git=self.git)
        self.assertEqual(snapshot(destination), before)
        self.assertFalse(any(call[0] == "fetch" for call in self.git.calls))

    def test_wrong_origin_is_rejected_before_network_or_copy(self) -> None:
        destination = self.clone()
        self.raw_git("remote", "set-url", "origin", "https://github.com/another/repository.git", cwd=destination)
        before = snapshot(destination)
        self.git.calls.clear()
        with self.assertRaisesRegex(subject.PrepareError, "origin"):
            subject.prepare_project(self.package(), existing=destination, _git=self.git)
        self.assertEqual(snapshot(destination), before)
        self.assertFalse(any(call[0] == "fetch" for call in self.git.calls))

    def test_different_pushurl_is_rejected(self) -> None:
        destination = self.clone()
        self.raw_git("remote", "set-url", "--push", "origin", "https://github.com/another/repository.git", cwd=destination)
        with self.assertRaisesRegex(subject.PrepareError, "pushurl"):
            subject.prepare_project(self.package(), existing=destination, _git=self.git)
        self.assert_no_import(destination)

    def test_remote_main_advance_is_detected_after_fetch_without_overwriting_worktree(self) -> None:
        destination = self.clone()
        (self.history / "new_historical_evidence.txt").write_text("a newer commit\n", encoding="utf-8")
        self.raw_git("add", "new_historical_evidence.txt", cwd=self.history)
        self.raw_git("commit", "--no-gpg-sign", "-m", "Fixture advance", cwd=self.history)
        self.raw_git("push", str(self.bare), "main", cwd=self.history)
        with self.assertRaisesRegex(subject.PrepareError, "origin/main no coincide"):
            subject.prepare_project(self.package(), existing=destination, _git=self.git)
        self.assert_no_import(destination)
        self.assertEqual((destination / "README.md").read_bytes(), self.base_contents["README.md"])
        self.assertEqual(self.raw_git("rev-parse", "HEAD", cwd=destination).stdout.strip(), self.base)
        self.assertEqual(self.raw_git("status", "--porcelain", cwd=destination).stdout, "")

    def test_local_branch_already_exists_is_rejected(self) -> None:
        destination = self.clone()
        self.raw_git("branch", BRANCH, cwd=destination)
        before = snapshot(destination)
        with self.assertRaisesRegex(subject.PrepareError, "ya existe"):
            subject.prepare_project(self.package(), existing=destination, _git=self.git)
        self.assertEqual(snapshot(destination), before)
        self.assert_no_import(destination)

    def test_remote_branch_is_detected_even_for_a_single_branch_clone(self) -> None:
        destination = self.clone(narrow=True)
        self.raw_git("push", str(self.bare), f"main:refs/heads/{BRANCH}", cwd=self.history)
        with self.assertRaisesRegex(subject.PrepareError, "ya existe"):
            subject.prepare_project(self.package(), existing=destination, _git=self.git)
        self.assert_no_import(destination)

    def test_unknown_content_collision_preserves_the_cloned_base(self) -> None:
        self.payload["collision.txt"] = b"unapproved replacement\n"
        self.write_package()
        destination = self.root / "collision clone"
        with self.assertRaisesRegex(subject.PrepareError, "Colisión de contenido"):
            subject.prepare_project(self.package(), destination=destination, _git=self.git)
        self.assert_no_import(destination)
        self.assertEqual((destination / "collision.txt").read_bytes(), self.base_contents["collision.txt"])
        self.assertEqual((destination / "README.md").read_bytes(), self.base_contents["README.md"])
        self.assertEqual(self.raw_git("status", "--porcelain", cwd=destination).stdout, "")

    def test_source_corruption_is_rejected_before_a_clone_is_created(self) -> None:
        package = self.package()
        (self.source / "scientific_revision/code/entry.py").write_bytes(b"unexpected modification\n")
        destination = self.root / "must not exist"
        with self.assertRaisesRegex(subject.PrepareError, "Integridad"):
            subject.prepare_project(package, destination=destination, _git=self.git)
        self.assertFalse(destination.exists())
        self.assertFalse(any(call[0] == "clone" for call in self.git.calls))

    def test_unsafe_manifest_paths_are_rejected(self) -> None:
        original = dict(self.manifest["files"][0])
        for path in ("../escape", "/absolute", "folder\\file", ".git/config", "CON.txt", "a:stream", "trailing.", "."):
            with self.subTest(path=path):
                self.manifest["files"][0] = {**original, "path": path}
                self.write_manifest()
                with self.assertRaises(subject.PrepareError):
                    self.package()

    def test_case_colliding_paths_are_rejected_before_materialization(self) -> None:
        self.manifest["files"].extend([
            {"path": "Samples/a.txt", "bytes": 0, "sha256": hashlib.sha256(b"").hexdigest()},
            {"path": "samples/b.txt", "bytes": 0, "sha256": hashlib.sha256(b"").hexdigest()},
        ])
        self.write_manifest()
        with self.assertRaisesRegex(subject.PrepareError, "mayúsculas"):
            self.package()

    def test_source_symlink_is_rejected(self) -> None:
        path = self.source / "scientific_revision/code/entry.py"
        external = self.root / "external.py"
        external.write_bytes(path.read_bytes())
        path.unlink()
        try:
            path.symlink_to(external)
        except OSError:
            self.skipTest("This host does not permit creating symlinks.")
        with self.assertRaisesRegex(subject.PrepareError, "simbólicos"):
            self.package()

    def test_overlapping_source_and_destination_is_rejected(self) -> None:
        for destination in (self.source, self.source / "nested", self.source.parent):
            with self.subTest(destination=destination):
                with self.assertRaisesRegex(subject.PrepareError, "contenerse"):
                    subject.prepare_project(self.package(), destination=destination, _git=self.git)
        self.assertFalse((self.source / "nested").exists())

    def test_second_run_preserves_the_prepared_work_and_branch(self) -> None:
        destination = self.root / "prepared"
        subject.prepare_project(self.package(), destination=destination, _git=self.git)
        before = snapshot(destination)
        with self.assertRaises(subject.PrepareError):
            subject.prepare_project(self.package(), existing=destination, _git=self.git)
        self.assertEqual(snapshot(destination), before)


class OriginNormalizationTests(unittest.TestCase):
    def test_expected_https_and_ssh_forms_are_accepted(self) -> None:
        for url in (
            PUBLIC,
            PUBLIC[:-4],
            "git@github.com:mauricioramirezv/FRP-Shear-Strength-ML-Benchmark.git",
            "ssh://git@github.com/mauricioramirezv/FRP-Shear-Strength-ML-Benchmark.git",
        ):
            with self.subTest(url=url):
                self.assertEqual(subject._repository_identity(url), subject.EXPECTED_REPOSITORY)

    def test_credentials_and_lookalike_hosts_are_not_accepted(self) -> None:
        for url in (
            "https://github.com.evil.example/mauricioramirezv/FRP-Shear-Strength-ML-Benchmark.git",
            "https://secret@github.com/mauricioramirezv/FRP-Shear-Strength-ML-Benchmark.git",
            "https://github.com/mauricioramirezv/FRP-Shear-Strength-ML-Benchmark.git?token=secret",
            "file:///tmp/another-repo.git",
        ):
            with self.subTest(url=url):
                self.assertNotEqual(subject._repository_identity(url), subject.EXPECTED_REPOSITORY)


@unittest.skipUnless(shutil.which("git"), "Git is required for the error-reporting adapter.")
class GitFailureReportingTests(unittest.TestCase):
    def test_observed_causes_are_reported_without_remote_credentials(self) -> None:
        cases = (
            ("SSL certificate problem: unable to get local issuer certificate", "TLS"),
            ("Authentication failed", "autenticación"),
            ("Permission denied (publickey)", "autenticación"),
            ("Could not resolve host: github.com", "resolver"),
            ("Failed to connect to github.com", "conexión"),
        )
        for failure, expected in cases:
            with self.subTest(failure=failure):
                stderr = f"fatal: {failure}: 'https://ghp_SECRET_FOR_TEST@github.com/repo'\n"
                completed = subprocess.CompletedProcess(["git", "fetch"], 128, "", stderr)
                with mock.patch.object(subject.subprocess, "run", return_value=completed):
                    with self.assertRaisesRegex(subject.PrepareError, expected) as caught:
                        subject.Git().run(["fetch", "origin"])
                self.assertNotIn("ghp_SECRET_FOR_TEST", str(caught.exception))
                self.assertNotIn("https://", str(caught.exception))


if __name__ == "__main__":
    unittest.main()

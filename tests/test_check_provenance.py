"""Tests for scripts/check_provenance.py (spec 002). Standard library only: python3 -m unittest discover tests"""
import contextlib
import importlib.util
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_provenance.py"

SOURCE = {
    "name": "n", "url": "https://example.org/s", "license": "CC0-1.0", "license_url": "https://example.org/l",
    "checked": "2026-11-28", "attribution": "none required", "redistribution_evidence": "terms, clause 2",
}


def load_module():
    spec = importlib.util.spec_from_file_location("check_provenance", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cleared(**over):
    data = {"id": "ds", "title": "t", "status": "cleared", "license": "CC0-1.0", "sources": [dict(SOURCE)]}
    data.update(over)
    return data


class CheckProvenance(unittest.TestCase):
    def run_check(self, files):
        """files: {relative path: str|dict}. Returns (exit code, stdout)."""
        with tempfile.TemporaryDirectory() as tmp:
            for rel, content in files.items():
                path = Path(tmp) / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
            proc = subprocess.run([sys.executable, str(SCRIPT), tmp], capture_output=True, text=True)
            return proc.returncode, proc.stdout

    def run_with_links(self, files, links):
        """Like run_check, plus symlinks {relative path: target text}. Returns (exit code, stdout)."""
        with tempfile.TemporaryDirectory() as tmp:
            for rel, content in files.items():
                path = Path(tmp) / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
            for rel, target in links.items():
                path = Path(tmp) / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.symlink_to(target)
            proc = subprocess.run([sys.executable, str(SCRIPT), tmp], capture_output=True, text=True)
            return proc.returncode, proc.stdout

    def test_no_datasets_dir_passes(self):
        code, out = self.run_check({})
        self.assertEqual(code, 0)
        self.assertIn("0 dataset(s)", out)

    def test_valid_cleared_passes(self):
        code, _ = self.run_check({"datasets/ds/PROVENANCE.json": cleared(), "datasets/ds/data.txt": "x"})
        self.assertEqual(code, 0)

    def test_folder_without_provenance_fails(self):
        code, out = self.run_check({"datasets/ds/data.txt": "x"})
        self.assertEqual(code, 1)
        self.assertIn("missing PROVENANCE.json", out)

    def test_loose_data_file_in_datasets_fails(self):
        code, out = self.run_check({"datasets/words.txt": "x"})
        self.assertEqual(code, 1)
        self.assertIn("loose file", out)

    def test_readme_in_datasets_is_allowed(self):
        code, _ = self.run_check({"datasets/README.md": "# datasets"})
        self.assertEqual(code, 0)

    def test_blocked_requires_reason(self):
        base = {"id": "ds", "title": "t", "status": "blocked"}
        code, out = self.run_check({"datasets/ds/PROVENANCE.json": base})
        self.assertEqual(code, 1)
        self.assertIn("'reason' is required", out)
        code, _ = self.run_check({"datasets/ds/PROVENANCE.json": dict(base, reason="  ")})
        self.assertEqual(code, 1)
        code, _ = self.run_check({"datasets/ds/PROVENANCE.json": dict(base, reason="TODO")})
        self.assertEqual(code, 1)
        code, _ = self.run_check({"datasets/ds/PROVENANCE.json": dict(base, reason="Source terms are silent on redistribution; maintainer must ask the publisher.")})
        self.assertEqual(code, 0)

    def test_draft_needs_no_reason(self):
        code, _ = self.run_check({"datasets/ds/PROVENANCE.json": {"id": "ds", "title": "t", "status": "draft"}})
        self.assertEqual(code, 0)

    def test_placeholder_source_field_fails(self):
        bad = cleared(sources=[dict(SOURCE, redistribution_evidence="TODO")])
        code, out = self.run_check({"datasets/ds/PROVENANCE.json": bad})
        self.assertEqual(code, 1)
        self.assertIn("redistribution_evidence", out)

    def test_restricted_licenses_fail(self):
        for lic in ("CC-BY-SA-4.0", "CC-BY-NC-4.0", "CC-BY-ND-4.0", "ODbL-1.0"):
            with self.subTest(lic=lic):
                code, _ = self.run_check({"datasets/ds/PROVENANCE.json": cleared(sources=[dict(SOURCE, license=lic)])})
                self.assertEqual(code, 1)
                code, _ = self.run_check({"datasets/ds/PROVENANCE.json": cleared(license=lic)})
                self.assertEqual(code, 1)

    def test_non_string_status_is_a_structured_error(self):
        for bad in ([], {}, 1, None, ["cleared"]):
            with self.subTest(status=bad):
                code, out = self.run_check({"datasets/ds/PROVENANCE.json": {"id": "ds", "title": "t", "status": bad}})
                self.assertEqual(code, 1)
                self.assertIn("'status' must be draft, cleared or blocked", out)
                self.assertNotIn("Traceback", out)

    def test_broken_symlink_in_dataset_fails(self):
        code, out = self.run_with_links({"datasets/ds/PROVENANCE.json": cleared()}, {"datasets/ds/data.txt": "missing-target"})
        self.assertEqual(code, 1)
        self.assertIn("symbolic links are not allowed", out)

    def test_valid_symlink_in_dataset_fails(self):
        code, out = self.run_with_links(
            {"datasets/ds/PROVENANCE.json": cleared(), "outside.txt": "x"}, {"datasets/ds/data.txt": "../../outside.txt"})
        self.assertEqual(code, 1)
        self.assertIn("symbolic links are not allowed", out)

    def test_symlinks_directly_under_datasets_fail(self):
        code, out = self.run_with_links({"outside/f.txt": "x"}, {"datasets/loose.txt": "nowhere", "datasets/linked": "../outside"})
        self.assertEqual(code, 1)
        self.assertEqual(out.count("symbolic links are not allowed"), 2)
        self.assertNotIn("Traceback", out)

    def test_symlinked_provenance_file_fails(self):
        code, out = self.run_with_links({"real.json": cleared()}, {"datasets/ds/PROVENANCE.json": "../../real.json"})
        self.assertEqual(code, 1)
        self.assertIn("symbolic links are not allowed", out)

    def run_on_path(self, make):
        """make(tmp Path) builds a layout and returns the path passed as the root argument."""
        with tempfile.TemporaryDirectory() as tmp:
            target = make(Path(tmp))
            proc = subprocess.run([sys.executable, str(SCRIPT), str(target)], capture_output=True, text=True)
            return proc.returncode, proc.stdout, proc.stderr

    def test_datasets_as_regular_file_fails(self):
        def make(t):
            (t / "datasets").write_text("x")
            return t

        code, out, err = self.run_on_path(make)
        self.assertEqual(code, 1)
        self.assertIn("datasets must be a directory, found a file", out)
        self.assertNotIn("Traceback", err)

    def test_missing_root_fails(self):
        code, out, err = self.run_on_path(lambda t: t / "does-not-exist")
        self.assertEqual(code, 1)
        self.assertIn("cannot access repository root", out)
        self.assertNotIn("Traceback", err)

    def test_root_that_is_a_file_fails(self):
        def make(t):
            (t / "f.txt").write_text("x")
            return t / "f.txt"

        code, out, err = self.run_on_path(make)
        self.assertEqual(code, 1)
        self.assertIn("repository root must be a directory", out)

    def test_valid_root_without_datasets_passes(self):
        code, out, _ = self.run_on_path(lambda t: t)
        self.assertEqual(code, 0)
        self.assertIn("0 dataset(s), 0 problem(s)", out)

    def test_root_given_as_symlink_to_a_directory_is_followed(self):
        def make(t):
            (t / "real").mkdir()
            (t / "link").symlink_to(t / "real")
            return t / "link"

        code, out, _ = self.run_on_path(make)
        self.assertEqual(code, 0)
        self.assertIn("0 dataset(s)", out)

    def test_provenance_json_as_directory_fails(self):
        def make(t):
            (t / "datasets" / "ds" / "PROVENANCE.json").mkdir(parents=True)
            return t

        code, out, err = self.run_on_path(make)
        self.assertEqual(code, 1)
        self.assertIn("PROVENANCE.json must be a regular file", out)
        self.assertNotIn("Traceback", err)

    def run_on_path_with_timeout(self, make, timeout=20):
        """Like run_on_path, but a hang (for example a read of a FIFO) fails the test instead of blocking."""
        with tempfile.TemporaryDirectory() as tmp:
            target = make(Path(tmp))
            try:
                proc = subprocess.run([sys.executable, str(SCRIPT), str(target)], capture_output=True, text=True, timeout=timeout)
            except subprocess.TimeoutExpired:
                self.fail("check_provenance.py blocked: it must not open special files")
            return proc.returncode, proc.stdout, proc.stderr

    def test_deeply_nested_json_is_a_structured_error(self):
        def make(t):
            folder = t / "datasets" / "ds"
            folder.mkdir(parents=True)
            (folder / "PROVENANCE.json").write_text("[" * 20000 + "]" * 20000)
            return t

        code, out, err = self.run_on_path_with_timeout(make)
        self.assertEqual(code, 1)
        self.assertIn("::error::", out)
        # Python 3.12 raises RecursionError (reported as invalid JSON); newer versions parse the list and reject it as not an object.
        self.assertRegex(out, r"PROVENANCE\.json: (invalid JSON|must be a JSON object)")
        self.assertNotIn("Traceback", err)

    def test_recursion_error_from_the_parser_is_a_structured_error(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "datasets" / "ds"
            folder.mkdir(parents=True)
            (folder / "PROVENANCE.json").write_text("{}")
            out = io.StringIO()
            with mock.patch.object(module.json, "loads", side_effect=RecursionError("maximum recursion depth exceeded")), \
                    contextlib.redirect_stdout(out):
                code = module.main(["check_provenance.py", tmp])
        self.assertEqual(code, 1)
        self.assertIn("invalid JSON: nesting is too deep to parse", out.getvalue())

    @unittest.skipUnless(hasattr(os, "mkfifo"), "os.mkfifo is not available on this platform")
    def test_fifo_as_manifest_fails_without_blocking(self):
        def make(t):
            (t / "datasets" / "ds").mkdir(parents=True)
            os.mkfifo(t / "datasets" / "ds" / "PROVENANCE.json")
            return t

        code, out, err = self.run_on_path_with_timeout(make)
        self.assertEqual(code, 1)
        self.assertIn("unsupported file type", out)
        self.assertEqual(out.count("PROVENANCE.json: unsupported file type"), 1)
        self.assertNotIn("Traceback", err)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "os.mkfifo is not available on this platform")
    def test_fifo_data_file_and_loose_fifo_fail(self):
        def make(t):
            (t / "datasets" / "ds").mkdir(parents=True)
            (t / "datasets" / "ds" / "PROVENANCE.json").write_text(json.dumps(cleared()))
            os.mkfifo(t / "datasets" / "ds" / "data.txt")
            os.mkfifo(t / "datasets" / "loose.fifo")
            return t

        code, out, _ = self.run_on_path_with_timeout(make)
        self.assertEqual(code, 1)
        self.assertEqual(out.count("unsupported file type"), 2)
        self.assertNotIn("loose file", out)

    def test_device_or_socket_mode_is_unsupported_not_a_file(self):
        module = load_module()
        real_lstat = os.lstat
        for mode in (stat.S_IFCHR, stat.S_IFBLK, stat.S_IFSOCK, stat.S_IFIFO):
            with self.subTest(mode=oct(mode)):
                def fake_lstat(path, *args, **kwargs):
                    if Path(path).name == "PROVENANCE.json":
                        return os.stat_result((mode | 0o644, 0, 0, 1, 0, 0, 0, 0, 0, 0))
                    return real_lstat(path, *args, **kwargs)

                with tempfile.TemporaryDirectory() as tmp:
                    (Path(tmp) / "datasets" / "ds").mkdir(parents=True)
                    out = io.StringIO()
                    with mock.patch.object(module.os, "lstat", fake_lstat), mock.patch.object(Path, "read_text", side_effect=AssertionError("must not read")), \
                            contextlib.redirect_stdout(out):
                        code = module.main(["check_provenance.py", tmp])
                self.assertEqual(code, 1)
                self.assertIn("unsupported file type", out.getvalue())

    def test_id_must_match_folder(self):
        code, out = self.run_check({"datasets/ds/PROVENANCE.json": cleared(id="other")})
        self.assertEqual(code, 1)
        self.assertIn("'id' must equal", out)


class CheckProvenanceIOErrors(unittest.TestCase):
    """OS errors are simulated with mocks, so the tests do not depend on chmod or on running as root."""

    def run_main(self, root):
        module = load_module()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = module.main(["check_provenance.py", str(root)])
        return module, code, out.getvalue()

    def test_unreadable_subdirectory_reported_by_walk_fails(self):
        module = load_module()

        def fake_walk(top, topdown=True, onerror=None, followlinks=False):
            if onerror:
                onerror(PermissionError(13, "Permission denied", str(Path(top) / "ds" / "private")))
            return iter(())

        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "datasets" / "ds").mkdir(parents=True)
            (Path(tmp) / "datasets" / "ds" / "PROVENANCE.json").write_text(json.dumps(cleared()))
            out = io.StringIO()
            with mock.patch.object(module.os, "walk", fake_walk), contextlib.redirect_stdout(out):
                code = module.main(["check_provenance.py", tmp])
        self.assertEqual(code, 1)
        self.assertIn("cannot scan directory", out.getvalue())
        self.assertIn("Permission denied", out.getvalue())

    def test_walk_passes_an_onerror_callback(self):
        module = load_module()
        seen = {}

        def fake_walk(top, topdown=True, onerror=None, followlinks=False):
            seen["onerror"] = onerror
            seen["followlinks"] = followlinks
            return iter(())

        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "datasets").mkdir()
            with mock.patch.object(module.os, "walk", fake_walk):
                self.assertEqual(module.find_symlinks(Path(tmp) / "datasets"), [])
        self.assertTrue(callable(seen["onerror"]))
        self.assertIs(seen["followlinks"], False)

    def test_unreadable_provenance_file_is_a_structured_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "datasets" / "ds"
            folder.mkdir(parents=True)
            (folder / "PROVENANCE.json").write_text(json.dumps(cleared()))
            module = load_module()
            real_read_text = Path.read_text

            def fake_read_text(self, *args, **kwargs):
                if self.name == "PROVENANCE.json":
                    raise PermissionError(13, "Permission denied", str(self))
                return real_read_text(self, *args, **kwargs)

            out = io.StringIO()
            with mock.patch.object(Path, "read_text", fake_read_text), contextlib.redirect_stdout(out):
                code = module.main(["check_provenance.py", tmp])
        self.assertEqual(code, 1)
        self.assertIn("cannot read PROVENANCE.json: Permission denied", out.getvalue())

    def run_with_lstat_denied(self, files, denied_name):
        """Run main with os.lstat raising PermissionError for paths whose last component is denied_name."""
        module = load_module()
        real_lstat = os.lstat

        def fake_lstat(path, *args, **kwargs):
            if Path(path).name == denied_name:
                raise PermissionError(13, "Permission denied", str(path))
            return real_lstat(path, *args, **kwargs)

        with tempfile.TemporaryDirectory() as tmp:
            for rel, content in files.items():
                path = Path(tmp) / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
            out = io.StringIO()
            with mock.patch.object(module.os, "lstat", fake_lstat), contextlib.redirect_stdout(out):
                code = module.main(["check_provenance.py", tmp])
        return code, out.getvalue()

    def assert_cannot_access(self, code, out, name):
        self.assertEqual(code, 1)
        self.assertIn(f"{name}: cannot access: Permission denied", out)
        self.assertNotIn("loose file", out)
        self.assertNotIn("missing PROVENANCE.json", out)
        self.assertNotIn("Traceback", out)

    def test_entry_of_datasets_without_access_is_cannot_access_not_loose_file(self):
        code, out = self.run_with_lstat_denied({"datasets/secret.txt": "x", "datasets/ds/PROVENANCE.json": cleared()}, "secret.txt")
        self.assert_cannot_access(code, out, "secret.txt")

    def test_dataset_folder_entry_without_access_is_cannot_access(self):
        code, out = self.run_with_lstat_denied({"datasets/ds/PROVENANCE.json": cleared()}, "ds")
        self.assert_cannot_access(code, out, "ds")

    def test_repo_root_datasets_without_access_is_cannot_access(self):
        code, out = self.run_with_lstat_denied({"datasets/ds/PROVENANCE.json": cleared()}, "datasets")
        self.assert_cannot_access(code, out, "datasets")

    def test_file_inside_dataset_without_access_in_symlink_scan_is_cannot_access(self):
        code, out = self.run_with_lstat_denied({"datasets/ds/PROVENANCE.json": cleared(), "datasets/ds/data.txt": "x"}, "data.txt")
        self.assert_cannot_access(code, out, "data.txt")

    def test_inaccessible_manifest_is_reported_once_and_not_as_missing(self):
        code, out = self.run_with_lstat_denied({"datasets/ds/PROVENANCE.json": cleared()}, "PROVENANCE.json")
        self.assert_cannot_access(code, out, "PROVENANCE.json")
        self.assertEqual(out.count("PROVENANCE.json: cannot access"), 1)
        self.assertIn("1 dataset(s), 1 problem(s)", out)

    def test_unscannable_dataset_folder_is_reported_once(self):
        module = load_module()

        def fake_walk(top, topdown=True, onerror=None, followlinks=False):
            onerror(PermissionError(13, "Permission denied", str(Path(top) / "ds")))
            return iter(())

        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "datasets" / "ds").mkdir(parents=True)
            out = io.StringIO()
            with mock.patch.object(module.os, "walk", fake_walk), contextlib.redirect_stdout(out):
                code = module.main(["check_provenance.py", tmp])
        self.assertEqual(code, 1)
        self.assertEqual(out.getvalue().count("::error::"), 1)
        self.assertIn("cannot scan directory", out.getvalue())
        self.assertNotIn("missing PROVENANCE.json", out.getvalue())

    def test_missing_datasets_directory_is_still_not_an_error(self):
        code, out = self.run_with_lstat_denied({"README.md": "x"}, "unrelated")
        self.assertEqual(code, 0)
        self.assertIn("0 dataset(s)", out)

    def test_unlistable_datasets_directory_is_a_structured_error(self):
        module = load_module()
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "datasets").mkdir()
            real_iterdir = Path.iterdir

            def fake_iterdir(self):
                if self.name == "datasets":
                    raise PermissionError(13, "Permission denied", str(self))
                return real_iterdir(self)

            out = io.StringIO()
            with mock.patch.object(Path, "iterdir", fake_iterdir), contextlib.redirect_stdout(out):
                code = module.main(["check_provenance.py", tmp])
        self.assertEqual(code, 1)
        self.assertIn("cannot list directory", out.getvalue())


if __name__ == "__main__":
    unittest.main()

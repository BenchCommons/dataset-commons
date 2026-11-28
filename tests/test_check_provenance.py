"""Tests for scripts/check_provenance.py (spec 002). Standard library only: python3 -m unittest discover tests"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_provenance.py"

SOURCE = {
    "name": "n", "url": "https://example.org/s", "license": "CC0-1.0", "license_url": "https://example.org/l",
    "checked": "2026-11-28", "attribution": "none required", "redistribution_evidence": "terms, clause 2",
}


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

    def test_id_must_match_folder(self):
        code, out = self.run_check({"datasets/ds/PROVENANCE.json": cleared(id="other")})
        self.assertEqual(code, 1)
        self.assertIn("'id' must equal", out)


if __name__ == "__main__":
    unittest.main()

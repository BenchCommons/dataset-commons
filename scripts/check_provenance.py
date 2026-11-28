#!/usr/bin/env python3
"""Check datasets/<id>/PROVENANCE.json against spec 002. Standard library only, no network."""
import json
import os
import re
import stat
import sys
from pathlib import Path

ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
STATUSES = {"draft", "cleared", "blocked"}
PLACEHOLDERS = {"", "todo", "tbd", "unknown", "none", "n/a"}
RESTRICTED = re.compile(r"-SA\b|-NC\b|-ND\b|ODbL", re.IGNORECASE)
ALLOWED_LOOSE = {"README.md", ".gitkeep"}
SOURCE_FIELDS = ("name", "url", "license", "license_url", "checked", "attribution", "redistribution_evidence")


def blank(value, allow_none_required=False):
    if not isinstance(value, str):
        return True
    text = value.strip()
    if allow_none_required and text.lower() == "none required":
        return False
    return text.lower() in PLACEHOLDERS


def check_dataset(folder: Path) -> list[str]:
    errors = []
    name = folder.name
    path = folder / "PROVENANCE.json"

    def err(msg):
        errors.append(f"{path.as_posix()}: {msg}")

    if not ID.match(name):
        err("folder name must be kebab-case")
    manifest_kind = kind_of(path, errors, missing_ok=True)
    if manifest_kind == "missing":
        errors.append(f"{folder.as_posix()}: missing PROVENANCE.json")
        return errors
    if manifest_kind in (None, "symlink"):
        return errors  # access error or link: already reported, and never followed
    if manifest_kind == "special":
        errors.append(unsupported(path))  # never opened: reading a FIFO would block
        return errors
    if manifest_kind == "dir":
        err("PROVENANCE.json must be a regular file")
        return errors
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        err(f"cannot read PROVENANCE.json: {exc.strerror or exc}")
        return errors
    except RecursionError:
        # Python 3.12 raises RecursionError for deeply nested JSON; newer versions raise a JSON error.
        err("invalid JSON: nesting is too deep to parse")
        return errors
    except ValueError as exc:
        err(f"invalid JSON: {exc}")
        return errors
    if not isinstance(data, dict):
        err("must be a JSON object")
        return errors

    if data.get("id") != name:
        err("'id' must equal the folder name")
    if blank(data.get("title")):
        err("'title' is required")
    status = data.get("status")
    if not isinstance(status, str) or status not in STATUSES:
        err("'status' must be draft, cleared or blocked")
        return errors
    if status == "blocked" and blank(data.get("reason")):
        err("blocked: 'reason' is required (what is missing or unclear, and who decides)")
    if status != "cleared":
        return errors

    if blank(data.get("license")):
        err("cleared: 'license' is required")
    elif RESTRICTED.search(data["license"]):
        err(f"cleared: restricted license {data['license']!r} (ShareAlike, NonCommercial, NoDerivatives or ODbL)")
    generated = data.get("generated") is True
    if generated and blank(data.get("generator")):
        err("cleared: generated datasets must name the 'generator'")
    sources = data.get("sources")
    if not isinstance(sources, list) or (not sources and not generated):
        err("cleared: 'sources' must be a non-empty list")
        return errors
    for i, src in enumerate(sources):
        if not isinstance(src, dict):
            err(f"sources[{i}] must be an object")
            continue
        for field in SOURCE_FIELDS:
            if blank(src.get(field), allow_none_required=(field == "attribution")):
                err(f"sources[{i}]: '{field}' is required and must not be a placeholder")
        if isinstance(src.get("checked"), str) and not DATE.match(src["checked"]):
            err(f"sources[{i}]: 'checked' must be YYYY-MM-DD")
        if isinstance(src.get("license"), str) and RESTRICTED.search(src["license"]):
            err(f"sources[{i}]: restricted license {src['license']!r}")
    return errors


def kind_of(path: Path, errors: list, missing_ok: bool = False):
    """'symlink', 'dir', 'file' (regular), 'special' (FIFO, socket, device) or None when the path cannot be inspected (the error is appended).

    One lstat call, never following links, so the result does not depend on how a Python version
    treats PermissionError in Path.is_symlink/is_dir (they raise on 3.12 and may return False on 3.15).
    A missing path returns 'missing' without an error only when missing_ok is set (datasets/ itself); a path
    that vanishes during the scan is an error.
    """
    try:
        mode = os.lstat(path).st_mode
    except FileNotFoundError as exc:
        if missing_ok:
            return "missing"
        errors.append(f"{path.as_posix()}: cannot access: {exc.strerror or exc}")
        return None
    except OSError as exc:
        errors.append(f"{path.as_posix()}: cannot access: {exc.strerror or exc}")
        return None
    if stat.S_ISLNK(mode):
        return "symlink"
    if stat.S_ISDIR(mode):
        return "dir"
    return "file" if stat.S_ISREG(mode) else "special"


def unsupported(path: Path) -> str:
    return f"{path.as_posix()}: unsupported file type (FIFO, socket or device); only regular files and directories are allowed in datasets/"


def find_symlinks(base: Path, failed=None) -> list[str]:
    """Every symbolic link under datasets/, valid or broken, is rejected (spec 002 R4)."""
    errors = []

    def on_error(exc):
        if failed is not None and exc.filename:
            failed.add(Path(exc.filename))
        # os.walk ignores unreadable directories unless told otherwise; a skipped directory could hide data.
        errors.append(f"{Path(exc.filename or base).as_posix()}: cannot scan directory: {exc.strerror or exc}")

    for dirpath, dirnames, filenames in os.walk(base, followlinks=False, onerror=on_error):
        for name in dirnames + filenames:
            path = Path(dirpath) / name
            kind = kind_of(path, errors)
            if kind == "symlink":
                errors.append(f"{path.as_posix()}: symbolic links are not allowed in datasets/ (copy the data and record its provenance)")
            elif kind == "special":
                errors.append(unsupported(path))
    return errors


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else Path(".")
    folders, errors, failed = [], [], set()
    try:
        root_is_dir = stat.S_ISDIR(os.stat(root).st_mode)  # the root argument may itself be a link
    except OSError as exc:
        errors.append(f"{root.as_posix()}: cannot access repository root: {exc.strerror or exc}")
    else:
        if not root_is_dir:
            errors.append(f"{root.as_posix()}: repository root must be a directory")
    base = root / "datasets"
    base_kind = kind_of(base, errors, missing_ok=True) if not errors else "missing"
    if base_kind == "symlink":
        errors.append(f"{base.as_posix()}: symbolic links are not allowed in datasets/")
    elif base_kind == "file":
        errors.append(f"{base.as_posix()}: datasets must be a directory, found a file")
    elif base_kind == "dir":
        errors += find_symlinks(base, failed)
        try:
            entries = sorted(base.iterdir())
        except OSError as exc:
            errors.append(f"{base.as_posix()}: cannot list directory: {exc.strerror or exc}")
            entries = []
        for entry in entries:
            entry_kind = kind_of(entry, errors)
            if entry_kind in (None, "symlink", "special"):
                continue  # access error, link or special file: already reported, and never followed
            if entry_kind == "dir":
                folders.append(entry)
            elif entry.name not in ALLOWED_LOOSE:
                # Loose files directly under datasets/ have no PROVENANCE.json and are data without provenance.
                errors.append(f"{entry.as_posix()}: loose file in datasets/; data must live in datasets/<id>/ with a PROVENANCE.json")
    for folder in folders:
        if folder in failed:
            continue  # the scan error of this folder is already reported
        errors += check_dataset(folder)
    errors = list(dict.fromkeys(errors))  # the scan and the manifest check can report the same path once each
    for e in errors:
        print(f"::error::{e}")
    print(f"{len(folders)} dataset(s), {len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

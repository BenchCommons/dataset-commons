# Tasks: 002

Open items are tracked in [#5](https://github.com/BenchCommons/dataset-commons/issues/5).

- [x] Inventory the repo: no datasets, sources or attributions exist.
- [x] Write the spec, plan and ADR 0001 (proposed).
- [x] Add `scripts/check_provenance.py` and the `provenance` CI job.
- [x] Link the spec from the README.
- [x] Reject loose files under `datasets/` and require `reason` for `blocked`; add `tests/test_check_provenance.py` (stdlib) and run it in CI.
- [x] Reject symbolic links under `datasets/` and report a non-string `status` as a structured error.
- [x] Report unreadable directories and an unreadable `PROVENANCE.json` as structured errors (mock-based tests).
- [x] Report an inaccessible dataset folder (`PermissionError` from `Path.is_file`, seen on Python 3.12) as `cannot access`, not as missing.
- [x] Classify paths with one `os.lstat` call and report `cannot access` for denied `lstat` on `datasets/`, its entries and files inside datasets (no loose-file or missing misreport); suite run on Python 3.12 and 3.15.
- [x] Fail when the root argument is missing or not a directory, when `datasets` is a regular file or `PROVENANCE.json` is a directory; use `kind_of` for the manifest and report each error once.
- [x] Reject FIFOs, sockets and devices without opening them, and report `RecursionError` from deeply nested JSON as invalid JSON (tests with timeout and `skipUnless(os.mkfifo)`).
- [ ] Maintainer accepts or amends ADR 0001.
- [ ] Maintainer chooses the repo `LICENSE` for code and metadata (.product ADR 0003), then add it.
- [ ] Spec 001 (#1): for each dataset added, write `PROVENANCE.json` with verified sources, or mark it `blocked` with the reason.

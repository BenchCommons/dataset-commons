# Plan: 002

## Layout
```
datasets/<id>/PROVENANCE.json   one per dataset (R2)
datasets/<id>/...               data files (a folder without PROVENANCE.json fails, R4)
scripts/check_provenance.py     the CI check (Python 3 standard library only)
docs/adr/0001-...md             the decision
```
`datasets/` does not exist yet and is not created by this change.

## Check
`python3 scripts/check_provenance.py [root]` (default `.`):
1. If `datasets/` is missing, print `0 dataset(s)` and exit 0.
2. Any symbolic link under `datasets/` (valid or broken, never followed) fails. Directories that `os.walk` cannot scan, an unlistable `datasets/` and an unreadable or inaccessible `PROVENANCE.json` fail with a message naming the path (an access error is never reported as a missing file). Entries are classified with one `os.lstat` call (`kind_of`), so a path that cannot be inspected (no `x` on `datasets/` or a dataset folder, no access to the repo root) is reported as `cannot access`, never as a loose file or a missing manifest, on any Python version. Only a `datasets/` that does not exist is accepted; `datasets` as a regular file fails. The root argument must exist and be a directory (a link to a directory is followed); a valid root without `datasets/` passes with `0 dataset(s)`. `kind_of` returns `file` only for regular files; FIFOs, sockets and devices are `special`, reported as `unsupported file type` (in the scan and for the manifest, once) and never opened. A `RecursionError` from `json.loads` (Python 3.12, deeply nested input) is reported as `invalid JSON: nesting is too deep to parse`. `PROVENANCE.json` is classified with the same `kind_of` call: missing, access error, link (already reported) and directory are distinct outcomes, and identical errors are reported once, so Python 3.12 and 3.15 print the same result. Any file directly under `datasets/` other than `README.md` and `.gitkeep` fails (R4). For each folder: id pattern (R1), `PROVENANCE.json` present and valid JSON, `id` equals the folder name.
3. Required fields by status (R2, R3): `draft` needs `id`, `title`, `status`; `blocked` also needs a non-placeholder `reason`; `cleared` needs all fields.
4. Placeholder values (`TODO`, `TBD`, `unknown`, `none`, empty) fail on `cleared`. `"none required"` is valid only for `attribution`.
5. License filter (R3): case-insensitive match of `-SA`, `-NC`, `-ND` or `ODbL` in the data license or any source license fails on `cleared`. The filter is conservative and can miss a restriction that is not in the identifier, so review stays mandatory.
6. Print one `::error::` line per problem, exit 1 when any.

No network access, no license detection, no defaults.

## CI
A `provenance` job in `.github/workflows/ci.yml` runs the script on push to `main` and on pull requests.

## Verification
- Docs CI (structure, specs and ADRs, relative links) on the PR.
- The script on the current tree (expects `0 dataset(s)`).
- `python3 -m unittest discover tests` (stdlib, temporary directories): missing `PROVENANCE.json`, loose file and symlinks (broken, valid, directory, `PROVENANCE.json`) under `datasets/`, non-string `status`, deeply nested JSON (real and mocked `RecursionError`), FIFO as manifest or data file with a timeout, special file modes by mock, root errors (missing, file), `datasets` as a file, `PROVENANCE.json` as a directory, OS errors (`lstat` denied on the root `datasets/`, on an entry, on a dataset folder and inside a scan; unreadable directory, unlistable `datasets/`, unreadable `PROVENANCE.json`, simulated with mocks), `blocked` without `reason`, `cleared` with a placeholder, restricted licenses (SA, NC, ND, ODbL), id mismatch, valid `cleared`, `draft` and `blocked` with reason. The tests use synthetic values only and assign no real license.

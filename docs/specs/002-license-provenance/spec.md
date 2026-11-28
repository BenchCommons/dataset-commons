# 002. Per-dataset license and provenance

Issue: [#5](https://github.com/BenchCommons/dataset-commons/issues/5). ADR: [0001](../../adr/0001-per-dataset-license-and-provenance.md). Related: [#1](https://github.com/BenchCommons/dataset-commons/issues/1) (spec 001, the initial dataset list, not started).

## What
A policy and a CI check so that no dataset is packaged or published without an explicit license and evidence of the right to redistribute. This spec adds no dataset, assigns no license and copies no data.

## Inventory (facts, `main` 2026-11-28)
| Item | Found |
|---|---|
| Datasets | none |
| Source records, metadata, attribution files | none |
| `LICENSE` | none (`license: null` on GitHub) |
| Specs, ADRs | none before this change |
| CI | `ci.yml` calls the org docs CI (structure, specs and ADRs, relative links) |

Because no dataset exists, no third-party rights decision is needed to define the rules. Each future dataset may need one, and that is recorded per dataset (see Blockers).

## Requirements
- **R1** Datasets live in `datasets/<id>/`, where `<id>` matches `^[a-z0-9]+(-[a-z0-9]+)*$` (the `<name>` of input ids `commons/<name>` in the input contract).
- **R2** Each dataset has `datasets/<id>/PROVENANCE.json` with:
  - `id` (equal to the folder name), `title`, `status` (`draft`, `cleared` or `blocked`), `license` (SPDX expression or `LicenseRef-<name>`, for the dataset content), `generated` (`true` when produced by code in this org, with `generator` naming it), and `reason` (required when `status` is `blocked`: what is missing or unclear and who decides; not a placeholder).
  - `sources`, a non-empty list (unless `generated` is `true`) of objects with `name`, `url`, `license`, `license_url`, `checked` (date, `YYYY-MM-DD`), `attribution` (exact required notice, or `"none required"`) and `redistribution_evidence` (non-empty text).
- **R3** `status` `cleared` requires every field in R2 filled, no placeholder values (`TODO`, `TBD`, `unknown`, `none` as a license), and no source license that is ShareAlike, NonCommercial or no-derivatives (identifiers containing `-SA`, `-NC`, `-ND` or `ODbL`; the check is a conservative filter, see the plan). The data `license` must also not be one of those.
- **R4** Every folder under `datasets/` must have a `PROVENANCE.json`, and no file may sit loose directly under `datasets/` (only `README.md` and `.gitkeep` are allowed), so no data file can be added without it. Symbolic links, valid or broken, are not allowed anywhere under `datasets/` (they can point outside the reviewed tree or hide data), and `status` must be one of the three strings or the check reports it without crashing. A directory or `PROVENANCE.json` that cannot be read is a reported error, never a silent skip or a traceback; a path that cannot be inspected is `cannot access`, not a loose file or a missing manifest. `datasets` that exists but is not a directory, and a root argument that is missing or not a directory, fail; a valid root with no `datasets/` has 0 datasets and passes. Only regular files and directories are allowed under `datasets/`: FIFOs, sockets and devices are rejected as an unsupported file type without being opened, and JSON too deeply nested to parse is reported as invalid JSON, never as a traceback. Only `cleared` datasets may be packaged or released.
- **R5** `README.md` of the repo states where licenses and sources are listed.
- **R6** The check never assigns, infers or defaults a license.

## Blockers (decisions this spec does not take)
- **Repo `LICENSE`** for code, scripts and metadata: maintainer decision, [.product ADR 0003](https://github.com/BenchCommons/.product/blob/main/docs/adr/0003-default-branch-and-licenses.md) is still proposed. Issue #5 stays open for it.
- **Each dataset's license and redistribution right**: decided when the dataset enters (spec 001 of #1). Any dataset whose source needs legal judgment or permission is set to `blocked` with the exact reason in its `PROVENANCE.json` and in the PR. Independent datasets continue.
- **Acceptance of ADR 0001** itself.

## Acceptance criteria
- [ ] Maintainer accepts ADR 0001 (or amends it).
- [ ] `scripts/check_provenance.py` passes on the current tree and runs in CI.
- [ ] `tests/test_check_provenance.py` (`python3 -m unittest discover tests`) shows the script fails on a dataset folder without `PROVENANCE.json`, a loose file or a symbolic link (valid or broken) under `datasets/`, a non-string `status`, a `blocked` dataset without `reason`, a `cleared` dataset with a missing or placeholder field, and a restricted license.
- [ ] README links to this spec.
- [ ] Repo `LICENSE` added after the maintainer decision (tracked in #5).

## Out of scope
Choosing licenses, adding datasets, release packaging, the input manifest and sampling (owned by [tools-dataset](https://github.com/BenchCommons/tools-dataset/blob/main/docs/specs/001-input-contract/spec.md)).

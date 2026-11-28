# dataset-commons

Small shared datasets (texts, graphs, numbers) used as common inputs by the BenchCommons catalogs.

Datasets follow the input contract owned by [tools-dataset](https://github.com/BenchCommons/tools-dataset): deterministic sizes, checksums, versioned releases.

Status: starting. The first spec is being defined in issue #1. Specs live in `docs/specs/<NNN>-<feature>/`.

## Licenses and sources

Each dataset declares its own license, sources and redistribution evidence in `datasets/<id>/PROVENANCE.json`. No dataset is packaged or published until it is `cleared`. The rules are in [spec 002](docs/specs/002-license-provenance/spec.md) and [ADR 0001](docs/adr/0001-per-dataset-license-and-provenance.md). The repository has no datasets yet and no `LICENSE` file; the license for code and metadata is tracked in [#5](https://github.com/BenchCommons/dataset-commons/issues/5).

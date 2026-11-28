# AGENTS.md — dataset-commons

Follow the org-wide rules in [BenchCommons/.github AGENTS.md](https://github.com/BenchCommons/.github/blob/main/AGENTS.md) and the decisions in [.product](https://github.com/BenchCommons/.product).

Repo-specific stack and runbooks will be added here with spec 001 (issue #1).

## Datasets and licenses
- Never add data under `datasets/<id>/` without a `datasets/<id>/PROVENANCE.json` (spec 002). Never assign or guess a license: record the verified source and evidence, or set `status` to `blocked` with the reason.
- A `blocked` dataset needs a `reason`. Loose files and symbolic links under `datasets/` are rejected.
- Check: `python3 scripts/check_provenance.py`; tests: `python3 -m unittest discover tests` (standard library only, no network).

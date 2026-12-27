# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning follows [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-26

### Added

- Golden dataset of 12 cases across 11 failure categories and a deterministic
  mock AI test agent (stdlib only, no API key).
- Trajectory scoring: tool-call sequence, outcome and field assertions scored
  separately; pass rate, assertion count, average latency and estimated cost
  aggregated in console, JSON and Markdown reports.
- Standard run: 12/12 (100%), assertions 28/28. `--demo-failures` flawed-agent
  mode scores 5/12 and exits 1 by design (not run in CI).
- Failure catalogue (`failures.md`), 11 unit tests, GitHub Actions CI and
  terminal demo image (`docs/demo.svg`).

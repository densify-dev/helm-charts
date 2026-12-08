# Changelog

All notable changes to the Kubex autotuner UI Helm chart will be documented in this file.

## [Unreleased]

## [0.9.3] - 2026-12-08

### Changed
- Update the default UI image to 0.9.3.

## [0.9.2] - 2026-12-07

### Changed
- Update the default UI image to 0.9.2.
- Remove the UI's kube-state-metrics requirement. Live aggregate GPU coverage now uses cAdvisor `container_memory_working_set_bytes` presence and runtime container IDs.

### Fixed
- Separate controller GPU targets from sizing inputs, explain automation states, and identify synthetic data throughout the demo.

---

## [0.9.1] - 2026-12-04

### Changed
- Pre-launch release preparation

---

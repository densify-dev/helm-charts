# Changelog

All notable changes to the Kubex autotuner UI Helm chart will be documented in this file.

## [Unreleased]

### Changed
- Remove the UI's kube-state-metrics requirement. Live aggregate GPU coverage now uses cAdvisor `container_memory_working_set_bytes` presence and runtime container IDs.

### Fixed
- Separate controller GPU targets from sizing inputs, explain automation states, and identify synthetic data throughout the demo.

---

## [0.9.1] - 2026-12-04

### Changed
- Pre-launch release preparation

---

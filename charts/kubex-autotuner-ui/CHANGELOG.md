# Changelog

All notable changes to the Kubex autotuner UI Helm chart will be documented in this file.

## [Unreleased]

### Added
- Overview shows which GPUs the controller tunes, against its GPU limit. It also lists containers skipped because of the GPU limit and marks them in the table. The container page explains when a container was skipped because of the GPU limit.

## [0.9.5] - 2026-12-08

### Changed
- Remove the cAdvisor prerequisite. Aggregate GPU coverage now uses `kubex_gpu_container_requests` presence, including zero requests; containers omitted from requests cannot be detected.

## [0.9.4] - 2026-12-08

### Fixed
- Show compute and memory capacity covered by the retained recommended GPU fractions in the configuration table, rather than latest sizing inputs.
- Show known recommended memory-limit enforcement when converting a whole GPU to NvFractions or HAMi-core, instead of "Collecting".

## [0.9.3] - 2026-12-07

### Fixed
- Restore recommendation history coverage across workload recreation by matching namespace and workload name rather than requiring UID-backed history.

## [0.9.2] - 2026-12-07

### Breaking
- Live telemetry and replica lifetimes now include only currently verified Pods and container IDs. Deleted Pods and prior container incarnations are excluded even when Prometheus retains their samples; Pod-name matching alone cannot establish UID-backed ownership.

### Added
- Discover GPU containers across Deployment, StatefulSet, DaemonSet, Job, CronJob, Rollout, AnalysisRun, StrimziPodSet and KubeAI Model, including workloads without policies and GPU templates without Pods.
- Include zero-Pod Models without inventing container metadata; extend read-only RBAC for supported controllers.

### Changed
- Remove the UI's kube-state-metrics requirement. Live aggregate GPU coverage now uses cAdvisor `container_memory_working_set_bytes` presence and runtime container IDs.

### Fixed
- Allow standalone UI browser login over HTTP, including Service port-forwards, while retaining token authentication and same-host origin checks.
- Preserve automation reasons and messages when history is unavailable, and expose the history explanation separately in the API and UI.
- Share short-lived inventory reads, tolerate missing built-in controller permissions, detect MIG GPU resources and retain workload readiness. Keep CronJob/Rollout policy grouping consistent and explicitly label unavailable policy history. Remove unused controller get permissions.
- Return a descriptive error for malformed StrimziPodSet pod entries instead of panicking.
- Limit summary metric batches to discovered workload kinds in each namespace, avoiding unrelated metrics.
- Require an explicit GPU fraction target for multi-container Pods instead of assigning annotations to the first container.
- Preserve workload inventory when optional controllers cannot be listed, with a permission warning for denied access.
- Exclude CPU-only sidecars and retain GPU containers with unknown allocations or recommendations.
- Separate controller GPU targets from sizing inputs, explain automation states, and identify synthetic data throughout the demo.

---

## [0.9.1] - 2026-12-04

### Changed
- Pre-launch release preparation

---

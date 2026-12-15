# Changelog

All notable changes to the gpu-process-exporter Helm chart will be documented in this file.

## [1.1.12] - 2026-12-15

### Added
- Added configurable `priorityClassName` to the DaemonSet pod template.

### Removed
- Removed `topologySpreadConstraints` from the DaemonSet template, values, and schema, as topology spread constraints are not applicable to DaemonSets.

---

## [1.1.11] - 2026-12-15

### Added
- Added `reportZeroMediaUtilization` value (default `false`) to configure the `REPORT_ZERO_MEDIA_UTILIZATION` environment variable.

### Changed
- Updated gpu-process-exporter image to 1.1.7

### Exporter release notes

- Report `0` for `kubex_gpu_container_sm_utilization_percent_seconds_total` and `kubex_gpu_container_memory_utilization_percent_seconds_total` on idle GPU processes when NVML process utilization queries are supported, while omitting them when unsupported (such as MIG).
- Added `REPORT_ZERO_MEDIA_UTILIZATION` (default `false`) to optionally report zero utilization counters for media engines (`enc`, `dec`, `ofa`, `jpg`) when supported by NVML.
- Fixed `kubex_gpu_container_protected_memory_bytes` to aggregate `GetRunningProcessDetailList` directly per container, handle `NVML_VALUE_NOT_AVAILABLE`, and clear stale series on query failures or process exits.
- Fixed NVML accounting metrics (`kubex_gpu_container_accounting_*`) to avoid emitting fake zeros on failed queries, filter `NVML_VALUE_NOT_AVAILABLE` readings, suppress zero start times, and clear stale gauges when queries fail or fields become unavailable.
- Upgraded Go (`1.27.5`), dependencies (`go-nvml`, Kubernetes client libraries, `golang.org/x/*`), `golangci-lint`, and CI actions to address CVEs.

---

## [1.1.10] - 2026-11-30

### Changed
- Updated gpu-process-exporter image to 1.1.6

### Exporter release notes



- Added `kubex_gpu_device_memory_total_bytes` for physical GPU memory capacity, including idle GPUs.
- Fixed container GPU memory usage to sum distinct GPU processes in the same container.

---

## [1.1.9] - 2026-11-26

### Changed
- Updated gpu-process-exporter image to 1.1.5

---

## [1.1.8] - 2026-11-17

### Added
- Added helm.sh/chart and app.kubernetes.io/version labels to resources
- Added version label sanitization for image tags
- Added automated tests to verify version labels

### Changed
- Updated .helmignore to exclude test files

---

## [1.1.7] - 2026-11-13

### Changed
- Updated gpu-process-exporter image to 1.1.4

---

## [1.1.6] - 2026-11-11

### Changed
- Updated gpu-process-exporter image to 1.1.3

---

## [1.1.5] - 2026-10-23

### Security
- Fixed CVE-2026-111943

### Changed
- Updated gpu-process-exporter image to 1.1.2

---

## [1.1.4] - 2026-08-31

### Changed
- Updated gpu-process-exporter image to 1.1.1

---

## [1.1.3] - 2026-08-26

### Changed
- Updated gpu-process-exporter image to 1.1.0

---

## [1.1.2] - 2026-08-20

### Added
- Added kubernetes.io/arch toleration to support multi-architecture clusters

---

## [1.1.1] - 2026-08-06

### Added
- Added kubernetes.io/os: linux requirement to nodeSelector

### Changed
- Updated values.schema.json to reflect latest values file

---

## [1.1.0] - 2026-07-15

### Added
- Added configurable scheduling settings including:
  - nodeSelector
  - tolerations
  - affinity
  - topologySpreadConstraints

---

## [1.0.0] - 2026-05-19

### Added
- Initial release of gpu-process-exporter Helm chart
- DaemonSet deployment for GPU process monitoring
- ServiceAccount and RBAC configuration
- Prometheus scrape annotations support
- Configurable resource limits and requests
- Support for custom hostProcMount and nvmlSearchPath
- Initial image: densify/gpu-process-exporter:1.0.0

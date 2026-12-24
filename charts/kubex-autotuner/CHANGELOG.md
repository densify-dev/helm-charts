# Changelog

All notable changes to the kubex-autotuner chart will be documented in this file.

## [1.0.6] - 2026-12-24

### Changed

- Updated kubex-autotuner-ui dependency to 0.9.7.

## [1.0.5] - 2026-12-24

### Changed

- Updated kubex-automation-engine dependency to 1.22.0.

## [1.0.4] - 2026-12-17

### Changed

- Updated gpu-process-exporter dependency to 1.1.12.
- Updated kubex-automation-engine dependency to 1.21.2.

## [1.0.3] - 2026-12-15

### Added

- `kubex:vllm_kv_cache_coverage` recording rules (`:5m` and `:windows1h`): one record per container for each 5 minutes with KV cache occupancy at any cache size, without a statistic. The automation engine counts a vLLM container's history from them, so a resize, which changes the cache size, no longer restarts it. Older engines ignore them.

## [1.0.2] - 2026-12-15

### Added

- Added `gpu-process-exporter.reportZeroMediaUtilization` value (default `false`) to configure the `REPORT_ZERO_MEDIA_UTILIZATION` environment variable in the `gpu-process-exporter` subchart.

### Changed

- Updated gpu-process-exporter dependency to 1.1.11.

## [1.0.1] - 2026-12-14

### Changed

- Updated the kubex-automation-engine dependency to 1.21.1.

## [1.0.0] - 2026-12-14

### Changed

- Initial release of the Kubex Autotuner chart with Utilization and KV-cache GPU fractions rightsizing

## [0.1.0] - 2026-12-02

### Added
- Pre-release of the Kubex Autotuner chart.
---

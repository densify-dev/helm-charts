# Changelog

All notable changes to the kubex-autotuner chart will be documented in this file.

## [1.0.0-rc1] - 2026-12-09

### Changed
- Bundle engine chart 1.21.0 with controller image `densify/automation-controller:1.21.0-beta1` and UI chart/image 0.9.5.

- Match vLLM discovery pod labels with OR semantics. Any configured key/value pair selects a pod; values remain literal and the configured port filter still applies.

- Supply Prometheus and UI to the automation stack, with nested engine and exporter disabled there. Standalone defaults and override paths are unchanged.

- Disable kube-state-metrics and remove its scrape job; use UI 0.9.5.

- Bundle the PR #374 UI chart with authenticated port-forward defaults and shared Prometheus.
- Use engine chart 1.21.0 with CRD minimum version 1.21.0; build the engine/UI dependencies from local sources.
- Preserve workload scrape labels, collect pod lifecycle metrics, and add GPU history rules.
- Disable engine self-automation in the standalone stack.
- Sync the vLLM KV cache recording rules with automation-controller PR 271 (hack/prometheus-rules/vllm-kv-cache-rules.yaml there): ambiguous pods are left out of the joins, and preemptions are read over 10 minutes.
- Enable Log/Exec KV-cache sources by default through engine RBAC overrides, granting `get` on `pods/log` and `create` on `pods/exec` cluster-wide. Both remain disabled in the standalone engine chart.
- Inherit the UI's authenticated pod port-forward default without a UI Service; disable the UI in the OpenShift profile pending support.
- Add offline publication lint values while keeping production CRD checks enabled.
- Release kubex-crds 1.21.0 with LocalProactivePolicy and require that version in the engine.

## [0.1.0] - 2026-12-02

### Added
- Initial release of the Kubex Autotuner chart.
---

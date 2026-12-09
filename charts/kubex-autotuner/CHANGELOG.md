# Changelog

All notable changes to the kubex-autotuner chart will be documented in this file.

## Unreleased

- Match vLLM discovery pod labels with OR semantics. Any configured key/value pair selects a pod; values remain literal and the configured port filter still applies.

- Supply Prometheus and UI to the automation stack, with nested engine and exporter disabled there. Standalone defaults and override paths are unchanged.

- Disable kube-state-metrics and remove its scrape job; use UI 0.9.3.

- Bundle the PR #374 UI chart with authenticated port-forward defaults and shared Prometheus.
- Sync engine and CRDs to 1.20.0; build the engine/UI dependencies from local sources.
- Preserve workload scrape labels, collect pod lifecycle metrics, and add GPU history rules.
- Disable engine self-automation in the standalone stack.
- Sync the vLLM KV cache recording rules with automation-controller PR 271 (hack/prometheus-rules/vllm-kv-cache-rules.yaml there): ambiguous pods are left out of the joins, and preemptions are read over 10 minutes.
- Grant the engine pods/log and pods/exec in every namespace for the Log and Exec KV cache sources (rbac.vllm).

## [0.1.0] - 2026-12-02

### Added
- Initial release of the Kubex Autotuner chart.
---

# Kubex Autotuner chart TODO

This file contains only work owned by the standalone Helm chart.

## Implementation

- [ ] Make the chart renderable in a clean checkout by resolving the dependencies declared in `Chart.yaml`.
- [ ] Verify the engine value paths used by the autotuner chart:
  - `kubex-automation-engine.webhook.podMutation.additionalWebhook.enabled`
  - `kubex-automation-engine.kaiQueues.enabled`
- [ ] Add `prometheus.appMetricNames` and `prometheus.appScrapeConfigs` support if required by the autotuner configuration.
- [ ] Define the autotuner values contract for `none`/deferred sharing, `NvFractions`, and `HamiCore`.
- [ ] Ensure sharing-enabled values render the KAI queues and additional pod-mutation webhook, while deferred-sharing values render neither.
- [ ] Ensure values cannot produce mismatches between the selected sharing backend, scheduler settings, KAI configuration, and expected sharing mode.
- [ ] Resolve the vLLM metric configuration exposed by the chart, including KV-cache and preemption metrics.
- [ ] Verify that the chart configures the engine metrics Service and `/metrics` scrape for `kubex_local_proactive_target_gpus` with the required labels.
- [ ] Add render tests for GPU utilization, memory, vLLM metrics, sharing modes, and invalid configurations.


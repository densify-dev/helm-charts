# Kubex Autotuner chart TODO

This file tracks work still needed to make the standalone `kubex-autotuner` chart match `kubex-autotuner-install-agent-guide.md`. It is intentionally separate from the installation guide: the guide describes the operator workflow; this file describes chart implementation and release gaps.

## Blockers

- [ ] Make the chart renderable in a clean checkout. `Chart.yaml` declares remote dependencies, but this chart currently has no `charts/` directory or local templates. Decide whether dependency archives are committed or fetched by CI/release tooling.
- [ ] Add CI validation: `helm dependency build`, `helm lint`, and `helm template` using every supported values branch.
- [ ] Publish a versioned chart repository or OCI reference and replace `<autotuner-chart-reference>` in the installation workflow.
- [ ] Record the exact tested versions of the chart, `kubex-automation-engine`, `gpu-process-exporter`, Prometheus, and `kubex-crds`.
- [ ] Verify the engine value paths used by the guide against the pinned engine dependency:
  - `kubex-automation-engine.webhook.podMutation.additionalWebhook.enabled`
  - `kubex-automation-engine.kaiQueues.enabled`
- [ ] Prove that the sharing-enabled branch renders the KAI queues and additional pod-mutation webhook, and that the deferred-sharing branch renders neither.

## Prometheus and vLLM

- [ ] Add `prometheus.appMetricNames` and `prometheus.appScrapeConfigs` support to the standalone chart, or explicitly remove those paths from the installation guide.
- [x] Implement configurable vLLM pod-label selectors with literal/RE2 handling and AND semantics for multiple labels. The current standalone values hard-code `app.kubernetes.io/name=vllm` and a container port named `http`.
- [ ] Add tests for arbitrary label names, special characters, multiple labels, empty selectors, and duplicate normalized label names.
- [ ] Resolve the vLLM metric contract. The guide says the allowlist is latency-only and KV-cache metrics are a TODO, while `values.yaml` already filters KV-cache and preemption metrics and defines recording rules for them.
- [ ] Document and test the required vLLM metric names, labels, scrape port, recording rules, and controller consumption if KV-cache sizing is supported.
- [ ] Verify that the engine metrics Service and `/metrics` endpoint expose `kubex_local_proactive_target_gpus` with the labels required by the guide, and that Prometheus scrapes it.
- [ ] Add rendered or live checks confirming GPU utilization and memory metrics are available to the controller.

## CRDs, policies, and backend configuration

- [ ] Pin and document the tested `kubex-crds` version and installation order.
- [ ] Validate that `AutomationStrategy` and `LocalProactivePolicy` at `rightsizing.kubex.ai/v1alpha1` exist and accept every policy branch in the guide.
- [ ] Decide whether policy resources remain customer/GitOps-owned or become opt-in chart templates.
- [ ] If policies remain external, ship versioned example manifests and validation for:
  - [ ] `NvFractions`, `HamiCore`, and deferred sharing
  - [ ] scoped and whole-namespace policies
  - [ ] `RecommendOnly` and guarded `Apply`
  - [ ] `minimumHistory` values `15m` and `24h`
  - [ ] vLLM `kvCacheSizing` enabled and disabled
- [ ] Define a chart values contract for `none`, `NvFractions`, and `HamiCore`, or explicitly state that the chart only consumes externally installed sharing backends.
- [ ] Prevent or clearly report mismatches between the selected backend, scheduler override, KAI queue settings, and policy `gpuSharingMode`.
- [ ] Ensure `Apply` cannot be enabled accidentally without the required sharing backend and separate operational approval.

## UI and ownership

- [ ] Confirm whether a UI is installed by the standalone release. The guide requires a Service on port 8080, but the current values disable the engine gateway and do not document a UI Service name.
- [ ] If a UI exists, document its exact Service name, port, readiness requirement, and local-only port-forward command.
- [ ] If no standalone UI exists, remove or clearly qualify the UI section of the installation workflow.
- [ ] Define how standalone and `kubex-automation-stack` ownership is detected for the exporter, engine, and Prometheus.
- [ ] Add a documented migration path and guardrails so both charts cannot silently own the same resources.

## Reliability and release quality

- [ ] Add branch coverage for sharing on/off, both sharing backends, vLLM selector combinations, policy branches, and invalid configurations.
- [ ] Validate that all `kubex` pods become Ready within the documented 10-minute Helm timeout.
- [ ] Test Prometheus persistence, retention, resource sizing overlays, and behavior when the PVC cannot be bound.
- [ ] Document supported node placement, tolerations, security context, and storage requirements for the standalone release.
- [ ] Add upgrade tests covering dependency upgrades, failed Helm revisions, and rollback expectations.
- [ ] Add a chart changelog entry when each TODO is completed and update the installation guide to remove obsolete provisional instructions.

## Open questions requiring owner decisions

1. Should dependency archives be committed under `kubex-autotuner/charts/`, or should releases and CI always run `helm dependency build`?
2. What is the canonical published chart/OCI reference and release version for `<autotuner-chart-reference>`?
3. Which exact `kubex-crds` version is compatible with engine `1.19.0` and the two policy kinds in the guide?
4. Are `NvFractions` and `HamiCore` both supported by this chart release, or should one be removed from the supported matrix?
5. Is GPU sharing installed and owned outside this chart, or should the chart install/configure any part of KAI, the isolator, or the NVIDIA stack?
6. Should policy objects be rendered by Helm, or must customers manage them separately through GitOps/manual `kubectl apply`?
7. Is `Apply` mode supported in the first standalone release? If yes, what safety checks and rollback expectations are required?
8. Are vLLM KV-cache and preemption metrics supported controller inputs now, or should the current recording rules be treated as unfinished scaffolding?
9. What is the supported vLLM discovery contract: fixed `app.kubernetes.io/name=vllm`, arbitrary pod labels, Service labels, or both?
10. Which container port should vLLM expose for scraping, and must it be named `http`?
11. Is a UI included in the standalone chart? If so, which dependency owns it and what is the stable Service name?
12. What is the supported upgrade/migration path between standalone `kubex-autotuner` and `kubex-automation-stack`?
13. Which Kubernetes, runtime, GPU Operator, NVIDIA driver, device-plugin, and KAI versions should be enforced by preflight validation rather than documented only as prerequisites?


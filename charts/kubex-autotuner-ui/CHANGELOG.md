# Changelog

All notable changes to the Kubex autotuner UI Helm chart will be documented in this file.

## [Unreleased]

### Added
- When the resizing policy is in RecommendOnly mode, the container page shows the `kubectl patch` command that switches it to Apply mode, with a copy button and a link to the install guide's prerequisites. The command covers every workload the policy matches. Without GPU sharing, the panel asks to set up sharing first instead.
- Show "Pod failing" when a container is crash looping, ended with an error or OOMKilled, or is not ready after restarting from an error, with the failing pod count, the restarts and last exit of the pod with the most restarts, and running pods out of observed pods. It outranks recommendation statuses in container details, the explorer and the overview. A failing container's recommendation still counts toward the overview totals. It reads the pod status the UI already lists, so RBAC is unchanged.

### Changed
- Group missing KV-cache inputs under "KV-cache data unavailable", with the specific reason in the detail. This covers the KV block size, calibration, max model length, whole-GPU and model layout reasons, and missing history for vLLM containers under KV-cache sizing. Other containers under the same policy keep their plain history wait. Block size source and calibration-not-saved warnings don't take over the status from the reason the run was skipped, history waits included, and a reason the controller repeats per source is explained once.
- Show sandbox allocation changes within the default one-hour chart, including full-GPU-to-fraction resizes for translation-service and vllm-optimized. Manage 16 of 20 sandbox GPUs.
- Show two sandbox vLLM examples: an unoptimized workload in RecommendOnly mode and an optimized workload whose KV-memory-driven fraction raises cache occupancy from 20% to 80% within the default one-hour view. Keep KV-cache occupancy histories and the sandbox badge without repeated demo notices.

### Fixed
- Recognize the controller's renamed GPU eligibility reasons.
- Show "KV-cache sizing disabled" for the `vllm-kv-sizing` skip instead of an unrecognized issue, with a link on how to enable KV-cache sizing.
- Show KV-cache sizing details and the KV-cache sizing note for targets sized after preemptions (`kv_cache_preemption`).
- Count a failing container without a policy under "No policy" in the overview totals.
- Compare running pods with observed pods over the same pods, so a terminating pod can't hide that a current pod isn't running.

## [0.9.6] - 2026-12-11

### Added
- Show tuned GPUs against the controller GPU limit, list containers skipped because of that limit, and explain skips in container details.
- Add Average / Peak controls for usage graphs, including live KV-cache occupancy, with peak-preserving curves and coverage-weighted summaries.
- Show published-target memory-sizing provenance separately from the latest calculation outcome, issues and KV bytes-per-block sources.
- Plot vLLM estimated memory usage from timestamp-matched controller baselines and occupied KV bytes, leaving unsupported intervals unknown.

### Changed
- Separate calculated compute and memory demand, published allocation targets and applied settings. Plot historical settings as step lines and use published allocation targets for recommended memory requests and limits.
- Move graph legends below plots, show inspected values inline with timestamp guides, and display memory in GiB. Remove floating tooltips, footer diagnostics and redundant labels.
- Compact KV-cache sizing details above the resizing-policy settings, show configured minimum history, and remove routine coverage notices and configuration disclaimers.
- Use consistent animated history, KV-cache data and analysis waiting states across views. Keep retained targets and the latest run's diagnosis visible during recalculation.
- Extend read-only chart RBAC to get the controller's named `global-config` GlobalConfiguration for GPU-limit reporting.

### Fixed
- Preserve observed telemetry for removed replicas, restarted containers and recreated same-name workloads, including deleted KubeAI Model Pods. Historical name matching does not verify ownership.
- Preserve supported vLLM memory estimates across recalculation, runtime replacement and controller restarts without backfilling missing calibration evidence.
- Deduplicate equivalent GPU scrape sources, retain recommendation history during allocation gaps, and connect graph lines across missing observations and timestamp buckets.
- Keep history readiness fresh with batched coverage queries. Advance to "Waiting for analysis" when sufficient history is available without inventing numeric KV-cache coverage.
- Explain GPU eligibility, `above-one-gpu`, `no-usage` and missing-recording-history diagnostics instead of showing unrecognized issues.
- Preserve each signal's percentile and headroom for KV-cache sizing, and reject conflicting controller producers and policies rather than combining their targets or diagnostics.
- Keep the logout button right-aligned and the container detail header styled while data is loading.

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

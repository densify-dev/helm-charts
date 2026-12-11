# Changelog

All notable changes to the Kubex autotuner UI Helm chart will be documented in this file.

## [Unreleased]

### Changed
- Show controller `rules-missing` skips as animated "Waiting for history" instead of "Recording rules missing".
- Remove recommendation age and "retained" labels from graph legends.
- Use published allocation targets for the memory chart's recommended request and limit instead of calculated memory demand.
- Remove the default controller eligibility disclaimer from container details.
- Use fresh controller-confirmed, runtime-scoped KV history readiness to show "Waiting for analysis" without inventing numeric KV coverage. Keep the last run's missing-recording-data diagnosis visible during reanalysis.
- Keep history readiness in fresh inventory responses and batch coverage queries across containers. Show "Checking history" while coverage is unknown.
- Show animated "Waiting for KV-cache data" when the latest KV block size is missing.
- Show animated "Checking history" until coverage is known, then "Waiting for analysis" after sufficient history.
- Keep lifecycle messages in Recommended configuration. Show "Waiting for history" for fresh KV-cache history and "Updating recommendation" beside retained targets during recalculation.
- Remove the "Enforced" label beside current and recommended memory limits.
- Show controller `no-usage` skips as animated "Waiting for history" unless another blocker takes priority. Omit explanatory paragraphs beneath waiting states while retaining signal progress.
- Show configured minimum history for KV-cache sizing instead of controller-reported readiness in the resizing-policy table.
- Remove the configuration disclaimer from the resizing policy panel.
- Show memory sizing, latest KV block size and sources in a compact, wrapping strip above the resizing policy settings. Show it only for KV-cache targets or available KV-cache runs, without the target timestamp or separate latest-run label.
- Label the estimated-memory graph series "vLLM Estimated Usage".
- Remove the chart footer diagnostics, resolution text and zoom hints.
- Move graph legends below the plots and show the selected usage statistic beside each graph title, with memory values in GiB rather than GPU-share notation.
- Match the pod aggregation and average/peak controls with segmented buttons and labels above them.
- Replace floating graph tooltips with compact legend rows showing inspected values beside short labels. Default to the latest point in the selected range, marked with dots, a dashed guide and a labeled timestamp. Put recommendation age on one line without covering the plots or reserving empty readout blocks.
- Remove the occupied-KV-only memory graph line; retain the estimated KV + non-KV total alongside observed usage and applied/recommended settings. KV-cache occupancy remains separate.
- Show independent calculated compute and memory demand in the existing table's recommended cells, while keeping current values and GPU fraction targets unchanged.
- Plot historical applied settings and resource-specific calculated recommendations as step lines, with gaps for unknown values. Compute uses its recommended request; memory shows applied and recommended requests/limits, with whole-GPU capacity labeled separately.
- Remove routine aggregate coverage and historical ownership notices from telemetry warnings.
- Redesign the memory sizing panel around the latest run's outcome, key facts and severity-sorted issues. Overview rows only note KV-cache sizing and calculation problems.

### Added
- Overview shows which GPUs the controller tunes, against its GPU limit. It also lists containers skipped because of the GPU limit and marks them in the table. The container page explains when a container was skipped because of the GPU limit.
- Plot published allocation targets separately from calculated demand and applied settings. Preserve name-scoped history across pod and owner UID replacement, keep current-target validation separate, and convert memory using historical GPU capacity only.
- Plot "KV + non-KV memory, estimated" using the controller baseline and occupied KV bytes, with gaps when evidence is unavailable.
- Add a Statistic selector for usage graphs, including KV-cache occupancy, showing the average by default or the peak observed sample in the selected range without extra requests.
- Show published-target memory-sizing provenance separately from the latest controller calculation, issues and bytes-per-block source resolution.

### Fixed
- Keep the logout button right-aligned when viewing live container details.
- Show "Waiting for analysis" when ordinary GPU history is complete after a missing-recording-data skip, while keeping the last run's diagnosis visible.
- Explain controller GPU eligibility skips instead of showing "Unrecognized issue" for GPU limit and unknown eligibility reasons.
- Keep the container detail header card styled while gathering data, without showing allocation figures.
- Preserve historical vLLM estimated usage across KV-cache recalculation and runtime replacement when timestamp-matched controller evidence exists; leave unsupported intervals unknown.
- Connect graph lines across missing observations and timestamp buckets.
- Include deleted KubeAI Model pods and restarted runtimes in historical telemetry using KubeAI's generated Pod naming pattern.
- Include retained observed telemetry for removed replicas, retired container IDs and recreated same-name workloads using name matching, without claiming historical ownership or filling uncalibrated estimates.
- Use consistent analysis states across detail, explorer and overview, restore animated history and analysis waits, and keep latest-run notices visible beside retained targets.
- Preserve vLLM estimated usage history across controller restarts while retaining per-timestamp producer and runtime checks.
- Preserve observed usage peaks within display buckets. Average / Peak now changes usage curves, with coverage-weighted summaries, one-minute compute rates and unchanged historical settings.
- Deduplicate equivalent GPU scrape sources, keep recommendation history during allocation gaps, show calculation provenance and warn about gaps in optional usage metrics.
- Explain controller `above-one-gpu` and `no-usage` diagnostics instead of showing an unrecognized issue.
- Populate live KV-cache occupancy charts from vLLM telemetry, with cache-capacity-weighted averages, per-pod maxima and gaps for missing observations.
- Preserve each signal's percentile and headroom for KV-cache sizing. Suppress memory-byte history estimates that cannot establish KV-cache readiness.
- Reject conflicting controller producers and policies rather than combining their target values or diagnostics.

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

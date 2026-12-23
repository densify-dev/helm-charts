# Changelog

All notable changes to the Kubex Automation Engine Helm chart will be documented in this file.

---

## [Unreleased]

### Breaking
- **[Node allocatable capacity check disabled by default](./BREAKING.md#upgrading-to-1220-or-later-node-allocatable-capacity-check-disabled-by-default)**: `spec.safetyChecks.requireNodeAllocatable` now defaults to `false` on AutomationStrategy and ClusterAutomationStrategy resources, so a new strategy no longer filters request increases that exceed node allocatable capacity. Existing strategies keep the value they have, including the ones this chart creates.

### Added
- Optional `spec.failuresDuringMonitoring` on `RollbackPolicy` and `ClusterRollbackPolicy` sets how many failures a pod may show during the monitoring window before it stops counting as healthy. A failure is an OOMKilled termination or a crash of a container seen in `CrashLoopBackOff`. It defaults to `2`, which tolerates one failure; `1` fails a pod on its first.

### Changed
- Recommendations can list resources to leave `unset`, per container, next to the values they set. It is ranked like a value and is carried out as a removal in the resize plan: never in place, by replacing the pod where eviction is allowed, otherwise at the pod's next start. Only rollback writes it for now; a removal from any other policy is dropped as `automation-strategy-disabled`.
- `spec.scope.namespaceSelector` is now optional on `ClusterCompactionPolicy`. A policy without it applies to every namespace except protected ones. Upgrade the `kubex-crds` chart first; older CRDs reject a policy without the selector.
- Ephemeral-storage automation no longer needs `EPHEMERAL_STORAGE_AUTOMATION_ENABLED`, so you can remove it from your Helm values. A strategy that already allows storage changes starts making them after the upgrade, including evictions with `restartStrategy: Evict`. For those workloads, a rollback monitoring window that is open during the upgrade can end in a rollback.
- A vLLM container under KV cache sizing is analyzed again when it starts, as after a resize, instead of waiting out `analysis.interval`. A new replica's start counts too, once. While it's younger than 15 minutes, or than the interval when that's shorter, an occupancy-sized container is then analyzed at each 5-minute record. It waits for its own cache config even when another container in the pod has reported, and its KV cache records count even when another container waits for GPU records. When Prometheus dates a record ahead of the controller's clock, the controller tries again one record from now. A new cache size that preempts gets its next step about one record after the preemption shows, rather than up to one interval later. A restart adds about four analyses.

### Fixed
- Rollback monitoring now starts for a workload whose recommendation is only partly applied. A pod counts as running the recommendation once it has every value it is going to get and at least one of them. Values that are never applied are no longer waited for: a direction the strategy turns off (such as `setFromUnspecified` for CPU limits, off by default), a change below the minimum change, a skipped container, a resource HPA or VPA manages, or a value a LimitRange rejects. Before, such a workload never got rollback state, so a failure after the resize was not rolled back. The healthy-pod count during monitoring uses the same rule.
- A resource quota scoped with `scopeSelector` to `BestEffort`, `NotBestEffort`, `Terminating` or `NotTerminating` pods is now applied to the pods it covers by the quota checks. Before, only the `scopes` form and `PriorityClass` selectors were. A quota with several scopes now covers a pod only when all of them match, and the `Terminating` scopes follow the pod's `activeDeadlineSeconds`, as in Kubernetes; before, one matching scope was enough and they followed pod deletion. The `CrossNamespacePodAffinity` scope and `PriorityClass` in `scopes` are now recognised; before, such a quota was skipped. Pods are classed as BestEffort the way Kubernetes does: only positive CPU and memory values count.
- `RollbackTargetBlocked` is now also reported while a rollback waits for a pod that is not Ready and whose remaining rollback values admission would block. Before, the owner waited in `rollingBack` without an event.
- A rollback that starts from a manifest with two LimitRanges giving different defaults for the same resource reports it with a `RollbackSourceAmbiguous` warning event.
- A rollback of a StrimziPodSet whose pod manifests set a request or limit differently no longer gives every pod the first manifest's value. That value is left as it is and reported with a `RollbackSourceAmbiguous` warning event.
- With `rollbackTarget: lastSuccessful`, a workload's first recommendation that fails is now rolled back to the workload's manifest. Until a monitoring window has succeeded, the manifest is the last successful state. Before, that state was taken from the pod the recommendation had just been applied to, so the rollback restored the failing values and the pod kept them. A workload already being monitored when it is upgraded keeps the state it has until its next successful window.
- A rollback now takes away a CPU, memory or ephemeral storage request or limit that automation added and the rollback source never set. The rollback recommendation lists those resources under `unset`. While it is on the owner, lower-priority policies don't set them, a new pod is admitted without them, and during the rollback a running pod that has one is recreated. Before, the value stayed on the pod and was set again on every new pod, and a workload whose manifest sets no resources went to `failedPermanent` with `rollbackRecommendationUnavailable`. A removal the API server would reject (a LimitRange or resource quota requires the value) is left out and reported with `RollbackTargetBlocked`. See [Rollback Backoff](./docs/Rollback-Backoff.md).
- A rollback to the manifest now restores a request the manifest leaves out to the limit it sets for the same resource, and resources set by a LimitRange container default to that default, as the API server does for a new pod. Before, they kept the value automation gave them.
- Rollback monitoring no longer counts a pod as healthy just because it is Running and Ready when the window ends after it failed earlier in it. OOMKilled terminations dated inside the window, including a container's previous termination, and crashes seen while a container is in `CrashLoopBackOff` are counted per pod and fail the pod at `spec.failuresDuringMonitoring`; a pod still crash-looping when the window ends fails regardless. The failures are recorded on the owner for the monitoring attempt, and the adoption threshold still decides the rollback.
- With KV cache sizing off, vLLM containers are skipped with `vllm-kv-sizing` again, as before 1.21.1, and any target they have is withdrawn, even when a query fails, the pod is pending or a rollout replaces a container with vLLM under the same name. Admission, the copy of recommendations onto running pods and resizes all leave such a target out of vLLM pods, also when the policy is gone or can't be read, as when a workload scaled to zero scales back up. 1.21.1 sized them from GPU memory bytes, which follow the memory vLLM reserves at start rather than what it needs, so in `Apply` mode each run shrank the pod until vLLM failed to start for lack of KV cache memory. The skip message says to enable KV-cache sizing to automate their GPU allocation, and links the new [vLLM KV-cache sizing](./docs/vllm-kv-cache-sizing.md) guide.
- A vLLM cache that preempts is now sized for all its blocks plus headroom, instead of having its target withdrawn, so a downsize that preempts is raised again on the next run. Preemptions count over the last two analysis intervals plus 10 minutes rather than the whole window, so a late or missed run doesn't lose them. A run that sees preemptions can raise the same engine's target but can't lower it, even if the largest cache that preempted rolls first. A cache that preempted still has its target withdrawn when it can't be sized, as when the larger target is above one GPU or a series is missing, but not while a larger recovery target rolls out beside the replicas that preempted, which are sized for their blocks again instead. After upgrading, a target withdrawn for a preemption older than the new window can be published again from occupancy, so in `Apply` mode a cache that preempts again gets its larger target on the next run. Where `analysis.window` is shorter than two intervals the window grows, so an older preemption counts again on the first run.
- A vLLM cache that preempts is now sized for all its blocks plus headroom, instead of having its target withdrawn, so a downsize that preempts is raised again on the next run. Preemptions count over the last two analysis intervals plus 10 minutes rather than the whole window, so a late or missed run doesn't lose them. A cache that preempted still has its target withdrawn when it can't be sized, as when the larger target is above one GPU or a series is missing, but not while a larger recovery target rolls out beside the replicas that preempted, which are sized for their blocks again instead. After upgrading, a target withdrawn for a preemption older than the new window can be published again from occupancy, so in `Apply` mode a cache that preempts again gets its larger target on the next run. Where `analysis.window` is shorter than two intervals the window grows, so an older preemption counts again on the first run.
- A resize no longer restarts a vLLM cache's history. KV cache demand is read in blocks across the cache sizes the engine ran at, and the history counts each 5 minutes once at any size, from the `kubex:vllm_kv_cache_coverage` records of `kubex-autotuner` 1.0.3. Those start when that chart is installed: until they hold `minimumHistory`, and without them, the history stays per cache size. The demand across sizes needs no chart change. After an engine change, history starts on the first run that sees only the new engine, so the old engine's demand during the rollout doesn't count. Sizing leaves out records with out-of-range timestamps, cache usage below 0% or above 100%, or non-finite visible GPU memory. A cache size younger than `minimumHistory` can grow but isn't sized below the cache it runs with. If its first record has usage but no preemption series yet, a resize waits with `short-history` and a preemption recovery keeps its target, even with coverage records.
- A vLLM workload whose pods were all just replaced, such as a single-replica KubeAI Model whose pod was recreated, no longer waits a full `interval` for its next KV cache sizing. Until the new pods' first cache config record lands, the run skips with `short-history`, or `no-usage` once the old pod's record is older than 15 minutes (`rules-missing` when no other vLLM workload is recording), even though the history is long. Nothing scheduled an earlier run, so a RecommendOnly recommendation stayed gone for an hour. Sizing now tries again after the next 5-minute record, while the newest running container is under an hour old, also when the new pods' metrics are scraped before that record lands. A new workload with no history still waits for its history. A replica whose engine can't be identified, such as one loading a ConfigMap the controller can't read, keeps the interval.
- On KAI, a vLLM container sized from KV cache occupancy gets its GPU fraction from memory alone. Under load, its compute share read a whole GPU or more, since time-slicing doesn't partition compute, so a busy engine was skipped with `above-one-gpu` and got no target, even when its cache needed a larger one. The compute demand is still reported, and without KAI compute still counts. An existing target that compute set above the memory need moves down to it once the drop reaches `minimumChangePercent`; review such workloads in `RecommendOnly` first. Since the fraction no longer covers compute, KAI can now place busy engines with small caches on the same GPU, where they share its compute.
- In `Apply` mode, a container with no previous target, as after the policy was in `RecommendOnly`, which clears it, takes the GPU fraction its pods already run as the target when the new one is within `minimumChangePercent` of it. Its pods are no longer restarted for a step such as 0.30 to 0.31 GPU. A larger change, a vLLM fraction under what its KV cache needs, or pods not started in the current sharing mode, read from each pod, still replaces it.

---

## [1.21.2] - 2026-12-16

### Added
- Set `priorityClassName` to assign an existing Kubernetes PriorityClass to the engine pod. Leave it unset to keep the cluster's default priority.

### Changed
- Autotuner recommendation annotations now use `gpu-license-limit-reached` and `gpu-eligibility-unknown` to match other skip reasons. Update filters that match `GPU_LICENSE_LIMIT_REACHED` or `GPU_ELIGIBILITY_UNKNOWN`.

### Fixed
- Umbrella charts can now use the engine's vLLM permissions for pod logs and exec without overriding explicit `false` settings. Both permissions remain off by default in standalone installs.
- The controller is built with Go 1.27.5 and an updated `golang.org/x/net` dependency that fix published high-severity CVEs in the standard library and HTTP stack.
- The cleanup image uses Alpine 3.25 to pick up the BusyBox fix for CVE-2026-38754 on ARM64 as well as AMD64.

---

## [Unreleased]

### Added
- Support OpenShift DeploymentConfigs as opt-in workload targets for automation policies, including Pod ownership through ReplicationControllers.

## [1.21.1] - 2026-12-14

### Fixed
- With KV cache sizing off, vLLM containers are sized from compute utilization and GPU memory bytes like any other container, instead of being skipped with `vllm-kv-sizing`. In `Apply` mode, policies with `kvCacheSizing.enabled: false`, set or left at the default, start resizing their vLLM workloads after the upgrade. Use `RecommendOnly` or narrow the policy's scope first to review the targets.

## [1.21.0] - 2026-12-11

### Breaking
- **[Time-slicing-only KAI compute mode](./BREAKING.md#upgrading-to-1210-or-later-time-slicing-only-kai-compute-mode)**: Migrate `spec.kai.gpuComputeMode: sm-sharing` on AutomationStrategy and ClusterAutomationStrategy resources before upgrading. Only `time-slicing` remains accepted.

### Added
- LocalProactivePolicy GPU autotuning derives GPU request and limit recommendations from workload metrics (must be used with [Kubex Autotuner](https://autotuner.kubex.ai)).
- vLLM GPU memory sizing uses KV cache occupancy, model requirements and configurable headroom (must be used with [Kubex Autotuner](https://autotuner.kubex.ai)).
- A shared allowance of eight physical GPUs per cluster across all LocalProactivePolicies.
- Optional `rbac.vllm.podLogs` and `rbac.vllm.podExec` grants support KV cache discovery. Both default to disabled.

### Fixed
- Pod admission and in-place resize check current LimitRanges against final, strategy-bounded values, including request/limit ratios and pod totals. A `LimitRangeFiltered` Warning event identifies raw recommendations that violate namespace constraints.

### Security
- Update `github.com/moby/spdystream` from v0.5.0 to v0.5.1 to fix CVE-2026-35469.

---

## [1.20.0] - 2026-12-02

### Breaking
- **[Explicit GPU request/limit pairs and permissions](./BREAKING.md#upgrading-to-1200-or-later-explicit-gpu-requestlimit-pairs-and-permissions)**: GPU requests and limits now require independent opt-in and a complete effective selected pair per container. Migrate request-only static targets and strategy permissions, including legacy Helm `gpu.request` / `gpu.requests` settings, See the migration guide linked above.
- **[GPU/KAI contract removal](./BREAKING.md#upgrading-to-1200-or-later-gpukai-contract-removal)**: GPU/KAI configuration no longer requires an experimental acknowledgement. Remove `spec.experimental` from resources and `experimental.gpuKaiContract` from Helm values; explicit GPU action enablement is still required.

### Added
- Built-in self-automation for the engine: an engine-only strategy and proactive policy that can raise the `kubex-automation-engine` Deployment's CPU and memory limits, bounded by `selfAutomation.cpuLimitCeiling` (default `4`) and `selfAutomation.memoryLimitCeiling` (default `32Gi`). Set `selfAutomation.enabled` to `false` to turn it off. See [Advanced Configuration](./docs/Advanced-Configuration.md).
- KAI NvFractions mode selection through `kai.gpuSharingMode`, with separate static GPU request and limit targets and fixed-buffer vLLM tuning against guaranteed memory. GPU limit automation defaults to disabled; HAMi-core remains the API default. Requires eviction-based resize. Before using NvFractions examples, follow [GPU Sharing with KAI](./docs/GPU-Sharing-with-KAI.md) for the pinned KAI `v0.19.1` installation, prerequisites, and readiness checks.

### Changed
- The default protected namespace patterns now include `vmware-system-*`, so VMware system namespaces are not automated.
- Proactive GPU targets now read `gpu.recommendedGpuRequest`. Update local recommendation files that use legacy `gpuOverallOptimal`; there is no legacy fallback.
- NvFractions resizes always write `gpu-fraction.limit`, including fixed allocations where request equals limit. Existing matching Pods with an omitted limit are not evicted solely to add the annotation.
- GPU automation now requires explicit selected request and limit targets per container, with no omitted-target fallback to the other member, live Pod, or workload template. Native NVIDIA and KAI HAMi-core require equal logical targets; NvFractions allows separate values satisfying `0 < request <= limit < 1`. After bounds, each changing member must be enabled or the entire GPU pair is blocked. Unchanged members must remain explicit but need no direction enabled; unrelated CPU and memory changes can still proceed. Static policy admission remains backend-neutral, but each container entry with `requests.gpu` must specify `limits.gpu` in the same entry; another entry or policy cannot supply the required limit. Proactive and GPU reactive recommendations emit equal explicit pairs. GPU request and limit actions are independently disabled by default. Legacy Helm `policy.policies` now renders explicit GPU limit permissions and bounds through `gpu.limits` or its `gpu.limit` alias, alongside `gpu.requests` / `gpu.request`. Omitted limits remain disabled.
- The container LimitRange filter now also applies when a pod is created and to in-place resizes, and the resource quota pre-check counts quotas set on the plain `cpu`, `memory` and `ephemeral-storage` keys.
- The gateway sidecar now reads its Kubex credentials from files mounted from the gateway Secret, not from environment variables. No container in the chart receives a Secret value through `secretKeyRef` any more, so the chart meets DISA Kubernetes STIG rule V-242415. The Secret name and its `username`, `epassword` and `DENSIFY_BASE_URL` keys are unchanged, so no values change on upgrade. The `url` key is no longer created or read. See [External Credential Secret](./docs/Configuration-Reference.md#external-credential-secret).

### Fixed
- Rollback no longer evicts the same pods over and over when a filter or strategy setting (VPA, HPA, a disabled resize direction, the minimum change threshold, `skip-containers`) holds part of the rollback target back: while a workload is rolling back, its saved rollback values are applied without those checks. See [Rollback Backoff](./docs/Rollback-Backoff.md).
- Each rollback turn now recreates at most `spec.maxRecreationsPerPod` pods per live pod (new `RollbackPolicy` and `ClusterRollbackPolicy` field, default `2`), then emits a `RollbackRecreationLimitReached` warning event and moves to backoff. See [Rollback Backoff](./docs/Rollback-Backoff.md).

---

## [1.19.0] - 2026-11-26

### Added
- The controller exposes `kubex_automation_controller_build_info`, and the gateway sidecar exposes `kubex_automation_gateway_build_info` on a new `gateway-metrics` port set by `gateway.metricsPort` (default `8182`). Both report the component's version and Git commit. The metrics Service and the optional ServiceMonitor include the gateway port. See [Build Information Metrics](./docs/Configuration-Reference.md#build-information-metrics).
- The controller exposes `kubex_pod_owner{namespace, pod, owner_kind, owner_name}`, which maps each pod to its owning workload (looking through ReplicaSet, Job and ReplicationController parents). Only the elected leader emits it. Set `metrics.podOwnerEnabled` to `false` to turn it off. The controller role gains `list` and `watch` on `replicationcontrollers`, and the ServiceMonitor sets `honorLabels: true` on the controller endpoint. See [Pod Ownership Metric](./docs/Configuration-Reference.md#pod-ownership-metric).

### Changed
- The gateway sidecar image is now `densify/automation-gateway:1.11`, which serves the gateway build information metric.

### Fixed
- Setting `spec.automationEnabled` to `false` in the global configuration now also stops rightsizing at pod admission, not only new automation by the controller. No restart is needed, and changes already applied are not reverted.
- Automation reasons reported to Kubex are now cleared when a workload is deleted or its recommendations are removed, so stale reasons no longer remain.
- `webhook.port` now sets the port the controller's webhook server binds to. Before, the server always listened on `9443`, so any other value left the `webhook` container port and Service pointing at a port nothing served.

---

## [1.18.0] - 2026-11-06

### Breaking
- **[Rollback recovery may bypass PodDisruptionBudgets](./BREAKING.md#upgrading-to-1180-or-later-rollback-recovery-may-bypass-poddisruptionbudgets)**: when a resize fails and a rollback policy restores the previous resources, pods still running the failed resize are recreated one at a time. If a PodDisruptionBudget would block that eviction and leave the workload stuck on the failed resize, the pod is deleted gracefully so the rollback can finish. This applies only to rollback recovery; normal automation still respects PodDisruptionBudgets. See [Rollback Policies](./docs/Rollback-Policies.md#rollback-recovery-behavior-breaking-change).

### Added
- `ObjectPatch` and `ClusterObjectPatch` can patch HorizontalPodAutoscalers, PodDisruptionBudgets and OpenShift ClusterAutoscalers, as well as Karpenter NodePools. Each permission can be turned off under `rbac.objectPatches`.

### Changed
- In-place resizes that don't restart a container are no longer blocked by `respectWorkloadMaxUnavailable`.

### Fixed
- A rollback now completes only after every replica of the workload is running the rollback target.

---

## [1.17.0] - 2026-10-28

### Added
- `minEphemeralStorageChangePercent` (default `10`) on `AutomationStrategy` and `ClusterAutomationStrategy` skips ephemeral-storage changes below that percentage.
- Policy scope (the containers each policy covers) is now reported to Kubex.

### Fixed
- Pods are no longer left in "Pending Restart" or evicted over negligible ephemeral-storage differences.
- A policy's status no longer changes when a recommendation can't be built.
- Fixed bug where `pause-until` wouldn't be consistently honored.

---

## [1.16.1] - 2026-10-22

### Changed
- The gateway image is updated from 1.7 to 1.9.

### Fixed
- Pod admission no longer applies automation changes before the global configuration is ready.

### Security
- The gateway 1.9 image is built with Go 1.27.3 and updated `golang.org/x/net` and `klauspost/compress` dependencies that fix published CVEs.

---

## [1.16.0] - 2026-10-22

### Added
- Ephemeral-storage right-sizing automation for container requests and limits. It is off by default. See [Proactive Policies](./docs/Proactive-Policies.md#ephemeral-storage) for more details.

### Changed
- The dry-run webhook probe Pod now runs with secure default security contexts that satisfy restricted pod security settings; see the configuration reference for the new values.

### Fixed
- A resize that leaves a workload crash-looping can now be rolled back. Rollback restore no longer waits on readiness and max-unavailable checks for pods that are already unavailable, so a single-replica workload stuck in CrashLoopBackOff recovers instead of staying blocked.
- Proposals for managed resources can now change proposal IDs without being blocked by the reconciler.

### Security
- The controller is built with Go 1.27.3 to pick up updated certificate distrust handling.

## [1.15.2] - 2026-10-09

### Fixed
- Values schema now accepts `null` for CPU resource limits, preserving the option to explicitly disable CPU limits for the controller and gateway.

## [1.15.1] - 2026-10-08

### Changed
- CPU limits are no longer set by default on the controller, gateway, and compaction components, so they are no longer CPU-throttled. Memory limits and CPU requests are unchanged.
- The pre-delete cleanup job's resources are now configurable through `cleanup.resources`.

---

## [1.15.0] - 2026-10-08

### Added
- Multi-policy container rightsizing: multiple policies of the same kind can now manage different containers of the same workload. Opt in with `globalConfiguration.multiPolicyContainerRightsizingEnabled`, and use the new `scope.containers` field to target specific containers.
- Mutation logs now include the workload's current replica count.

### Changed
- Resize safety checks are stricter when several strategies apply to the same pod, and resizes are blocked when no common resize method is available.

---

## [1.14.0] - 2026-09-23

### Added
- ObjectPatch and ClusterObjectPatch support selector-aware JSON Patch operations (`add`, `remove`, `replace`) alongside JSON Merge Patch, letting a single patch target specific array elements (for example, a named container) using a CEL selector.
- Multiple ObjectPatch/ClusterObjectPatch resources can now target the same object when their claims don't conflict (for example, different array elements), instead of only the oldest claim being allowed.
- GlobalConfiguration `proposalSyncInterval` defaults to `1m` (reduced from the previous fixed `5m` interval).

### Fixed
- Deleting a policy or proposal-managed resource no longer skips cleanup of owned recommendations and inherited annotations when the target has no matching namespaces, has an empty scope, or fails readiness/deletion checks.
- Proposal sync now waits until GlobalConfiguration is ready before running, avoiding sync attempts before global settings are available.

---

## [1.13.2] - 2026-09-16

### Fixed
- Rollback applies specific container resources instead of aggregation and applying to all containers.

---

## [1.13.1] - 2026-09-15

### Fixed
- Reduced memory usage from ClusterCompactionPolicy controllers.

---

## [1.13.0] - 2026-09-14

### Added
- Controller can now target Karpenter `NodePool` resources.
- `ObjectPatch` and `ClusterObjectPatch` automatically repair drift with configurable retry limits, exponential backoff between repairs, and a stabilization window.

### Changed
- The target observation interval for `ObjectPatch` and `ClusterObjectPatch` is now configurable.

---

## [1.12.0] - 2026-09-10

### Added
- Managed custom resources (automation strategies, policies, and proposals) now report readiness and reconciliation outcomes directly on the resource.

### Changed
- Proposal sync to the Kubex SaaS is now enabled by default.
- Automation state reporting to the Kubex SaaS is now always enabled, instead of requiring a manual opt-in setting.

### Fixed
- Reported resource values after a resize no longer fall back to a stale or missing pod snapshot; they now reflect the last known-good state.
- Bundled gateway image updated to 1.7, resolving all CVEs reported against 1.4/1.6 (including a critical `golang.org/x/crypto` authentication bypass and an `echo` vulnerability not addressed by the earlier 1.6 update).

---

## [1.11.2] - 2026-08-27

### Changed
- Proposal synchronization now handles every supported `rightsizing.kubex.ai/v1alpha1` custom resource, including `ObjectPatch` and `ClusterObjectPatch` resources and both namespaced and cluster-scoped objects.
- Compaction scheduler and descheduler support objects are enabled by default, so `ClusterCompactionPolicy` setup no longer needs extra Helm values.

---

## [1.11.1] - 2026-08-26

### Fixed
- KAI vLLM GPU memory tuning now accounts for HAMi's visible GPU memory instead of the raw device total, avoiding an incorrect double application of the GPU fraction on HAMi-backed clusters.
- vLLM GPU memory tuning is now applied correctly in mixed resize plans and when the selected GPU recommendation is already applied (no-op resizes).

---

## [1.11.0] - 2026-08-19

### Added
- `ContainerArgsPolicy` for managing named container arguments during admission and pod replacement, with support for add, update, and remove operations to support GPU vLLM tuning.
- Policy snapshots now include all supported `rightsizing.kubex.ai` custom resources, including GPU, compaction, object patch, and container argument policies.
- Cluster names can be sourced from a ConfigMap or Secret instead of being specified directly in chart values, supporting installations from `kubex-automation-stack`.

### Changed
- Policy evaluation now includes `PodAffinityPolicy` resources.
- Compaction scheduler and descheduler components are enabled by default for compaction policy support.
- Pre-delete cleanup now removes finalizers from every supported `rightsizing.kubex.ai` custom resource.

---

## [1.10.0] - 2026-08-11

### Added
- ObjectPatch and ClusterObjectPatch resources for applying controlled JSON merge patches to Kubernetes objects.
- Cluster compaction policies for bin-packing workloads with Kubex-managed or external schedulers, per-policy descheduler settings, and eviction-loop suppression.

### Changed
- Resource and workload handling now preserves more Kubernetes state across resize, rollback, and controller-managed reconciliation paths.
- Updated the KAI GPU-sharing guide for KAI v0.17.0 and optional HAMi-core 1.1.0 integration.

### Fixed
- In-place resize rollback monitoring now records the refreshed post-resize Pod state.
- Compaction eviction convergence now reacts when replacement Pods are assigned to nodes.

---

## [1.9.1] - 2026-08-06

### Fixed
- Rollback no longer gets stuck indefinitely when there's nothing to roll back to; it now stops with a clear error instead of looping forever.
- Rollback now correctly restores the last known-good configuration, instead of reapplying the broken one that triggered it.
- Fixed a safety check that could permanently block recovery for single-replica workloads.
- A resize that triggered a rollback can no longer be immediately reapplied by another policy while the workload is recovering.
- Improved reliability of rollback handling for workloads with deleted or missing owners.

---

## [1.9.0] - 2026-07-28

### Breaking
- **[GPU policies renamed](https://github.com/densify-dev/helm-charts/blob/master/charts/kubex-automation-engine/BREAKING.md#upgrading-from-versions-earlier-than-190-to-the-latest-release-gpu-reactive-policy-rename)**: When upgrading from a version earlier than 1.9.0 directly to the latest release, `GpuRebalancingPolicy` and `ClusterGpuRebalancingPolicy` must be recreated as `GpuReactivePolicy` and `ClusterGpuReactivePolicy`. Kubernetes doesn't support renaming a CRD in place; complete the linked migration steps before upgrading.

### Added
- The pod rightsizing webhook can now optionally run at the beginning and end of admission, so it works correctly alongside the KAI GPU-sharing scheduler's own webhook. This is off by default and only needed if you're running other resource-mutating webhooks alongside Kubex.
- Pods now get a `rightsizing.kubex.ai/automation-constraints` annotation explaining why a recommendation couldn't be fully applied (for example, a resource being managed by an HPA, or automation being disabled), including which containers and resources were affected.

### Changed
- The default timeout for requests to the Kubex API increased from 30 seconds to 60 seconds.

---

## [1.8.0] - 2026-07-22

### Breaking
- **[GPU enablement defaults and experimental contract](https://github.com/densify-dev/helm-charts/blob/master/charts/kubex-automation-engine/BREAKING.md#upgrading-from-versions-earlier-than-180-to-the-latest-release-gpu-enablement-defaults-and-experimental-contract)**: GPU request actions now default to disabled. `spec.enablement.gpu.requests.downsize`, `.upsize`, and `.setFromUnspecified` changed from `true` to `false`. The GPU/KAI experimental contract changed to `v1alpha1-2026-07`; the previous contract is no longer accepted. Affects `AutomationStrategy`, `ClusterAutomationStrategy`, `GpuRebalancingPolicy`, `ClusterGpuRebalancingPolicy`, and `GpuConsolidationPolicy`.
  - When upgrading from a version earlier than 1.8.0 directly to the latest release, update `spec.experimental.gpuKaiContract` from `v1alpha1-2026-04` to `v1alpha1-2026-07` in every affected resource.
  - For `AutomationStrategy`/`ClusterAutomationStrategy`, explicitly set each desired GPU action under `spec.enablement.gpu.requests` to `true` if you rely on GPU request resizing. GPU policy kinds only need the contract update.
  - Reapply affected resources after making these changes.

### Added
- Rollback monitoring now reopens automatically when a newer replacement pod appears carrying the same recommendation and matching resources, so a pod recreated by eviction, in-place resize, or a manual restart resumes being tracked instead of starting a brand-new monitoring turn.
- `RollbackPolicy`/`ClusterRollbackPolicy` gain `spec.enableMonitoringReopen` (default `true`) to opt out of this reopen behavior for a given policy.
- Manifest-level resource sizing is now reported to the Kubex backend, giving visibility into a workload's declared (manifest) resources alongside its live/adopted values.

---

## [1.7.0] - 2026-07-14

### Added
- Secondary/DR cluster mode for recommendation consumption from a primary cluster.

---

## [1.6.0] - 2026-07-06

### Added
- KubeAI `Model` workload support for automated rightsizing and rollback tracking.
- GPU-sharing tuning controls for KAI-based automation strategies.
- Container-level skip controls for rightsizing, so specific containers can be excluded without blocking resize actions for the rest of the pod.

### Changed
- Default policy evaluation now includes KubeAI `Model` workloads when `workloadTypes` is not set.
- VPA-aware resize handling is more consistent across live workloads.

### Fixed
- Helm uninstall reliability for charts using rightsizing resources.
- GPU rightsizing and validation stability.
- In-place resized pods now retain the pod-rightsizing-info annotation so live pod state stays observable.

---

## [1.5.0] - 2026-06-23

### Added
- KubeAI `Model` workload support, including owner-scoped recommendation and rollback state handling.
- KAI/vLLM tuning controls for GPU-sharing automation strategies.

### Changed
- Default policy workload scope now includes KubeAI `Model` objects when `workloadTypes` is omitted.
- Rollback monitoring now enforces adoption-threshold behavior more consistently.
- Agentic Proposal sync remains opt-in through `GlobalConfiguration` and is disabled by default.

### Fixed
- Helm uninstall reliability by aligning the pre-delete cleanup hook permissions with the rightsizing resources it patches.

---

## [1.4.0] - 2026-06-11

### Added
- Initial formal release of the integration with the KAI scheduler for rightsizing fractional GPUs

### Changed
- KAI documentation, examples, and release notes were updated for the `v1.4.0` release

---

## [1.3.1] - 2026-06-09

### Changed
- Default policy evaluation now gives `RollbackPolicy` and `ClusterRollbackPolicy` the highest precedence.

---

## [1.3.0] - 2026-06-04

### Added
- Introduced Rollback automation so clusters can now use the rollback state machine in live environments.

### Changed
- Rollback owner/runtime handling and e2e fixtures were updated to support the new rollback flow.

### Fixed
- Live rollback e2e instability caused by synthetic state seeding.

---

## [1.2.0] - 2026-06-02

### Added
- Webhook/client behavior improvements that make policy admission and reconciliation more resilient.

### Changed
- Webhook reconciliation now uses informers/client behavior tuned for more reliable event handling.
- GPU-related e2e and policy behavior was refined for stability and consistency.
- Chart/docs content was updated to reflect the current release flow and user-facing guidance.

### Fixed
- Webhook error handling paths that could surface avoidable failures.
- Miscellaneous release-blocking regressions from the beta cycle.

---

## [1.1.0] - 2026-05-26

### Added
- PodAffinityPolicy automation for supported workload types, including preferred node placement rules
- StrimziPodSet workload support for automating Strimzi-managed Kafka pods
- Prometheus scraping support for controller metrics with a chart-managed metrics service and optional ServiceMonitor
- Added experimental support for GPU sharing using the KAI scheduler

### Changed
- GPU proactive policies can use `gpuOverallOptimal` recommendations from KAI for overall GPU optimization
- Resize summaries now show when recommendations were clamped to configured resource bounds

---

## [1.0.0] - 2026-05-07

### Changed
- No customer-facing changes in this release.

---

## [0.4.0] - 2026-05-05

### Added
- Namespace-level pause controls using the `rightsizing.kubex.ai/pause-until` annotation so automation can be paused across an entire namespace without annotating each pod individually

## [0.3.0] - 2026-05-01

### Added
- Time-based automation scheduling with configurable windows including all-day support, overnight windows, and 24:00 explicit end time
- Policy snapshot uploads to Kubex gateway via automation-gateway with configurable intervals

### Changed
- VPA resizing now requires active VPA recommendation conditions before allowing resize plans to prevent premature operations

### Fixed
- Stale owner recommendation cleanup flow for missing automation strategies
- Overlapping exclusion window handling by jumping to the latest end time
- Startup policy rescan now triggers automatically after readiness opens

---

## [0.2.1] - 2026-04-01

### Added
- Configurable webhook probe pod settings via GlobalConfiguration including image selection
- ImagePullSecrets and securityContext support for enhanced security configuration
- GlobalConfiguration singleton enforcement via validating webhook to prevent multiple instances

### Fixed
- Case-insensitive HPA kind detection to match HPA targets regardless of casing
- Guaranteed QoS resize plan calculation to correctly normalize requests and limits

---

## [0.2.0] - 2026-03-01

### Added
- Guaranteed QoS support with `retainGuaranteedQOS` flag to enforce requests==limits constraint

### Fixed
- Webhook retry handling to properly manage too-many-requests scenarios
- Resize method preservation in retry scenarios to maintain consistency across retries
- Workload-to-policy namespace matching to ensure correct policy application

---

## [0.1.3] - 2026-02-01

### Added
- Per-container enablement bounds to set different resource floor and ceiling limits for individual containers within a pod

### Fixed
- Webhook validation for inherited automation strategy bounds to ensure proper constraint enforcement

---

## [0.1.2] - 2026-01-15

### Added
- Webhook validation for policy automation strategy references to ensure referential integrity
- Protection against deleting automation strategies that are actively referenced by policies

### Fixed
- ENABLE_WEBHOOKS flag parsing to correctly interpret as boolean value

---

## [0.1.1] - 2026-01-01

### Changed
- Rebranded from previous name to Kubex

### Fixed
- Workload-to-policy namespace matching to ensure policies are applied to correct workloads

---

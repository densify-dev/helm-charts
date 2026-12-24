# Automation Strategies

`AutomationStrategy` defines how resizing is allowed to happen within a namespace.

Use it when a team owns its own namespace and should manage resize behavior locally.

For the cluster-scoped variant, see [Cluster Automation Strategies](./Cluster-Automation-Strategies.md).

## Built-in engine self-automation

The Helm chart creates a namespaced `AutomationStrategy` for the `kubex-automation-engine` Deployment by default. It allows CPU and memory limit upsizing while leaving `setFromUnspecified: false` for both limit types, so only existing limits are increased. CPU limits are capped at `4` and memory limits at `32Gi` by default, and pod eviction is disabled. Resizing is therefore non-disruptive: if in-place resizing cannot apply the change, the policy does not evict the pod as a fallback. The ceilings are safety boundaries for runaway resource growth. Customers needing higher limits can override `selfAutomation.cpuLimitCeiling` and `selfAutomation.memoryLimitCeiling`.

The matching namespaced `ProactivePolicy` selects only this chart release’s Deployment and applies to all of its containers. It has weight `1000` so its memory-limit decisions take precedence over default-weight customer policies instead of being resolved by the alphabetical policy-name tie-breaker; a customer policy with a higher weight can still override it. The strategy is intentionally designed for self-automation of the engine and is not recommended for other workloads because its restricted enablement may prevent their full automation behavior. Set `selfAutomation.enabled: false` when managing the engine resources externally; the chart intentionally keeps its pause annotations in that mode so unrelated broad policies cannot resize or evict the engine. An external policy that is intended to automate the engine must explicitly disable the pause safety check and avoid competing policies whose safety checks re-enable it. The ceiling and resource names can be changed through the chart’s `selfAutomation` values.

Automation strategies control:

- which CPU, memory, and ephemeral-storage changes are allowed
- whether in-place resize is permitted
- whether eviction fallback is permitted
- which safety checks run before actions are executed

## Scope Mapping

- `ProactivePolicy` and `StaticPolicy` reference a namespaced `AutomationStrategy` in the same namespace.
- `ClusterProactivePolicy` and `ClusterStaticPolicy` reference a `ClusterAutomationStrategy`; those cluster-scoped relationships are documented in [Cluster Automation Strategies](./Cluster-Automation-Strategies.md).

## Field Reference

This page covers the configurable `spec` fields for namespaced `AutomationStrategy`. The cluster-scoped `ClusterAutomationStrategy` uses the same `spec` structure and defaults, but is documented separately in [Cluster Automation Strategies](./Cluster-Automation-Strategies.md).

Usage-level `floor` and `ceiling` values apply to all containers by default. Add `containers.<name>` under the same requests or limits block when a multi-container pod needs different bounds for specific containers.

| Field | Default | Description |
| --- | --- | --- |
| `spec.enablement` | `{}` | Parent object for enablement rules. |
| `spec.enablement.overrideScheduler` | `none` | Selects GPU mutation mode for GPU actions. Valid values: `none`, `kai`. |
| `spec.enablement.cpu.requests.downsize` | `true` | Allows reducing CPU requests. |
| `spec.enablement.cpu.requests.upsize` | `true` | Allows increasing CPU requests. |
| `spec.enablement.cpu.requests.setFromUnspecified` | `true` | Allows setting CPU requests when currently unset. |
| `spec.enablement.cpu.requests.floor` | none | Minimum CPU request target. |
| `spec.enablement.cpu.requests.ceiling` | none | Maximum CPU request target. |
| `spec.enablement.cpu.requests.containers.<name>.floor` | none | Container-specific CPU request minimum that overrides the usage-level floor for that container only. |
| `spec.enablement.cpu.requests.containers.<name>.ceiling` | none | Container-specific CPU request maximum that overrides the usage-level ceiling for that container only. |
| `spec.enablement.cpu.limits.downsize` | `true` | Allows reducing CPU limits. |
| `spec.enablement.cpu.limits.upsize` | `true` | Allows increasing CPU limits. |
| `spec.enablement.cpu.limits.setFromUnspecified` | `false` | Allows setting CPU limits when currently unset. |
| `spec.enablement.cpu.limits.floor` | none | Minimum CPU limit target. |
| `spec.enablement.cpu.limits.ceiling` | none | Maximum CPU limit target. |
| `spec.enablement.cpu.limits.containers.<name>.floor` | none | Container-specific CPU limit minimum that overrides the usage-level floor for that container only. |
| `spec.enablement.cpu.limits.containers.<name>.ceiling` | none | Container-specific CPU limit maximum that overrides the usage-level ceiling for that container only. |
| `spec.enablement.memory.requests.downsize` | `true` | Allows reducing memory requests. |
| `spec.enablement.memory.requests.upsize` | `true` | Allows increasing memory requests. |
| `spec.enablement.memory.requests.setFromUnspecified` | `true` | Allows setting memory requests when currently unset. |
| `spec.enablement.memory.requests.floor` | none | Minimum memory request target. |
| `spec.enablement.memory.requests.ceiling` | none | Maximum memory request target. |
| `spec.enablement.memory.requests.containers.<name>.floor` | none | Container-specific memory request minimum that overrides the usage-level floor for that container only. |
| `spec.enablement.memory.requests.containers.<name>.ceiling` | none | Container-specific memory request maximum that overrides the usage-level ceiling for that container only. |
| `spec.enablement.memory.limits.downsize` | `true` | Allows reducing memory limits. |
| `spec.enablement.memory.limits.upsize` | `true` | Allows increasing memory limits. |
| `spec.enablement.memory.limits.setFromUnspecified` | `true` | Allows setting memory limits when currently unset. |
| `spec.enablement.memory.limits.floor` | none | Minimum memory limit target. |
| `spec.enablement.memory.limits.ceiling` | none | Maximum memory limit target. |
| `spec.enablement.memory.limits.containers.<name>.floor` | none | Container-specific memory limit minimum that overrides the usage-level floor for that container only. |
| `spec.enablement.memory.limits.containers.<name>.ceiling` | none | Container-specific memory limit maximum that overrides the usage-level ceiling for that container only. |
| `spec.enablement.ephemeralStorage.restartStrategy` | `OnNextRestart` | How storage changes reach running pods. `OnNextRestart` applies them the next time the pod is recreated (for example a rollout, scale-up, or node drain) and never evicts. `Evict` restarts the pod to apply them and requires `podEviction.enabled: true`. |
| `spec.enablement.ephemeralStorage.requests.downsize` | `false` | Allows reducing ephemeral-storage requests. |
| `spec.enablement.ephemeralStorage.requests.upsize` | `false` | Allows increasing ephemeral-storage requests. |
| `spec.enablement.ephemeralStorage.requests.setFromUnspecified` | `false` | Allows setting ephemeral-storage requests when currently unset. |
| `spec.enablement.ephemeralStorage.requests.floor` | none | Minimum ephemeral-storage request target. |
| `spec.enablement.ephemeralStorage.requests.ceiling` | none | Maximum ephemeral-storage request target. |
| `spec.enablement.ephemeralStorage.requests.containers.<name>.floor` | none | Container-specific ephemeral-storage request minimum that overrides the usage-level floor for that container only. |
| `spec.enablement.ephemeralStorage.requests.containers.<name>.ceiling` | none | Container-specific ephemeral-storage request maximum that overrides the usage-level ceiling for that container only. |
| `spec.enablement.ephemeralStorage.limits.downsize` | `false` | Allows reducing ephemeral-storage limits. |
| `spec.enablement.ephemeralStorage.limits.upsize` | `false` | Allows increasing ephemeral-storage limits. |
| `spec.enablement.ephemeralStorage.limits.setFromUnspecified` | `false` | Allows setting ephemeral-storage limits when currently unset. |
| `spec.enablement.ephemeralStorage.limits.floor` | none | Minimum ephemeral-storage limit target. |
| `spec.enablement.ephemeralStorage.limits.ceiling` | none | Maximum ephemeral-storage limit target. |
| `spec.enablement.ephemeralStorage.limits.containers.<name>.floor` | none | Container-specific ephemeral-storage limit minimum that overrides the usage-level floor for that container only. |
| `spec.enablement.ephemeralStorage.limits.containers.<name>.ceiling` | none | Container-specific ephemeral-storage limit maximum that overrides the usage-level ceiling for that container only. |
| `spec.enablement.gpu.requests.downsize` | `false` | Allows reducing GPU requests. |
| `spec.enablement.gpu.requests.upsize` | `false` | Allows increasing GPU requests. |
| `spec.enablement.gpu.requests.setFromUnspecified` | `false` | Allows setting GPU requests when currently unset. |
| `spec.enablement.gpu.requests.floor` | none | Minimum GPU request target. |
| `spec.enablement.gpu.requests.ceiling` | none | Maximum GPU request target. |
| `spec.enablement.gpu.requests.containers.<name>.floor` | none | Container-specific GPU request minimum that overrides the usage-level floor for that container only. |
| `spec.enablement.gpu.requests.containers.<name>.ceiling` | none | Container-specific GPU request maximum that overrides the usage-level ceiling for that container only. |
| `spec.enablement.gpu.limits.downsize` | `false` | Allows reducing GPU limits. |
| `spec.enablement.gpu.limits.upsize` | `false` | Allows increasing GPU limits. |
| `spec.enablement.gpu.limits.setFromUnspecified` | `false` | Allows setting GPU limits when currently unset. |
| `spec.enablement.gpu.limits.floor` | none | Minimum GPU limit target. |
| `spec.enablement.gpu.limits.ceiling` | none | Maximum GPU limit target. With NvFractions, use a value below `1`. |
| `spec.enablement.gpu.limits.containers.<name>.floor` | none | Container-specific GPU limit minimum. |
| `spec.enablement.gpu.limits.containers.<name>.ceiling` | none | Container-specific GPU limit maximum. |
| `spec.kai.gpuComputeMode` | none | `time-slicing`, only with NvFractions and `overrideScheduler: kai`. Overrides the container compute-mode annotation on admission; omission preserves it or leaves upstream defaults in effect. |
| `spec.kai.gpuSharingMode` | `HamiCore` | `HamiCore` or `NvFractions`. Must match the installed cluster mode; does not install or switch the backend. |
| `spec.kai.queue` | `kubex-unlimited-gpu-queue` | Default KAI queue label applied for KAI GPU admission mutation. |
| `spec.kai.setQueueWhenSpecified` | `false` | Allows strategy queue value to overwrite an existing `kai.scheduler/queue` label. |
| `spec.kai.vllm` | none | Enables admission-time vLLM tuning for KAI GPU-sharing workloads. |
| `spec.kai.vllm.gpuMemoryUtilizationBufferPercent` | `0` | Fixed safety buffer percentage. With NvFractions, budgets against guaranteed request memory, not burst capacity. |
| `spec.inPlaceResize.enabled` | `true` | Enables the in-place resize execution path. |
| `spec.inPlaceResize.containerRestart` | `false` | Allows in-place resize operations that require container restart. |
| `spec.podEviction.enabled` | `true` | Enables eviction-based fallback. |
| `spec.podEviction.retryPodDisruptionBudget` | `true` | Retries eviction when blocked by PDB. |
| `spec.scheduling` | `{}` | Parent object for scheduling-based allow and block windows. |
| `spec.scheduling.inclusionWindows[]` | none | Windows when resizing is allowed. When at least one inclusion window exists, resizing is allowed only inside one of them. |
| `spec.scheduling.inclusionWindows[].name` | none | Optional label used in logs and summaries. |
| `spec.scheduling.inclusionWindows[].timezone` | `UTC` | IANA timezone used for weekday and time evaluation. |
| `spec.scheduling.inclusionWindows[].weekdays[]` | all days | Restricts the window to specific weekdays such as `Monday` or `Mon`. |
| `spec.scheduling.inclusionWindows[].start` | `00:00` | Inclusive local start time in `HH:MM` 24-hour format. If omitted, the window begins at the start of the day. |
| `spec.scheduling.inclusionWindows[].end` | `24:00` | Exclusive local end time in `HH:MM` 24-hour format. If omitted, the window ends at the end of the day. Supports `24:00` to represent the end of the day. |
| `spec.scheduling.exclusionWindows[]` | none | Windows when resizing is blocked. Exclusion windows always take precedence over inclusion windows. |
| `spec.scheduling.exclusionWindows[].name` | none | Optional label used in logs and summaries. |
| `spec.scheduling.exclusionWindows[].timezone` | `UTC` | IANA timezone used for weekday and time evaluation. |
| `spec.scheduling.exclusionWindows[].weekdays[]` | all days | Restricts the window to specific weekdays such as `Friday` or `Fri`. |
| `spec.scheduling.exclusionWindows[].start` | `00:00` | Inclusive local start time in `HH:MM` 24-hour format. If omitted, the window begins at the start of the day. |
| `spec.scheduling.exclusionWindows[].end` | `24:00` | Exclusive local end time in `HH:MM` 24-hour format. If omitted, the window ends at the end of the day. Supports `24:00` to represent the end of the day. |
| `spec.safetyChecks.enablePauseUntilAnnotationCheck` | `true` | Blocks actions when pause annotations are present. |
| `spec.safetyChecks.enableResourceQuotaFilter` | `true` | Filters actions that would violate `ResourceQuota`. |
| `spec.safetyChecks.enableHpaFilter` | `true` | Filters actions for HPA-managed resources. |
| `spec.safetyChecks.enableVpaFilter` | `true` | Filters actions when a VPA is actively managing the resource (has recommendations and updateMode enabled). |
| `spec.safetyChecks.blockResizeOnVpaControlledResources` | `false` | Filters actions for any resource declared in a VPA resourcePolicy, even if the VPA is Off or has no recommendations. This setting is only evaluated after `enableVpaFilter=true` passes, so it is more defensive than `enableVpaFilter`. |
| `spec.safetyChecks.enableLimitRangeFilter` | `true` | Filters actions that violate `LimitRange` container rules. |
| `spec.safetyChecks.enablePodLimitRangeFilter` | `true` | Filters actions that violate pod-level `LimitRange` rules. |
| `spec.safetyChecks.retainGuaranteedQOS` | `false` | Keeps Guaranteed QoS pods at request=limit by treating limits as the source of truth for CPU and memory when enabled. |
| `spec.safetyChecks.minCpuChangePercent` | `5` | Ignores CPU changes below this threshold. A smaller change is still applied when skipping it would leave the CPU request above the limit. |
| `spec.safetyChecks.minMemoryChangePercent` | `5` | Ignores memory changes below this threshold. A smaller change is still applied when skipping it would leave the memory request above the limit. |
| `spec.safetyChecks.minEphemeralStorageChangePercent` | `10` | Ignores ephemeral-storage changes below this threshold. A smaller change is still applied when skipping it would leave the ephemeral-storage request above the limit. |
| `spec.safetyChecks.minReadyDuration` | `10s` | Requires pods to be Ready for at least this duration. |
| `spec.safetyChecks.requireOwnerPodsReady` | `false` | Requires all pods in the owner workload to be Ready. |
| `spec.safetyChecks.respectWorkloadMaxUnavailable` | `true` | Prevents actions that exceed workload `maxUnavailable`. In-place resizes that don't restart a container don't count against it. |
| `spec.safetyChecks.resizeRetryInterval` | `30s` | Requeue interval for temporarily blocked actions. |
| `spec.safetyChecks.requireNodeAllocatable` | `false` | When enabled, filters request increases that exceed node allocatable capacity. Set to `true` explicitly for this check. |
| `spec.safetyChecks.nodeCpuHeadroom` | `10%` | CPU headroom reserved before node allocatable checks. |
| `spec.safetyChecks.nodeMemoryHeadroom` | `200Mi` | Memory headroom reserved before node allocatable checks. |

## VPA Filter Behavior

Two complementary VPA filters help avoid conflicts between Kubex automation and Vertical Pod Autoscalers:

### enableVpaFilter (default: true)

Filters actions when a VPA is **actively managing** the resource. This requires all of:
- VPA `updateMode` is not `Off` (i.e., `Auto`, `Recreate`, or `Initial`)
- VPA has an active recommendation with status `RecommendationProvided=True`
- The resource dimension (e.g., `cpu.requests`) appears in the VPA's `containerRecommendations`

**Use case:** Prevent conflicts when VPA is actively recommending and applying changes. This is the default safe behavior that defers to VPA when it's doing work.

### blockResizeOnVpaControlledResources (default: false)

Filters actions for resources **declared** in a VPA `resourcePolicy`, regardless of whether the VPA is active. This check is only evaluated when `enableVpaFilter=true`. It checks only:
- The resource is listed in `resourcePolicy.containerPolicies[].controlledResources`
- The usage type (requests/limits) matches `controlledValues` (defaults to both)

Does **not** check:
- VPA `updateMode` (blocks even when `Off`)
- Recommendation status (blocks even when no recommendations exist)
- Whether VPA is actively applying changes

**Use case:** Reserve resources for future VPA management, or ensure strict non-interference when VPA ownership is declared but the VPA may be temporarily disabled or not yet providing recommendations.

### Comparison

| Scenario | enableVpaFilter | blockResizeOnVpaControlledResources |
| --- | --- | --- |
| VPA in `Auto` mode with active recommendations | Blocks | Blocks |
| VPA in `Off` mode with resourcePolicy declared | Allows | Blocks |
| VPA in `Auto` mode but no recommendations yet | Allows | Blocks |
| VPA in `Initial` mode after first recommendation | Allows | Blocks (if resourcePolicy declared) |
| No matching VPA | Allows | Allows |

**Note:** `blockResizeOnVpaControlledResources` is ignored unless `enableVpaFilter=true` is enabled.

## Scheduling Windows

`spec.scheduling` lets you control when the controller is allowed to execute resize actions.

- `inclusionWindows` define allowed times. If multiple inclusion windows are defined, they are evaluated with OR logic (automation is allowed if it matches ANY inclusion window). Inclusion windows may overlap.
- `exclusionWindows` define blocked times and always override inclusion windows.
- If neither list is set, scheduling does not restrict automation.
- If any inclusion window is defined, automation is allowed only while the current time matches at least one inclusion window.
- `start` is inclusive and `end` is exclusive.
- If `start` or `end` are omitted, they default to `00:00` and `24:00` respectively, allowing for easy "all day" configuration.
- Windows are evaluated in the window's local IANA timezone specified in the `timezone` field.
- Overnight windows are supported. For example, `22:00` to `02:00` spans midnight.
- `weekdays` accepts full and short names such as `Monday`, `Mon`, `Thursday`, or `Thu`.

Validation notes:

- `timezone` must be a valid IANA timezone such as `UTC`, `Europe/London`, or `America/New_York`.
- `start` and `end` must use 24-hour `HH:MM` format. `24:00` is supported for exclusive end times.
- `start` and `end` cannot be the same value, unless they are both omitted.

When a proactive resize is blocked by scheduling, the controller keeps the recommendation pending and retries when a future allowed window opens.

## KAI GPU sharing and vLLM tuning

`spec.kai.gpuSharingMode` defaults to `HamiCore`. Opt into `NvFractions` explicitly only when the installed KAI backend matches. See [installation prerequisites](./GPU-Sharing-with-KAI.md).

GPU automation requires explicit `requests.gpu` and `limits.gpu` targets for each container after policy selection. A missing target is not copied from the other target, the live Pod, or the workload template. Static policy admission remains backend-neutral, but each static container entry with `requests.gpu` must include `limits.gpu` in the same entry. Request-only static entries are rejected. Limit-only static entries are allowed and can contribute a limit alongside a reactive pair after policy selection.

GPU enablement is disabled by default. Bounds apply to each member, then Kubex validates and enables the pair atomically. Every changing member must allow its `upsize`, `downsize`, or `setFromUnspecified` direction under `enablement.gpu.requests` or `.limits`. An unchanged member needs no direction enabled but must still be explicit. An invalid or incomplete selected GPU pair fails the entire resize plan, including unrelated CPU and memory changes. If the pair is valid but either changing member is blocked by enablement, neither GPU member changes; unrelated CPU and memory changes can still proceed.

- Native NVIDIA requires equal logical request and limit targets before rounding up to whole GPUs and writing equal `nvidia.com/gpu` values. Unequal targets are rejected, not collapsed to the limit.
- KAI HAMi-core requires equal request and limit targets and writes equal `gpu-fraction` and `gpu-fraction.limit` annotations.
- KAI NvFractions allows separate values satisfying `0 < request <= limit < 1`. Keep fractional ceilings below `1`, such as `"0.99999"`. The request reserves memory; a higher limit allows opportunistic memory use without a compute guarantee. Applying a resize writes both `gpu-fraction` and `gpu-fraction.limit`, including when the selected values are equal. Existing matching pods with an omitted limit remain valid and are not evicted just to add the annotation.

NvFractions enforcement is injected at container creation. Set `inPlaceResize.enabled: false` and `podEviction.enabled: true` to use eviction and replacement rather than treating a live annotation patch as enforcement.

When `spec.kai.vllm` is set, Kubex updates or adds vLLM's `--gpu-memory-utilization`. NvFractions uses `request / limit * (1 - bufferPercent / 100)` with the explicit selected pair. The measured vLLM memory denominator is the limit. Request `0.5`, limit `0.8`, and buffer `10` therefore produce `0.5625`; a fixed allocation produces `0.9`. This leaves a fixed buffer below guaranteed memory, not burst capacity. There is no adaptive buffer. HAMi-core tuning is unchanged.

```yaml
spec:
  enablement:
    overrideScheduler: kai
    gpu:
      requests:
        upsize: true
        downsize: true
        ceiling: "0.99999"
      limits:
        upsize: true
        downsize: true
        setFromUnspecified: true
        ceiling: "0.99999"
  kai:
    gpuSharingMode: NvFractions
    gpuComputeMode: time-slicing
    vllm:
      gpuMemoryUtilizationBufferPercent: 10
  inPlaceResize:
    enabled: false
  podEviction:
    enabled: true
```

## Helm Mapping

New GPU sharing settings and scheduling windows must be configured on `AutomationStrategy` or `ClusterAutomationStrategy` resources directly. The legacy `policy.policies` strategy template is retained only for backwards compatibility and does not expose these settings.

For Helm-based installs, that means:

- Use `policy.policies` for the Helm-managed subset of strategy settings.
- Manage `AutomationStrategy` or `ClusterAutomationStrategy` manifests directly when you need scheduling windows.
- Point Helm-managed policy scopes at that externally managed strategy by name when needed.

## Ephemeral Storage

`spec.enablement.ephemeralStorage` uses the same fields as `spec.enablement.memory`, plus `restartStrategy`. Unlike memory, every storage change is off by default. Set `upsize`, `downsize`, or `setFromUnspecified` to `true` for the changes you want. Example that allows storage changes with a floor, keeps limits from shrinking, and sets a per-container ceiling:

```yaml
spec:
  enablement:
    ephemeralStorage:
      restartStrategy: OnNextRestart
      requests:
        upsize: true
        downsize: true
        setFromUnspecified: true
        floor: 1Gi
        containers:
          worker:
            ceiling: 20Gi
      limits:
        upsize: true
        setFromUnspecified: true
        floor: 1Gi
        containers:
          worker:
            ceiling: 40Gi
```

By default, storage changes are applied the next time the pod is recreated (for example a rollout, scale-up, or node drain). Set `restartStrategy: Evict` to let Kubex restart the pod to apply them. See [Proactive Policies](./Proactive-Policies.md#ephemeral-storage) for how to turn them on, how they are applied, and how to turn them off.

Storage changes smaller than `spec.safetyChecks.minEphemeralStorageChangePercent` (default `10`) are ignored, unless skipping one would leave the storage request above the limit. A change that waits for the next restart never makes a smaller one evict the pod now. It is set separately from `minMemoryChangePercent`, so storage can use a higher threshold than memory.

## Guaranteed QoS Behavior

When `spec.safetyChecks.retainGuaranteedQOS` is enabled:

- The behavior applies only to pods that are currently in the Kubernetes `Guaranteed` QoS class.
- For CPU and memory, desired limits are treated as the source of truth.
- Request values are automatically set to match limit values so `requests == limits` remains true.
- If a limit action exists but no request action exists, the controller can add a matching request action to preserve `Guaranteed` QoS.

When this toggle is disabled (default), requests and limits are handled independently by recommendation and enablement logic, and a pod can move away from `Guaranteed` QoS.

Note: A pod is in the `Guaranteed` QoS class only when ALL containers have `requests == limits` for BOTH CPU and memory. If a container has CPU request=limit but memory request≠limit, the pod is `Burstable`, not `Guaranteed`, and this behavior does not activate.

## Example: Namespaced Strategy

```yaml
apiVersion: rightsizing.kubex.ai/v1alpha1
kind: AutomationStrategy
metadata:
  name: team-a-balanced
  namespace: team-a
spec:
  enablement:
    cpu:
      requests:
        downsize: true
        upsize: true
        setFromUnspecified: true
        floor: 100m
        ceiling: "4"
      limits:
        downsize: false
        upsize: true
        setFromUnspecified: false
        ceiling: "6"
    memory:
      requests:
        downsize: true
        upsize: true
        setFromUnspecified: true
        floor: 128Mi
        ceiling: 8Gi
        containers:
          api:
            floor: 256Mi
          worker:
            ceiling: 2Gi
      limits:
        downsize: false
        upsize: true
        setFromUnspecified: true
        floor: 256Mi
        ceiling: 12Gi
  inPlaceResize:
    enabled: true
    containerRestart: false
  podEviction:
    enabled: true
    retryPodDisruptionBudget: true
  scheduling:
    inclusionWindows:
      - name: weekday-business-hours
        timezone: Europe/London
        weekdays:
          - Mon
          - Tue
          - Wed
          - Thu
          - Fri
        start: "09:00"
        end: "18:00"
    exclusionWindows:
      - name: friday-freeze
        timezone: Europe/London
        weekdays:
          - Fri
        start: "16:00"
        end: "23:59"
  safetyChecks:
    enablePauseUntilAnnotationCheck: true
    enableResourceQuotaFilter: true
    enableHpaFilter: true
    enableVpaFilter: true
    enableLimitRangeFilter: true
    enablePodLimitRangeFilter: true
    minCpuChangePercent: 10
    minMemoryChangePercent: 10
    minReadyDuration: 30s
    requireOwnerPodsReady: true
    respectWorkloadMaxUnavailable: true
    resizeRetryInterval: 1m
    requireNodeAllocatable: true
    nodeCpuHeadroom: 10%
    nodeMemoryHeadroom: 256Mi
```

## Related

- For cluster-scoped strategy examples and guidance, see [Cluster Automation Strategies](./Cluster-Automation-Strategies.md).
- For policies that reference this resource, see [Proactive Policies](./Proactive-Policies.md) and [Static Policies](./Static-Policies.md).

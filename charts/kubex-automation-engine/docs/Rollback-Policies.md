# Rollback Policies

Rollback policies enable health monitoring and automatic rollback after failed resizes.

Use them when you want the controller to monitor workloads after a resize is applied and automatically restore the last known good state if health checks fail.

**Important**: Without a matching rollback policy, the controller will not monitor, rollback, or retry failed resizes. The rollback mechanism is disabled by default until you create a policy.

## Rollback Recovery Behavior (Breaking Change)

When a rollback enters `rollingBack`, the controller now recreates pods that have not applied the persisted rollback target. This is the default recovery behavior and can restart workloads even when their normal automation settings prefer in-place resizing, disable eviction, or set controller-side `maxUnavailable` to `0`.

Recovery processes one pod at a time and waits for an existing pod termination before starting another recreation. Pods that have applied the rollback target are not restarted just because they remain unhealthy. In that case the owner remains in `rollingBack`; bounded handling for persistently unhealthy pods is tracked separately in PD-60915.

The controller first uses the Kubernetes Eviction API. PodDisruptionBudgets are honored when they allow eviction. If a PDB specifically rejects the eviction, the controller falls back to a normal graceful pod deletion so rollback can proceed. This fallback bypasses the PDB, but honors the pod's termination grace period. Other eviction errors do not trigger deletion fallback and are retried.

This behavior is intentionally disruptive: a PDB rejection no longer blocks restoration indefinitely. Review PDBs and termination grace periods before upgrading if rollback-triggered restarts are not acceptable for a workload.

## KAI snapshot upgrade note

Pre-upgrade rollback snapshots for KAI pods may lack logical GPU resource entries. Snapshot comparisons now include those entries, so affected owners with completed monitoring will not reopen monitoring for replacement pods until a fresh successful snapshot is captured.

## Scope Mapping

- `RollbackPolicy` is namespaced and applies to workloads within a single namespace.
- `ClusterRollbackPolicy` is cluster-scoped and can apply across multiple namespaces using namespace selectors.

## Field Reference

## `RollbackPolicy.spec`

| Field | Default | Description |
| --- | --- | --- |
| `spec.scope` | none | Optional scope object for workload selection within the namespace. |
| `spec.scope.labelSelector` | none | Kubernetes label selector for matching workloads. |
| `spec.scope.workloadTypes` | `[Deployment, StatefulSet, CronJob, Rollout, Job, AnalysisRun, DaemonSet, Model]` | Workload kinds this policy applies to. `DeploymentConfig` is excluded from the default scope and must be explicitly selected. |
| `spec.monitoringPeriod` | none (required) | How long the controller observes an active resize attempt, including newly created pods, before declaring success or starting a rollback. Example: `5m`, `10m`. |
| `spec.rollbackTarget` | none (required) | Whether rollback returns to `manifest` resources or `lastSuccessful` state. |
| `spec.adoptionThresholdPercent` | none (required) | Percentage of the workload cohort that must adopt the target resources successfully (1-100). |
| `spec.failuresDuringMonitoring` | `2` | Number of failures a pod may show during the monitoring window before it stops counting as healthy (1-10). A failure is an OOMKilled termination or a crash of a container seen in `CrashLoopBackOff`. The pod fails on its Nth failure, so the default tolerates one and `1` fails a pod on its first. See [Pod failures during monitoring](#pod-failures-during-monitoring). |
| `spec.backoff.timePeriod` | none (required) | Base duration for a rollback turn. Example: `1m`, `5m`. |
| `spec.backoff.multiplyByTurn` | none (required) | Scales the base duration by the current turn number. Example: with `timePeriod: 1m` and `multiplyByTurn: 2`, turn 1 waits 2m and turn 2 waits 4m. |
| `spec.backoff.maxAttempts` | none (required) | Maximum number of turns before the controller marks the rollback as permanently failed. |
| `spec.weight` | `0` | Higher weight wins when multiple rollback policies match. When weights are equal, older policies win. |
| `spec.enableMonitoringReopen` | `true` | Set to `false` to stop reopening a completed (`monitoringSucceeded`) turn when a newer replacement pod appears carrying the same recommendation and resources. When disabled, only a genuinely new recommendation starts a fresh monitoring turn for an owner that has already succeeded. |
| `spec.maxRecreationsPerPod` | `2` | Maximum number of pod recreations (evictions, or deletions when a PodDisruptionBudget refuses the eviction) per live pod in one rollback turn. A workload with 3 pods and the default allows 6. When the limit is reached, the controller stops recreating pods, emits a `RollbackRecreationLimitReached` warning event and moves to backoff. Minimum `1`. See [Rollback Backoff](./Rollback-Backoff.md). |

## `ClusterRollbackPolicy.spec`

| Field | Default | Description |
| --- | --- | --- |
| `spec.scope.labelSelector` | none | Kubernetes label selector for matching workloads. |
| `spec.scope.workloadTypes` | `[Deployment, StatefulSet, CronJob, Rollout, Job, AnalysisRun, DaemonSet, Model]` | Workload kinds this policy applies to. `DeploymentConfig` is excluded from the default scope and must be explicitly selected. |
| `spec.scope.namespaceSelector.operator` | none | Namespace selector operator: `In` or `NotIn`. |
| `spec.scope.namespaceSelector.values` | none | Namespace patterns to include or exclude (supports `*` wildcards, e.g. `"prod-*"`). Wildcard patterns must be enclosed in double quotes. |
| `spec.monitoringPeriod` | none (required) | How long the controller observes an active resize attempt, including newly created pods, before declaring success or starting a rollback. Example: `5m`, `10m`. |
| `spec.rollbackTarget` | none (required) | Whether rollback returns to `manifest` resources or `lastSuccessful` state. |
| `spec.adoptionThresholdPercent` | none (required) | Percentage of the workload cohort that must adopt the target resources successfully (1-100). |
| `spec.failuresDuringMonitoring` | `2` | Number of failures a pod may show during the monitoring window before it stops counting as healthy (1-10). A failure is an OOMKilled termination or a crash of a container seen in `CrashLoopBackOff`. The pod fails on its Nth failure, so the default tolerates one and `1` fails a pod on its first. See [Pod failures during monitoring](#pod-failures-during-monitoring). |
| `spec.backoff.timePeriod` | none (required) | Base duration for a rollback turn. Example: `1m`, `5m`. |
| `spec.backoff.multiplyByTurn` | none (required) | Scales the base duration by the current turn number. Example: with `timePeriod: 1m` and `multiplyByTurn: 2`, turn 1 waits 2m and turn 2 waits 4m. |
| `spec.backoff.maxAttempts` | none (required) | Maximum number of turns before the controller marks the rollback as permanently failed. |
| `spec.weight` | `0` | Higher weight wins when multiple rollback policies match. When weights are equal, older policies win. |
| `spec.enableMonitoringReopen` | `true` | Set to `false` to stop reopening a completed (`monitoringSucceeded`) turn when a newer replacement pod appears carrying the same recommendation and resources. When disabled, only a genuinely new recommendation starts a fresh monitoring turn for an owner that has already succeeded. |
| `spec.maxRecreationsPerPod` | `2` | Maximum number of pod recreations (evictions, or deletions when a PodDisruptionBudget refuses the eviction) per live pod in one rollback turn. A workload with 3 pods and the default allows 6. When the limit is reached, the controller stops recreating pods, emits a `RollbackRecreationLimitReached` warning event and moves to backoff. Minimum `1`. See [Rollback Backoff](./Rollback-Backoff.md). |

## Example: Namespaced Rollback Policy

```yaml
apiVersion: rightsizing.kubex.ai/v1alpha1
kind: RollbackPolicy
metadata:
  name: production-rollback
  namespace: production
spec:
  scope:
    labelSelector:
      matchLabels:
        app.kubernetes.io/part-of: storefront
      matchExpressions:
        - key: tier
          operator: In
          values:
            - api
            - worker
    workloadTypes:
      - Deployment
      - StatefulSet
  monitoringPeriod: 5m
  rollbackTarget: lastSuccessful
  adoptionThresholdPercent: 80
  backoff:
    timePeriod: 1m
    multiplyByTurn: 2
    maxAttempts: 3
  weight: 100
```

## Example: Cluster Rollback Policy

```yaml
apiVersion: rightsizing.kubex.ai/v1alpha1
kind: ClusterRollbackPolicy
metadata:
  name: production-cluster-rollback
spec:
  scope:
    namespaceSelector:
      operator: In
      values:
        - "prod-*"
        - "staging"
    labelSelector:
      matchLabels:
        rollback-enabled: "true"
    workloadTypes:
      - Deployment
      - StatefulSet
      - CronJob
  monitoringPeriod: 10m
  rollbackTarget: lastSuccessful
  adoptionThresholdPercent: 90
  backoff:
    timePeriod: 2m
    multiplyByTurn: 3
    maxAttempts: 5
  weight: 50
```

## Rollback Target Options

### `lastSuccessful`

Restores the last known successful resource settings that the controller recorded when monitoring succeeded. This allows the controller to restore intermediate values that worked, rather than going all the way back to the original manifest.

Use when you want to preserve incremental progress from successful resizes.

### `manifest`

Restores the original resource settings defined in the workload manifest. This ignores any intermediate successful states and returns directly to the baseline.

Use when you want predictable, deterministic rollback behavior that always returns to the manifest values.

## Recommendation key changes

Rollback fingerprints include the physical recommendation annotation key. Enabling or disabling `GlobalConfiguration.spec.multiPolicyContainerRightsizingEnabled` can move an otherwise unchanged recommendation between a fixed key and a hashed policy-owned key. Rollback treats that conversion as a new recommendation and restarts its normal monitoring path. No rollback-state migration occurs.

## Adoption Threshold

The `adoptionThresholdPercent` field determines what percentage of the workload cohort (e.g., all pods in a Deployment) must successfully adopt the active recommendation fingerprint before monitoring is considered successful.

- Setting `80` means at least 80% of the baseline workload cohort must be healthy on the targeted resources by the end of the monitoring window
- Pods count toward the threshold only after they adopt the active recommendation fingerprint and become healthy
- The controller evaluates the threshold at the end of the monitoring window, allowing transient restarts or hiccups to recover before deciding whether the resize succeeds or rollback is needed
- Newly created pods are monitored through the same window after admission and scheduling; they are not declared successful or rolled back immediately based on their initial health
- Range: 1-100

### Pod failures during monitoring

A pod can look healthy at the end of the window after failing earlier in it, so the controller keeps what it sees while the window is open. A pod that reaches the failure limit below does not count toward `adoptionThresholdPercent`, even when it is running and Ready again at the end; the adoption threshold still decides whether the recommendation is rolled back.

- **Failures:** the pod fails when it reaches `spec.failuresDuringMonitoring` failures during the window (default `2`, so one failure is tolerated; `1` is a one-strike rule). A failure is an OOMKilled termination, current or previous, or a crash of a container seen while it is in `CrashLoopBackOff`; an OOM kill that puts a container into backoff counts once. Each failure is counted once per pod, however many polls see it.
- **Failing at the end:** a pod that is failing when the window ends, such as a container in `CrashLoopBackOff` or a pod that still cannot be scheduled, fails regardless of the limit, and that stands if the decision has to be written again after the pod has recovered. A crash loop that has recovered earlier counts only through the failures it caused. A crash is a termination with a non-zero exit code; a container that keeps exiting with code 0 is not counted as crashing.
- **Unschedulable:** a pod that cannot be scheduled is judged only at the end of the window.
- **Other restarts:** a resize restart, or any non-OOM termination of a container that is not in `CrashLoopBackOff`, is not counted.
- **Replacement pods:** a replacement is a new pod and starts clean.
- **Where it is kept:** the failures are recorded on the owner for the rest of that monitoring attempt, including what the evaluation at expiry finds, and cleared when an attempt starts, succeeds or fails. Two failures of one container within the same second are told apart by the container instance. When a failure cannot be written (the API server is unavailable, or the owner keeps changing), the controller holds it and records it on the next evaluation, so a pod that recovers in between is still counted; failures held this way, and the fact that more pods failed than can be recorded, are lost if the controller restarts, or if the owner is not evaluated for six hours. If failures are recorded for more than 512 distinct pods in one attempt, or the record would grow past about 100 KiB, they can no longer all be kept, so every pod that adopted the recommendation counts as failed and the recommendation is rolled back. This also applies when the limit is first reached by the evaluation at expiry.
- **Upgrade:** a monitoring attempt that is already open when the controller is upgraded is judged by these rules for the rest of its window. A failure still shown in a pod's last termination counts; one that had already been overwritten before the upgrade cannot be reconstructed.

Limits: the kubelet keeps only a container's last termination, so a failure that a later restart overwrites before any poll sees it is missed. A failure in the second monitoring started or ended in is not counted, because the times are kept to the second. A replica OOMKilled under its old limit after monitoring started and then resized in place keeps that kill and is counted.

## Backoff Turn Calculation

The backoff wait time is calculated as:

```
wait_time = timePeriod * multiplyByTurn * current_turn
```

Example with `timePeriod: 1m` and `multiplyByTurn: 2`:

- Turn 1: `1m * 2 * 1 = 2m`
- Turn 2: `1m * 2 * 2 = 4m`
- Turn 3: `1m * 2 * 3 = 6m`

After `maxAttempts` turns are exhausted, the rollback moves to `failedPermanent` and the controller stops retrying.

## Notes

- Use namespaced rollback policies when teams own their own namespaces and want namespace-specific rollback behavior.
- Use cluster rollback policies when you want consistent rollback behavior across multiple namespaces or the entire cluster.
- `Model` is included in default workload types. Use `spec.scope.workloadTypes: [Model]` when you want to restrict scope to KubeAI `Model` objects only. Rollback policy selection and rollback state live on the `Model` owner, and health monitoring evaluates model-owned pods.
- When multiple rollback policies of the same kind match, higher `weight` wins, then older objects win on ties.
- For behavioral details and operational expectations, see [Rollback Backoff](./Rollback-Backoff.md).
- Rollback policies are independent of automation strategies and proactive/static policies - they work alongside those policies to add health monitoring and automatic rollback capabilities.

---

## Understanding Resize vs. Rollback Behavior

Kubex handles how recommendations are applied differently depending on whether a pod is already running or being newly created. Both paths still go through the rollback policy monitoring period before success or rollback is declared:

```
Kubex receives a recommendation
         │
         ▼
  Is the pod already running?
         │
    ┌────┴────┐
    ▼         ▼
EXISTING     NEW POD
  POD
    │         │
    ▼         ▼
Check node   Apply during
capacity +   admission
safety       (no node
checks       assigned yet)
    │         │
    ├─────────┤
    ▼         ▼
Capacity    Kubernetes
available   schedules pod
or not         │
    │          │
    ▼          │
Resize,        │
evict, or      │
filter         │
    │          │
    └─────┬────┘
          │
          ▼
    No policy? ─────► Retain
          │
          ▼
    Policy matches
          │
          ▼
    Monitoring period
          │
          ▼
  Evaluate health and
  adoption threshold
          │
     ┌────┴────┐
     ▼         ▼
  Healthy  Unhealthy
     │         │
     ▼         ▼
  Success  Rollback
  (retain) to manifest
           or last successful
```

**Key distinctions:**
- **Existing pods**: Node capacity is checked before action when the strategy sets `spec.safetyChecks.requireNodeAllocatable: true`. Insufficient capacity then filters the recommendation—the pod is not deleted. Not a rollback.
- **New pods**: Applied during admission before node assignment, then scheduled by Kubernetes. When a rollback policy matches, the pod goes through the configured monitoring period just like an existing pod; only after that window does the controller declare success or start a rollback based on health and adoption results.
- **Rollback monitoring requires**: A recommendation was successfully applied AND a matching rollback policy exists.

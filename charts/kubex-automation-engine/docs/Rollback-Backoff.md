# Rollback Backoff

Rollback backoff is the retry window the controller uses after a workload resize does not stay healthy. It gives the workload time to settle, then when there is a failure after the resize, the controller enters `rollingBack` and restores a last known good state, which is either the last recorded successful resource settings or the original resource setting defined by the manifest. After rollback is complete, the controller moves to `backingOff` and waits before the next attempt. Backoff retries for a configured number of turns if the same recommendation that failed initially still applies. Rollback ends in `failedPermanent` when retries are exhausted.

## Prerequisites

Rollback functionality requires a `RollbackPolicy` (namespaced) or `ClusterRollbackPolicy` (cluster-scoped) that matches your workload.

**Important**: Without a matching rollback policy, the controller will not monitor, rollback, or retry failed resizes. The rollback mechanism is disabled by default until you create a policy.

See [Rollback Policies](./Rollback-Policies.md) for field references, configuration examples, and setup instructions.

## Rollback Flow

The diagram below shows the complete rollback lifecycle, from monitoring through backoff to terminal states:

![Rollback backoff flow](./assets/rollback-backoff-flow.svg)

## Expectations

### 1. Monitoring starts

When the controller applies a rollback recommendation, the owner enters `monitoring`.

What you will see:

- the rollback state annotation is written to the owner
- the policy selection fingerprint is recorded
- the controller watches the workload for health or failure signals

Monitoring starts once a pod runs the recommendation as far as it is going to: it has every value it can get, and at least one of them. A value that is never applied does not hold monitoring back: a direction the strategy turns off (for example `setFromUnspecified`, which is off by default for CPU limits), a change below the minimum change, a skipped container, a resource HPA or VPA manages, or a value a LimitRange rejects. A value that is only waiting, for a scheduling window to open or a node to have room, does. A pod that runs none of the values does not start monitoring. The same rule decides which pods count as healthy when the monitoring window ends. An in-place resize counts as soon as the pod spec has the values, also while the kubelet has not applied them yet, so a resize the kubelet defers does not hold monitoring back and can end the window as a success. A value the pod already had counts like one that was applied, so a workload can be monitored when the only values a recommendation would change are ones the strategy leaves out.

After an upgrade from a version that waited for every value, workloads whose recommendation was only partly applied start monitoring at their next evaluation.

### 2. Monitoring succeeds

If the workload stays healthy through the monitoring window, the owner moves to `monitoringSucceeded`.

What you will see:

- the monitoring result stays visible in the rollback state annotation
- the policy selection fingerprint remains recorded
- the owner stays in this stable success state until a new recommendation or failure appears

### 3. A failure starts a rollback turn

If the workload has not adopted and become healthy enough by the end of monitoring, the owner moves to `rollingBack`. Transient failures during the window are allowed to recover.

What you will see:

- the failure reason and message are stored
- rollback recommendations are written to the owner
- the rollback phase is visible before the backoff window starts

### 4. Rollback completes and backoff begins

After the rollback is applied, the owner moves to `backingOff`.

While the owner is `rollingBack`, the rollback values are applied as they were saved. Action filters and strategy settings that normally hold a resize back do not apply to them: VPA- and HPA-managed resources, disabled resize directions, the minimum change threshold, `rightsizing.kubex.ai/skip-containers`, node capacity and scheduling windows. Rollback restores values the workload already ran with. These checks still apply when a pod is created: LimitRange constraints (container minimum request and maximum limit, and pod totals; for rollback values these are checked even when the strategy disables the LimitRange filters, because the API server enforces them), resource quota (when the strategy enables the quota filter; if the rollback values would exceed quota, the pod keeps its template values), requests not exceeding limits, the pause annotation and protected namespaces.

A pod that does not run the rollback values is evicted so its replacement is admitted with them. A difference that a replacement would keep too does not cause a recreation: the pod is not recreated when a LimitRange rejects any of its rollback values (even if others would apply), or when the rollback values would exceed a resource quota (checked whether or not the strategy enables the quota filter, because with the filter off the API server would reject the replacement) or fail the requests-within-limits check. When an in-place resize of the rollback values is still pending on the kubelet, the pod is not recreated if the remaining difference is blocked this way or the values would exceed a resource quota. Once every pod is Ready, the controller emits a `RollbackTargetBlocked` warning event on the workload and records the rollback as complete instead of waiting in `rollingBack`. If a PodDisruptionBudget refuses the eviction, the pod is deleted gracefully instead. Each rollback turn allows at most `spec.maxRecreationsPerPod` recreations per live pod (default `2`, minimum `1`; a workload with no live pod is counted as one). The limit is a total for the workload, recalculated from its current live pod count. A recreation is counted just before the pod is evicted or deleted, together with the pod it is for. Once a poll interval (30 seconds) has passed since the recreation was counted, the controller checks that pod: if it is still running and not terminating, the eviction or delete is treated as not having taken effect (it was refused, its outcome was unknown, or the controller stopped first): the count is given back and the attempt is counted as failed instead. No further recreation starts before then, so a brief API outage costs at most one failed attempt. A turn allows twice the recreation limit in failed attempts (at the default, about two minutes of evictions that keep failing for a single-pod workload), so a pod that can never be evicted or deleted does not keep the workload in `rollingBack`. Evictions and deletes name the exact pod (UID precondition), so a delayed request never hits a replacement pod; in the rare case of an eviction that times out and takes effect later, one more pod than the limit may be recreated. When either limit is reached, the controller stops recreating pods, emits a `RollbackRecreationLimitReached` warning event on the workload, and records the rollback as complete so that backoff and `maxAttempts` bound any further retries.

#### Resources the rollback source leaves unset

A rollback also takes away a request or limit that automation added. Automation adds one where the strategy's `setFromUnspecified` allows it; removing it again is the reverse of that. The rollback recommendation on the owner lists, per container, the CPU, memory and ephemeral storage requests and limits that its source has no value for and that another recommendation on the workload sets, under `unset`:

```json
{
  "policyKind": "RollbackPolicy",
  "containers": { "app": { "memory": "256Mi" } },
  "unset": { "app": ["cpu"] }
}
```

While that recommendation is on the owner, in `rollingBack` and in `backingOff`, no lower-priority policy sets those resources. A policy type with a higher priority than the rollback policy still applies its value.

A value cannot be removed from a running pod, so a removal is never an in-place resize:

- a new pod is admitted without the resource;
- while the owner is `rollingBack`, a running pod that has the resource is recreated by the rollback controller, within the recreation limits described above and whatever the strategy's eviction setting, as for any other rollback value;
- outside `rollingBack`, a removal is not applied to a running pod. While the owner is `backingOff`, lower-priority policies still do not set the listed resources, but a value a new pod brings from its template or another admission webhook is left on it.

A removal is left out, and reported with `RollbackTargetBlocked` like other blocked differences (also while the controller is still waiting for the pod to be Ready, which a pod that keeps failing under a value the rollback could not take away never is), when the API server would reject the pod without the value: a LimitRange maximum or limit/request ratio requires a limit, a LimitRange minimum or ratio requires a request, and a resource quota on a CPU or memory request or limit requires it on every pod the quota covers. A quota on another resource, such as ephemeral storage, does not. A removal that would leave the pod without any CPU or memory request or limit is also left out when a quota on BestEffort pods has no room for another pod. So is any removal while a pod-count quota that covers the pod is over its limit or has not reported its usage yet, because the pod that replaces this one would be rejected. A pod-level LimitRange rule is checked against the totals the pod ends up with, so a value that moves to another container is not held back. A request is not removed while the container keeps a limit for the same resource, because the API server sets a missing request to the limit.

Only resources that a recommendation on the workload sets are listed, whether or not that recommendation was applied to every pod. For a workload that holds one manifest per pod (a StrimziPodSet), a resource is not listed when any of those manifests sets it, because the target applies to every pod of the workload. For the same reason a request or limit those manifests set differently is not restored: the rollback leaves it as it is on every pod and reports it with a `RollbackSourceAmbiguous` warning event. A resource no recommendation sets is left alone, such as a value another admission webhook gives the pod, and so is a value whose recommendation has been withdrawn.

For `rollbackTarget: lastSuccessful`, the source is the resources of a pod that was healthy at the end of a monitoring window. Until a window has succeeded for the workload, nothing has been proven good and the source is the manifest, as described next. It is read again when the rollback starts, so a manifest changed in the meantime is restored as it is then. A workload kind without a single manifest pod, or one whose stored template has no containers (an Argo Rollout that uses `spec.workloadRef`), uses the monitored pod's resources instead. A container the manifest does not have, such as an injected sidecar, has no saved state, so a rollback neither restores nor removes its values. A workload that was already being monitored when the controller was upgraded keeps the state it had, which for a first recommendation is the recommendation itself, until its next successful window.

For `rollbackTarget: manifest`, the source is the pod the API server would create from the workload's template. A request the template leaves out takes the limit the template sets for the same resource, and the namespace's LimitRange container defaults fill in what is still missing. When two LimitRanges in the namespace give different defaults for the same resource, Kubernetes does not define which one a new pod gets; the controller takes the first by name, so the saved value can differ from the one on a replacement pod, and reports it with a `RollbackSourceAmbiguous` warning event when the rollback starts. Those are restored as values, in place where the strategy allows it. Only what is left has no value. A workload whose template sets no resources at all can be rolled back this way too. If the LimitRanges cannot be read when the rollback starts, the controller retries instead of writing a target without them.

GPU resources are never listed as unset: they are saved and restored as request and limit pairs.

`unset` is part of the recommendation format, not of rollback: any recommendation may carry it and it is ranked like a value. Rollback is the only writer today, and no strategy setting lets another policy take a value off a pod, so such a removal is reported as `automation-strategy-disabled`.

Controller versions from before this behaviour ignore the `unset` list. Do not downgrade while a workload is `rollingBack` or `backingOff` with a rollback recommendation that has an `unset` list: an older controller lets the lower-priority policy set those resources again, and one with only an `unset` list and no values is not recognised as a rollback target, which leaves the workload in `rollingBack`. Removing the two `rollbackpolicy.rightsizing.kubex.ai/desired-resource-*` annotations and the `rightsizing.kubex.ai/rollback-state` annotation from the workload clears it.

What you will see:

- the current turn is recorded
- a new expiry time is calculated from `timePeriod * multiplyByTurn * turn`

### 5. The turn completes or expires

When the backoff window expires, the controller checks whether another turn is allowed.

- if more turns remain, the owner moves to `backedOff` and the next turn can start later if the same fingerprint appears again
- if no turns remain, the owner moves to `failedPermanent`

### 6. The state is cleaned up per turn

Rollback recommendation annotations are cleared when a turn completes.
The history stays in the rollback state annotation, so operators can see what happened without leaving stale recommendation annotations behind.
If the same recommendation fingerprint appears again after the prior turn completed, the controller treats it as a fresh turn.

## Operational Expectations

- `monitoringSucceeded` means the workload stayed healthy through the monitoring window
- `rollingBack` means the controller is actively restoring the last known good state after a failure
- `backingOff` means the controller is waiting for the current retry window to expire
- `backedOff` means the backoff turn completed successfully and the controller is ready for a future retry if needed
- `failedPermanent` means the controller will not keep retrying this rollback path for the current policy state

## Tuning Guidance

- Use a small `timePeriod` when you want fast retries after a brief disruption
- Increase `multiplyByTurn` when later retries should wait longer than earlier retries
- Set `maxAttempts` low when you want the controller to stop after a small number of retries

## Common Pitfalls

- forgetting to create a `RollbackPolicy` or `ClusterRollbackPolicy` - without a matching policy, rollback functionality is completely disabled
- setting `maxAttempts: 1` means the first expired backoff is terminal
- using a very short `timePeriod` can cause frequent retries on noisy workloads
- forgetting that the current turn number affects the wait time can make later retries feel slower than expected

## Event Signals

The controller emits events for the main transitions:

- rollback monitoring started
- rollback monitoring succeeded
- rollback rolling back started
- rollback backoff turn completed
- rollback backoff exhausted
- rollback recreation limit reached (warning, `RollbackRecreationLimitReached`)
- rollback target blocked by a LimitRange, resource quota or the requests-within-limits check (warning, `RollbackTargetBlocked`)
- rollback source ambiguous because LimitRanges give different defaults (warning, `RollbackSourceAmbiguous`)
- rollback state cleared because no policy resolved

## Related Documentation

- [Rollback Policies](./Rollback-Policies.md) - Field reference and examples for RollbackPolicy and ClusterRollbackPolicy
- [Policy Configuration](./Policy-Configuration.md)
- [Troubleshooting](./Troubleshooting.md)
- [FAQ](./FAQ.md)

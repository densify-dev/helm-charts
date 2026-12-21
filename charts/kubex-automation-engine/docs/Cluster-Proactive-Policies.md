# Cluster Proactive Policies

`ClusterProactivePolicy` applies Kubex recommendations to matching workloads across one or more namespaces.

Use it when a platform team wants recommendation-driven automation with shared scope rules and a reusable `ClusterAutomationStrategy`.

For the namespaced variant, see [Proactive Policies](./Proactive-Policies.md). For the referenced strategy resource, see [Cluster Automation Strategies](./Cluster-Automation-Strategies.md).

## Reference Rules

- `ClusterProactivePolicy` is cluster-scoped and references a `ClusterAutomationStrategy`.
- Helm can generate `ClusterProactivePolicy` resources from `scope`, but they can also be managed directly with manifests or GitOps.
- By default, only one same-kind cluster proactive policy contributes to a workload. With `globalConfiguration.multiPolicyContainerRightsizingEnabled: true`, different container/resource targets can come from different policies; `PolicyEvaluation` resolves overlapping targets. See [Multi-Policy Container Rightsizing](./Multi-Policy-Container-Rightsizing.md).

## Field Reference

| Field | Default | Description |
| --- | --- | --- |
| `spec.scope.labelSelector` | none | Kubernetes label selector for matching workloads. |
| `spec.scope.workloadTypes` | `[Deployment, StatefulSet, CronJob, Rollout, Job, AnalysisRun, DaemonSet, Model]` | Workload kinds this policy applies to. `DeploymentConfig` is excluded from the default scope and must be explicitly selected. |
| `spec.scope.containers` | all automatable containers | Exact container names to retain from external recommendations. Unknown names are allowed. |
| `spec.scope.namespaceSelector.operator` | none | Namespace selector operator: `In` or `NotIn`. |
| `spec.scope.namespaceSelector.values` | none | Namespace patterns to include or exclude (supports `*` wildcards, e.g. "prod-*"). Wildcard patterns must be enclosed in double quotes. |
| `spec.automationStrategyRef.name` | none | Required cluster strategy name. |
| `spec.weight` | `0` | Higher weight takes precedence when same-kind policies compete. |
| `spec.safetyChecks.maxAnalysisAgeDays` | `5` | Rejects old recommendations. |

## Example

```yaml
apiVersion: rightsizing.kubex.ai/v1alpha1
kind: ClusterProactivePolicy
metadata:
  name: platform-prod-proactive
spec:
  scope:
    containers:
      - api
      - worker
    labelSelector:
      matchLabels:
        team: platform
      matchExpressions:
        - key: environment
          operator: In
          values:
            - production
            - staging
    workloadTypes:
      - Deployment
      - StatefulSet
      - Rollout
    namespaceSelector:
      operator: NotIn
      values:
        - kube-system
        - kubex
  automationStrategyRef:
    name: platform-conservative
  weight: 50
  safetyChecks:
    maxAnalysisAgeDays: 5
```

## Notes

- Use cluster proactive policies when a platform team needs one recommendation-driven policy across many namespaces.
- Helm-managed policies accept the same list through `scope[].containers`.
- Start with narrow namespace and label selectors, then widen scope after verifying the selected-policy behavior in events and controller logs.
- `Model` is included in default workload types. Use `spec.scope.workloadTypes: [Model]` when you want to restrict scope to KubeAI `Model` objects only. Recommendations and rollback state are stored on the `Model` owner, then inherited by model-owned pods.
- GPU scheduler behavior still comes from the referenced `ClusterAutomationStrategy`; proactive recommendations supply equal desired GPU request and limit values, subject to strategy enablement and bounds.
- If you need per-namespace ownership instead, use namespaced `ProactivePolicy`.
- Recommendations can include `gpu.recommendedGpuRequest`, which supplies equal proactive `requests.gpu` and `limits.gpu` targets. See the [GPU Sharing with KAI](./GPU-Sharing-with-KAI.md) guide for more information.

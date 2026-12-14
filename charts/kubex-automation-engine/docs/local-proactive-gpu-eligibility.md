# Autotuner GPU eligibility

Autotuner (`LocalProactivePolicy`) writes recommendations for workloads on up to eight physical GPUs per cluster. All LocalProactivePolicies share this allowance. Several workloads or GPU fractions on one GPU use one slot. Autotuner selects GPUs as it finds workloads to tune, holds up to eight, and keeps each selected GPU for as long as it exists, even while idle. The allowance limits which workloads receive recommendations. It does not affect scheduling or GPU placement.

## Monitoring prerequisites

Autotuner learns which GPUs exist and which pods use them from the Kubex GPU exporter (`gpu-process-exporter`), which is installed with the Kubex stack. It queries the Prometheus endpoint set in `GlobalConfiguration.spec.prometheus.url`, or the Helm value `globalConfiguration.prometheus.url`.

Prometheus must scrape the exporter on every GPU node and keep two of its metrics:

- `kubex_gpu_device_memory_total_bytes`, one series per physical GPU, with the labels `node` and `gpu_uuid`. Autotuner uses it as the GPU inventory, so idle GPUs must be reported too.
- `kubex_gpu_container_memory_bytes`, one series per container running on a GPU, with the labels `namespace`, `pod`, `container`, `container_id`, `gpu_uuid` and `node`.

If your scrape configuration drops metrics that are not on a keep list, add both names to it. Keep the exporter's `namespace` and `pod` labels as they are, for example with `honor_labels: true` on the scrape job. If Prometheus renames them to `exported_namespace` and `exported_pod`, no pod can be matched and every workload stays unknown.

Samples must be newer than 120 seconds, so scrape the exporter well inside that window. The Kubex stack scrapes every 20 seconds. The exporter's scrape target must report `up` as 1.

Each GPU must be scraped by exactly one Prometheus job. A GPU reported twice, for example by both a ServiceMonitor and annotation-based scraping, is ambiguous, and workloads on it are not eligible.

The exporter reports a container only once it uses its GPU. Until then, its workload's eligibility is unknown.

## Stable selections

Selections persist in `GlobalConfiguration/global-config.status.localProactiveGPUs` across controller restarts. Newly arriving GPUs never displace selected GPUs.

Free slots fill by workload, not by utilization. A workload is added only when the GPUs of all its pods fit in the free slots, and workloads needing the fewest new GPUs are added first. A selected GPU is released after five minutes in which its exporter stayed healthy but no longer reported it, or its node no longer existed, for example because the cluster autoscaler removed the node. A returning GPU does not displace a replacement. When a GPU leaves the selection, Autotuner stops changing its workloads; running pods keep their current size until they are replaced.

Query failures, an unavailable exporter and stale samples are not evidence that a GPU was removed. During a monitoring outage, selections stay and no new GPUs are selected.

Only the controller can change `status.localProactiveGPUs`; edits from other users are rejected. Because an unreachable exporter is not evidence of removal, a GPU stays selected if it was removed from a node that still exists while that node's exporter is down. To release it, scale the controller Deployment to zero, remove the entry from the GlobalConfiguration status, then scale the controller back up:

```bash
kubectl patch globalconfiguration global-config --subresource=status --type=json \
  -p '[{"op":"remove","path":"/status/localProactiveGPUs/<index>"}]'
```

These steps rely on the default `webhook.failurePolicy` of `Ignore`, which admits the edit while the controller is stopped.

## Which workloads receive recommendations

A workload qualifies when every pod that would receive its recommendation uses only selected GPUs. This includes pods outside the workload's label selector that list the workload, or one of its ReplicaSets, as an owner. Pods with sidecars or init containers qualify like any other pod, and every container of a workload shares the workload's result. Pods that are waiting to be scheduled, have finished or are being deleted hold no GPU and are not counted.

The limit is applied when recommendations are written, in both Apply and RecommendOnly modes. New pods of a tuned workload receive its current recommendation. Containers that do not qualify are skipped with one of these reason codes:

- `GPU_LICENSE_LIMIT_REACHED`: a pod of the workload uses a GPU outside the selection, and the free slots cannot hold all of the workload's GPUs, for example after it scaled onto new GPUs. Its recommendation is removed within about a minute. Running pods keep their size until they are replaced, so the limit caps which workloads Autotuner keeps tuning, not how many GPUs run pods sized by an earlier recommendation.
- `GPU_ELIGIBILITY_UNKNOWN`: Autotuner cannot tell which GPUs the workload uses. Causes include missing or stale exporter data, a pod the exporter does not report yet, a pod reported on a different node than the one it runs on, and an ambiguous GPU. It also applies while the workload's GPUs are not selected yet but still fit in the free slots. Existing recommendations are kept for 10 minutes, then removed.

A workload scaled to zero keeps its recommendations, and its pods receive them when it scales back up.

Kubex does not pin pods to the selected GPUs, so a new pod can land on another GPU. The allowance limits which workloads receive recommendations; it is not a scheduling or placement guarantee.

## Where to see the result

For each workload, the Autotuner recommendation annotation lists skipped containers with their reason code, in both modes. In RecommendOnly mode it shows the reason but never contains resize targets. A skip applies only to Autotuner recommendations, not to other automation on the workload.

For the cluster, read the summary in the GlobalConfiguration status:

```bash
kubectl get globalconfiguration global-config -o jsonpath='{.status.localProactiveGPUEligibility}'
```

```json
{
  "state": "Current",
  "limit": 8,
  "reservedCount": 8,
  "affectedWorkloads": 2,
  "affectedContainers": 2,
  "assessmentTime": "2026-06-01T12:00:00Z",
  "lastSuccessfulAssessmentTime": "2026-06-01T12:00:00Z"
}
```

`reservedCount` is the number of selected GPUs. `affectedWorkloads` and `affectedContainers` count the workloads and containers skipped with `GPU_LICENSE_LIMIT_REACHED`, each counted once even when several policies cover it. Eight selected GPUs and zero affected workloads mean the limit is not blocking anything.

`Current` means every workload in scope of a LocalProactivePolicy was assessed at `assessmentTime`. Workloads scaled to zero do not need an assessment. `Unknown` means the latest check could not assess everything, for example because exporter data was missing or a workload's eligibility was unknown. The counts then describe `lastSuccessfulAssessmentTime`; if that is empty, there are no counts yet. A policy whose scope cannot be resolved, for example because of an invalid label selector, is left out of the assessment.

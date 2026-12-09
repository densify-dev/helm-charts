# Kubex Autotuner

The standalone chart installs local GPU process telemetry, a dedicated
Prometheus, the Kubex automation engine, and the read-only UI.
Kube-state-metrics is disabled; the UI uses cAdvisor for container observations.

Build dependencies from this checkout with `helm dependency build charts/kubex-autotuner`.
The engine and UI use sibling chart sources, not published archives with matching versions.
The engine/CRDs are synced from automation-controller main `f9057dd693a19cb2308f6df3e9203ceee8d59499`.
The UI chart is copied from PR #374 at `80e2ec952a07339795f2964762d4f2d6dc996045`.

The UI uses the bundled Prometheus and defaults to authenticated, loopback-only
port-forward access. See `../kubex-autotuner-ui/README.md` for token retrieval and
access instructions. Set `kubex-autotuner-ui.enabled=false` to omit it.

Engine self-automation is disabled. Create a namespaced LocalProactivePolicy with
`spec.mode: RecommendOnly` and a narrowly scoped selector for observation without
workload changes. GPU history rules require exporter telemetry and `kubex_pod_owner`.
No vLLM workload is created by this chart.

Gateway-free startup mounts an empty `results` file so GlobalConfiguration can
become ready. This contains no synthetic recommendations. Prometheus-backed
LocalProactivePolicy analysis is independent of that file.

Set the cluster name once as a chart-level global value:

```yaml
global:
  clusterName: my-cluster
```

1. Install compatible `kubex-crds`:

```bash
helm upgrade --install kubex-crds kubex/kubex-crds \
  --namespace kubex \
  --create-namespace
```

For stack integration, install `kubex-automation-stack` with customer values, a
stack sizing overlay, and `--set kubex-autotuner.enabled=true`. This installs
Autotuner Prometheus and UI. The stack disables the nested engine and exporter
and controls its own copies through `kubex-automation-engine.enabled` and
`gpu-process-exporter.enabled`. Do not install both charts as independent owners
of the exporter and engine. See the [stack installation instructions](../kubex-automation-stack/README.md).

Stack Prometheus overrides use `kubex-autotuner.autotuner-prometheus.*`,
replacing the old stack `autotuner-prometheus.*` paths. Standalone overrides
remain `autotuner-prometheus.*`.

2. Install the standalone chart with one sizing overlay:

```bash
helm upgrade --install autotuner kubex/kubex-autotuner \
  --namespace kubex \
  --create-namespace \
  -f values-small.yaml \
  -f customer-values.yaml
```

On OpenShift, include the OpenShift profile before the sizing overlay. It
enables the engine's restricted-v2-compatible security settings, removes
Prometheus' fixed UID/GID, and grants the privileged GPU exporter its own SCC:

```bash
helm upgrade --install autotuner kubex/kubex-autotuner \
  --namespace kubex \
  --create-namespace \
  -f values-openshift.yaml \
  -f values-small.yaml \
  -f customer-values.yaml
```

The OpenShift profile creates cluster-scoped SCC and RBAC resources for the
GPU exporter, so the installing identity needs permission to manage those
resources. The GPU exporter requires privileged access, host PID, and host
paths to read NVIDIA process metrics.

The available overlays are `values-xsmall.yaml`, `values-small.yaml`,
`values-medium.yaml`, and `values-large.yaml`. They size the dedicated
Prometheus resources, retention, and persistent volume.

To discover vLLM pods using alternative labeling schemes, configure labels under
`autotuner-prometheus.appScrapeConfigs.vllm.podLabels`. A pod is selected when
any one configured label is present and matches its value. Values are treated
as literals and escaped for Prometheus RE2; do not pre-escape them. Use labels
that identify vLLM workloads, since each entry independently enables discovery.

```yaml
autotuner-prometheus:
  appScrapeConfigs:
    vllm:
      podLabels:
        app.kubernetes.io/name: vllm
        app: vllm
      containerPortName: http
```

Set `containerPortName` to an empty string to scrape every declared container
port on matching pods.

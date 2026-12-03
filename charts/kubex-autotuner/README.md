# Kubex Autotuner

The standalone chart installs local GPU process telemetry, a dedicated
Prometheus, and the Kubex automation engine.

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

For hybrid deployments use `kubex-automation-stack` with
`values-autotuner-hybrid.yaml`; do not install both charts as independent
owners of the exporter and engine.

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

To select vLLM pods by additional labels, add all required labels under
`autotuner-prometheus.appScrapeConfigs.vllm.podLabels`. Every configured label
must be present and match. Values are treated as literals and escaped for
Prometheus RE2; do not pre-escape them.

```yaml
autotuner-prometheus:
  appScrapeConfigs:
    vllm:
      podLabels:
        app.kubernetes.io/name: vllm
        workload.example.com/tenant: team-a[blue]
      containerPortName: http
```

Set `containerPortName` to an empty string to scrape every declared container
port on matching pods.

# Kubex Autotuner

The standalone chart installs local GPU process telemetry, a dedicated
Prometheus, and the Kubex automation engine.

Set the cluster name once as a chart-level global value:

```yaml
global:
  clusterName: my-cluster
```

Install compatible `kubex-crds` before this chart. For hybrid deployments use
`kubex-automation-stack` with `values-autotuner-hybrid.yaml`; do not install
both charts as independent owners of the exporter and engine.

Choose one sizing overlay when installing standalone:

```bash
helm upgrade --install autotuner kubex/kubex-autotuner \
  -f values-small.yaml \
  -f customer-values.yaml
```

The available overlays are `values-xsmall.yaml`, `values-small.yaml`,
`values-medium.yaml`, and `values-large.yaml`. They size the dedicated
Prometheus resources, retention, and persistent volume.

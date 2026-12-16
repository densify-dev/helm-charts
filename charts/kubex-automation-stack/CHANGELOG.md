# Changelog

All notable changes to the kubex-automation-stack chart will be documented in this file.

## [1.1.55] - 2026-12-16

### Fixed
- Autotuner now grants its stack-owned engine `get` on `pods/log` and `create` on `pods/exec` when the corresponding enabled flags are omitted. Stack-only installs retain their existing permissions. Requires engine chart 1.21.2.

### Security
- With Autotuner enabled, these grants default to cluster-wide access. Exec permits commands in any pod. Set `kubex-automation-engine.rbac.vllm.podLogs.enabled=false` or `podExec.enabled=false` to opt out independently, or restrict each grant to namespaces and set `podExec.allNamespaces=false`. `rbac.create=false` still suppresses both grants.

### Upgrade notes
- Previously saved explicit `false` flags remain opt-outs. Remove those overrides to use Autotuner's automatic grants.

## [1.1.54] - 2026-12-16

### Added
- Optional published Autotuner 1.0.2 dependency with sizing and OpenShift overlays. The stack owns the engine and GPU exporter; nested copies must stay disabled.
- Engine Prometheus routing Service selects Autotuner Prometheus when enabled, otherwise Enterprise Prometheus. Existing Services and the forwarder's endpoint remain unchanged; explicit engine URLs take precedence.
- Enterprise Prometheus engine scrape job discovers the engine's metrics port and retains `kubex_.*` metrics with workload labels.

### Changed
- Widen the GPU metric filter from `kubex_gpu_container_.*` to `kubex_gpu_.*` to retain all Kubex GPU metrics.

### Fixed
- Reject Autotuner configurations without the stack engine. Engine 1.21.1 requires kubex-crds >= 1.21.1 and supports LocalProactivePolicy.
- Reject missing or blank `container-optimization-data-forwarder.config.clusters[0].name` when the engine is enabled.
- Reject a missing `kubex-autotuner.enabled` key with upgrade guidance, while allowing explicit `false`.
- Reject empty or whitespace-only engine Prometheus URL overrides when Autotuner Prometheus is disabled or no managed Prometheus provider is enabled.
- Enable the stack engine's OpenShift mode so SCC admission can assign its UID/GID.

### Upgrade notes
- For upgrades from 1.1.53, retry the original upgrade command with `--reset-then-reuse-values` instead of `--reuse-values`. Reusing old defaults omits `kubex-autotuner.enabled` and can unintentionally enable Autotuner's nested engine and GPU exporter through subchart defaults. Helm validates dependency schemas before running templates, so the nested engine's cluster-name schema error can appear before the helper's upgrade guidance.
- On OpenShift, when the engine and its generated GlobalConfiguration are enabled without Autotuner Prometheus, explicitly set `kubex-automation-engine.globalConfiguration.prometheus.url` to a reachable Prometheus endpoint. The old engine default targeted a nonexistent Service.

---

## [1.1.53] - 2026-12-15

### Changed
- Updated kubex-connector dependency to 1.20.0.
- Updated kubex-ai-cdi dependency to 1.20.0.
---

## [1.1.52] - 2026-12-15

### Changed
- Set `fullnameOverride` to `kubex-kube-state-metrics` and `kubex-prometheus-node-exporter` for the bundled `kube-state-metrics` and `prometheus-node-exporter` subcharts so Prometheus scraping works regardless of the Helm release name.
- Updated the README release name limitation to document the remaining Kubernetes naming format and length constraints instead of requiring the fixed `kubex` release name.

### Upgrade notes
- Releases installed with the standard `kubex` release name have no resource name changes.
- Existing releases installed under a custom release name (other than `kubex`, `densify`, or `kubex-automation-stack`) will keep the previous exporter names—and continue failing scrape matching—if upgraded with `--reuse-values`. Upgrade with `--reset-then-reuse-values`, or explicitly set `prometheus.kube-state-metrics.fullnameOverride=kubex-kube-state-metrics` and `prometheus.prometheus-node-exporter.fullnameOverride=kubex-prometheus-node-exporter`.
- Existing releases installed under a non-`kubex` release name (such as `densify` or `kubex-automation-stack`) upgrading without `--reuse-values` (or with `--reset-then-reuse-values`) will recreate `kube-state-metrics` and `prometheus-node-exporter` workloads, Services, ServiceAccounts, and RBAC resources under the `kubex-*` names. Because `prometheus-node-exporter` uses `hostNetwork: true` on port `9191`, brief port-bind contention may occur during DaemonSet cutover.
- If another Helm release in the cluster (even in a different namespace, such as a standalone `kube-state-metrics` release named `kubex`) already owns the cluster-scoped `kubex-kube-state-metrics` `ClusterRole` and `ClusterRoleBinding`, or if custom RBAC references the previous `<release>-*` ServiceAccount names, upgrading a `densify` or `kubex-automation-stack` release will fail ownership validation or break RBAC bindings. Update those references, or preserve the previous names by setting `prometheus.kube-state-metrics.fullnameOverride=""` (and `prometheus.prometheus-node-exporter.fullnameOverride=""` if needed).

---

## [1.1.51] - 2026-12-15

### Changed
- Updated container-optimization-data-forwarder dependency to 4.0.22.
- Updated kubex-automation-engine dependency to 1.21.1.
- Updated gpu-process-exporter dependency to 1.1.12.
- Updated node-labeler dependency to 0.1.4.
---

## [1.1.50] - 2026-12-07

### Changed
- Removed the requirement for the Kubex instance hostname to end with `.kubex.ai` or `.densify.com`. A non-empty hostname is still required.

---

## [1.1.49] - 2026-12-02

### Changed
- Updated kubex-connector dependency to 1.19.0.
- Updated kubex-ai-cdi dependency to 1.19.0.
- Updated kubex-automation-engine dependency to 1.20.0.

---

## [1.1.48] - 2026-12-02

### Changed
- Updated container-optimization-data-forwarder dependency to 4.0.21.

### Upgrade notes
- Kubex and proxy Secret mounts require collector image `4.9.1` or later. Update pinned or mirrored images before upgrading. When using the floating tag `4`, keep the pull policy at `Always` to avoid running a cached older image.

---

## [1.1.47] - 2026-12-01

### Changed
- Updated k8s-ephemeral-storage-metrics dependency to 1.22.2.
---

## [1.1.46] - 2026-11-30

### Changed
- Updated gpu-process-exporter dependency to 1.1.10.
---

## [1.1.45] - 2026-11-26

### Changed
- Updated kubex-connector dependency to 1.18.0.
- Updated kubex-ai-cdi dependency to 1.18.0.
- Updated kubex-automation-engine dependency to 1.19.0.
---

## [1.1.44] - 2026-11-26

### Changed
- Updated gpu-process-exporter dependency to 1.1.9.
---

## [1.1.43] - 2026-11-25

### Changed
- Updated container-optimization-data-forwarder dependency to 4.0.20.
---

## [1.1.42] - 2026-11-19

### Changed
- Updated container-optimization-data-forwarder dependency to 4.0.19.
---

## [1.1.41] - 2026-11-17

### Changed
- Beyla now tolerates all node taints (same as node exporter), so taints alone do not prevent survey coverage.
- Modified Beyla requests and limits for different cluster sizes.
- Updated Beyla chart dependency to 1.16.19.
---

## [1.1.40] - 2026-11-17

### Changed
- Updated gpu-process-exporter dependency to 1.1.8.
---

## [1.1.39] - 2026-11-13

### Changed
- Updated kubex-connector dependency to 1.16.0.
- Updated kubex-ai-cdi dependency to 1.16.0.
- Updated gpu-process-exporter dependency to 1.1.7.
---

## [1.1.38] - 2026-11-12

### Changed
- Updated kubex-connector dependency to 1.15.0.
- Updated kubex-ai-cdi dependency to 1.15.0.
---

## [1.1.37] - 2026-11-11

### Changed
- Updated gpu-process-exporter dependency to 1.1.6.
---

## [1.1.36] - 2026-11-09

### Changed
- Updated kubex-connector dependency to 1.14.0.
- Updated kubex-ai-cdi dependency to 1.14.0.
---

## [1.1.35] - 2026-11-09

### Changed
- Updated container-optimization-data-forwarder dependency to 4.0.18.
---

## [1.1.34] - 2026-11-06

### Changed
- Updated kubex-connector dependency to 1.13.0.
- Updated kubex-automation-engine dependency to 1.18.0.
---

## [1.1.33] - 2026-10-28

### Changed
- Updated kubex-automation-engine dependency to 1.17.0.
---

## [1.1.31] - 2026-10-26

### Changed
- The CDI subchart now creates its own ServiceAccount, ClusterRole and ClusterRoleBinding (`kubex-ai-cdi.rbac.enabled: true`, `kubex-ai-cdi.serviceAccount.create: true`). The stack no longer renders a separate CDI ClusterRole, so the stack and the CDI chart share one permission list. Resource names are unchanged (`kubex-ai-cdi-sa`, `<release>-ai-cdi-reader`).
- Removed `rbac.permissions.cdi` from the values. Set CDI permissions under `kubex-ai-cdi.rbac.permissions` instead.
- The OpenShift-specific CDI RBAC groups stay gated on OpenShift mode: `values-openshift.yaml` sets `kubex-ai-cdi.openshift.enabled: true`.
- Extra CDI ClusterRole rules can be added with `kubex-ai-cdi.rbac.additionalRules`, which is rendered with `tpl`.
- Updated kubex-ai-cdi dependency to 1.13.0, which enables the non-sensitive RBAC groups by default and adds the `openshift.enabled` switch and templated `rbac.additionalRules`.

---

## [1.1.30] - 2026-10-23

### Changed
- Updated kubex-connector dependency to 1.12.0.
- Updated kubex-ai-cdi dependency to 1.12.0.

---

## [1.1.29] - 2026-10-23

### Changed
- Updated prometheus dependency to 29.37.2.
- Updated beyla dependency to 1.16.16.

---

## [1.1.28] - 2026-10-23

### Changed
- Updated gpu-process-exporter dependency to 1.1.5.
- Updated node-labeler dependency to 0.1.3.

---

## [1.1.27] - 2026-10-22

### Changed
- Updated kubex-automation-engine dependency to 1.16.1.
- Updated kubex-connector dependency to 1.11.1 (relay uses automation-gateway 1.9) and kubex-ai-cdi to 1.11.0.

---

## [1.1.26] - 2026-10-22

### Changed
- Updated kubex-automation-engine dependency to 1.16.0.

---

## [1.1.25] - 2026-10-15

### Fixed
- OpenShift: the Beyla and GPU process exporter SCCs can now be used by their service accounts (the chart now creates the required ClusterRoles).
- OpenShift: the GPU process exporter SCC `volumes` list is now sorted, avoiding an ArgoCD OutOfSync diff.

### Changed
- Updated kubex-connector and kubex-ai-cdi dependencies to 1.9.0.

---

## [1.1.24] - 2026-10-15

### Changed
- Updated kubex-connector and kubex-ai-cdi dependencies to 1.7.0.

---

## [1.1.23] - 2026-10-12

### Fixed
- Set `userNamespaceLevel: AllowHostLevel` on the GPU process exporter and Beyla OpenShift SCCs to prevent permanent ArgoCD OutOfSync status.

---

## [1.1.22] - 2026-10-09

### Changed
- Updated kubex-automation-engine dependency to 1.15.2.

---

## [1.1.21] - 2026-10-08

### Changed
- Updated kubex-automation-engine dependency to 1.15.1.

---

## [1.1.20] - 2026-09-29

### Fixed
- Retain Prometheus targets for the `kubex-automation-stack` release name.

---

## [1.1.19] - 2026-09-28

### Changed
- Allow node-exporter to schedule on nodes with any taint.

---

## [1.1.18] - 2026-09-24

### Changed
- Updated kubex-connector and kubex-ai-cdi dependencies to 1.6.0.

---

## [1.1.17] - 2026-09-23

### Changed
- Updated kubex-automation-engine dependency to 1.14.0.

---

## [1.1.16] - 2026-09-17

### Changed
- Updated kubex-connector and kubex-ai-cdi dependencies to 1.5.0.

---

## [1.1.15] - 2026-09-16

### Changed
- Updated kubex-automation-engine dependency to 1.13.2.

---

## [1.1.14] - 2026-09-15

### Changed
- Updated kubex-automation-engine dependency to 1.13.1.

---

## [1.1.13] - 2026-09-14

### Changed
- Updated kubex-automation-engine dependency to 1.13.0.

---

## [1.1.12] - 2026-09-11

### Changed
- Fixed the JVM regex to accommodate an additional metric.

---

## [1.1.11] - 2026-09-10

### Changed
- Added app-specific scrape configs for JVM and vLLM workloads.

---

## [1.1.10] - 2026-09-10

### Changed
- Added cluster-size resource settings for k8s-ephemeral-storage-metrics.
- Updated kubex-connector dependency to 1.4.0.
- Updated kubex-ai-cdi dependency to 1.4.0.
- Updated kubex-automation-engine dependency to 1.12.0.

---

## [1.1.9] - 2026-09-10

### Changed
- Fixed default subchart names so release resources no longer use `kubex-kubex-*` names.
- Changed the default stack-managed CDI ClusterRole and ClusterRoleBinding suffix to `ai-cdi-reader`.

---

## [1.1.8] - 2026-09-01

### Changed
- Enabled the stack-managed connector and CDI components by default.

---

## [1.1.7] - 2026-08-31

### Changed
- Updated gpu-process-exporter dependency to 1.1.4.

---

## [1.1.6] - 2026-08-28

### Changed
- Updated kubex-automation-engine dependency to 1.11.2.

---

## [1.1.5] - 2026-08-27

### Changed
- Updated kubex-automation-engine dependency to 1.11.1.

---

## [1.1.3] - 2026-08-20

### Changed
- Updated kubex-connector dependency to 1.2.0.
- Updated kubex-ai-cdi dependency to 1.2.0.

---

## [1.1.2] - 2026-08-20

### Changed
- Updated kubex-automation-engine dependency to 1.11.0.

---

## [1.1.1] - 2026-08-20

### Changed
- Updated gpu-process-exporter dependency to 1.1.2.

---

## [1.1.0] - 2026-08-19

### Added
- Added documentation for custom container CPU and memory metrics
- Added optional kubex-automation-engine as a dependency for automated workload rightsizing
  - Disabled by default to maintain backward compatibility with existing standalone installations
  - Shares Kubex credentials with the automation engine
  - Shares cluster configuration (cluster name and Kubex instance URL) with other stack components
  - Sources automation-engine `CLUSTER_NAME` from the stack-managed runtime ConfigMap via `kubex.clusterNameFrom`
- Added comprehensive documentation for enabling and configuring the automation engine
- Updated README with installation instructions and migration guidance

### Changed
- Added the URL configuration required for kubex-automation-engine compatibility
- Renamed the stack runtime ConfigMap from `kubex-connector-runtime` to `kubex-stack-runtime`
- Updated stack-managed connector, CDI, and automation-engine defaults to consume `kubex-stack-runtime`
- Removed the YAML anchor requirement from `values-edit.yaml` and README for automation-engine enablement

## [1.0.22] - 2026-08-12

### Added
- Added optional connector and CDI support to the stack
- Added stack-managed CDI access and shared cluster identity configuration

### Changed
- Updated connector and CDI dependencies to 1.1.1
- Added connector, relay, and CDI resource sizing to each cluster-size values overlay
- Updated OpenShift support for the connector and CDI components


## [1.0.20] - 2026-08-07

### Changed
- Updated Prometheus chart dependency from v29.14.0 to v29.21.0
- Updated Beyla chart dependency from v1.16.8 to v1.16.10
- Updated gpu-process-exporter dependency from v1.1.0 to v1.1.1
  - Updated values schema to include new scheduling configuration options

## [1.0.19] - 2026-07-14

### Added
- Added RBAC Guide documentation for all components installed in the helm chart

### Changed
- Added `kubernetes.io/os: linux` node selector requirement to all components
  - Applied to gpu-process-exporter, node-labeler, container-optimization-data-forwarder, kube-state-metrics, prometheus components, beyla, and k8s-ephemeral-storage-metrics
- Updated gpu-process-exporter dependency from v1.0.0 to v1.1.0
  - Moved `nvidia.com/gpu.present` node selector from hard-coded template to configurable `values.yaml` default
  - Added configurable `tolerations`, `affinity`, and `topologySpreadConstraints` scheduling options
  - Allows users to customize node selector behavior while maintaining GPU node targeting by default

## [1.0.18] - 2026-07-03

### Security
- Updated k8s-ephemeral-storage-metrics dependency to v1.21.0 to resolve CVE-2026-39821

### Changed
- Updated Prometheus chart dependency to v29.14.0

## [1.0.17] - 2026-06-23

### Changed
- Upgraded Prometheus chart dependency to v29.13.0 to overcome KSM sharding issues with v2.19.0

## [1.0.16] - 2026-06-11

### Added
- Added Grafana repository

## [1.0.15] - 2026-06-11

### Added
- Added Beyla as subchart
- Enabled ephemeral storage exporter by default

## [1.0.14] - 2026-06-04

### Added
- Added GPU recording rules for SM utilization metrics

## [1.0.13] - 2026-06-04

### Added
- Added support for native sidecar containers (init containers) in metrics collection
- Added Beyla to metrics scrape endpoints
- Updated ephemeral storage metrics regex

## [1.0.12] - 2026-05-20

### Fixed
- Fixed chart dependencies
- Fixed upgrade path
- Fixed README

## [1.0.11] - 2026-05-08

### Added
- Added gpu-process-exporter chart

### Changed
- Changed logos

## [1.0.10] - 2026-05-08

### Fixed
- Closed remaining metrics review items
- Simplified controller metrics relabeling

## [1.0.9] - 2026-05-07

### Added
- Added OCI artifacts support

### Fixed
- Fixed linting issues
- Aligned controller scrape with validated defaults
- Made controller scrape path explicit
- Enforced controller metrics port explicitly
- Tightened controller metrics scraping
- Scoped controller metrics scrape by service

### Documentation
- Clarified controller scrape contract
- Clarified controller metrics scrape behavior and intent

## [1.0.8] - 2026-04-17

### Added
- Allowed controller metrics scraping

### Fixed
- Restored shared scrape labels
- Deduplicated shared endpointslice relabels
- Pinned controller metrics scrape to HTTP
- Made controller metrics scrape explicit HTTP
- Dedicated controller metrics scrape
- Kept controller metrics samples
- Tightened controller metrics allowlist
- Dropped webhook from metrics allowlist

## [1.0.7] - 2026-04-16

### Changed
- Updated kubex-automation-stack dependencies
- Updated k8s-ephemeral-storage-metrics dependency to v1.20.1
- Updated helm lock with new chart version

## [1.0.6] - 2026-03-20

### Added
- Added OpenShift support to kubex-automation-stack
- Added OpenShift overlay install guidance

### Changed
- Updated container optimization data forwarder image
- Aligned kubex-automation-stack OpenShift values and docs

### Documentation
- Updated README to add steps on enabling workload monitoring in OpenShift

## [1.0.5] - 2026-03-19

### Added
- Created values-xsmall.yaml for small k8s clusters

### Changed
- Updated cluster size table in README
- Updated container range for small k8s clusters

## [1.0.4] - 2026-02-20

### Added
- Added ephemeral storage metrics to kubex-automation-stack
- Added Prometheus scrape job for k8s ephemeral storage metrics

### Changed
- Updated k8s-ephemeral-storage-metrics to v1.20.0
- Updated Prometheus relabeling to scrape k8s ephemeral storage metrics

### Fixed
- Resolved README merge markers and clarified subchart descriptions

## [1.0.3] - 2026-02-19

### Added
- Added node-labeler subchart (disabled by default)
- Added events permissions to clusterrole

### Changed
- Bumped kubex chart versions for automation stack

## [1.0.2] - 2026-01-29

### Changed
- Updated chart dependencies
- Updated chart versions

### Fixed
- Applied various fixes during rebranding

## [1.0.1] - 2025-11-27

### Changed
- Rebranded from Densify to Kubex across all chart components
- Updated branding assets and references

## [1.0.0] - 2025-11-05

### Added
- Improved Kubex Data Collector Helm support
- Values file consolidation
- Support for kubex-automation-controller chart installation

### Changed
- Overrode prometheus-node-exporter scheduling defaults

## [0.9.0] - 2025-01-09

### Changed
- Renamed to Kubex Collection Stack (from Densify Collection Stack)

---

## Component Dependencies

The kubex-automation-stack chart includes the following subcharts:

- **container-optimization-data-forwarder** (v4.x.x) - Data forwarding component
- **prometheus** (v29.x.x) - Metrics collection (conditional: `stack.prometheus.deploy`)
- **beyla** (v1.x.x) - Application observability (conditional: `beyla.enabled`)
- **k8s-ephemeral-storage-metrics** (v1.x.x) - Ephemeral storage metrics (conditional: `k8s-ephemeral-storage-metrics.enabled`)
- **gpu-process-exporter** (v1.x.x) - GPU metrics export (conditional: `gpu-process-exporter.enabled`)
- **node-labeler** (v0.x.x) - Node labeling automation (conditional: `node-labeler.enabled`)

## Support

For issues and questions, contact support@kubex.ai

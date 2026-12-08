# Changelog

All notable changes to the k8s-ephemeral-storage-metrics Helm chart will be documented in this file.

## [1.22.2] - 2026-12-01

### Changed

- Updated the exporter image and app version to `1.22.2`.

### Exporter release notes for 1.22.2

#### Added

- Expose `k8s_ephemeral_storage_metrics_build_info` with the release version and Git revision.

#### Changed

- Sync exporter changes from upstream `1.21.5` and update to Go `1.27.4`.
- Calculate container and `emptyDir` limit percentages directly from bytes and allow readings above 100%.
- Update GitHub Actions and pin actions to release commits.

#### Fixed

- Keep lookup and eviction separate for same-named pods in different namespaces.
- Include native sidecars in container storage limit and volume metrics.
- Use the target architecture for the runtime image.

---

## [1.22.1] - 2026-08-05

### Changed
- Bumped chart version to 1.22.1 and appVersion to 1.22.1

---

## [1.22.0] - 2026-08-05

### Added
- Dedicated readiness endpoint support for more reliable health checks
- Exposed upstream runtime configuration options for improved observability and control

### Changed
- Replaced legacy garbage collection settings with scrape-driven eviction for better performance
- Increased readiness probe timeout from 1s to 30s for more reliable startup detection
- Updated image to v1.22.0

---

## [1.21.0] - 2026-07-03

### Changed
- Bumped chart and image version to 1.21.0

---

## [1.20.2] - 2026-05-07

### Added
- Published chart as OCI artifact to GitHub Container Registry (GHCR) with Cosign signing for enhanced security and verification

### Changed
- Updated Helm publishing workflow to support OCI registry push and artifact signing

---

## [1.20.1] - 2026-04-16

### Added
- Configurable liveness and readiness probes for the metrics container
- Support for `replicaCount` when deploy_type is Deployment
- Deployment strategy configuration (`deploymentStrategy`)
- DaemonSet update strategy configuration (`daemonSetUpdateStrategy`)
- `pprofPort` configuration for pprof endpoint when pprof is enabled (default: 6060)
- `envFrom` support for injecting environment variables from ConfigMaps and Secrets
- `extraEnv` support for additional environment variables
- `topologySpreadConstraints` for pod assignment control
- `terminationGracePeriodSeconds` configuration (default: 30)

### Changed
- Enhanced configurability across deployment modes to support more complex scheduling and operational requirements

---

## [1.20.0] - 2026-02-20

### Added
- Initial release of k8s-ephemeral-storage-metrics Helm chart
- Support for Deployment or DaemonSet deployment types
- Ephemeral storage metrics collection including:
  - Container-level metrics: rootfs usage, logs usage, volume usage, and limit percentages
  - Pod-level metrics: ephemeral byte usage and inode usage
  - Node-level metrics: available storage, capacity, and usage percentage
- Configurable polling interval and node concurrency
- Optional kubelet scraping mode (alternative to kube-api)
- Garbage collection support for metrics with configurable interval and batch size
- Prometheus ServiceMonitor integration
- Optional PrometheusRules for ephemeral storage alerts
- RBAC configuration with service account support
- Security contexts following Kubernetes best practices (runAsNonRoot, RuntimeDefault seccomp profile)
- Pprof support for performance profiling
- Configurable resource requests/limits, node selectors, affinity, and tolerations
- Image defaults to `docker.io/densify/k8s-ephemeral-storage-metrics:1.20.0`

# Changelog

All notable changes to the container-optimization-data-forwarder Helm chart will be documented in this file.

## [4.0.22] - 2026-12-14

### Added
- Added configurable `affinity` and `priorityClassName` to the Job and CronJob pod templates.

---

## [4.0.21] - 2026-12-02

### Changed
- Updated the pinned data collection image tag to `4.9.1`.
- The Job and CronJob now mount the Kubex and proxy credential Secrets as read-only files under `/home/densify/.forwarder/`. The existing environment variables carry file paths instead of credential values. Secret names and required keys are unchanged.
- All chart-defined Secret volumes request file mode `0400`. Kubernetes adds group read when applying the pod's `fsGroup`, giving non-root containers access with effective mode `0440`.

### Upgrade notes
- Kubex and proxy Secret mounts require collector image `4.9.1` or later. Update pinned or mirrored images before upgrading. When using the floating tag `4`, keep the pull policy at `Always` to avoid running a cached older image.

---

## [4.0.20] - 2026-11-25

### Changed
- Updated the pinned data collection image tag to `4.9.0`.
- Added collection of OpenShift `DeploymentConfig` settings and metrics, including workload ownership through `ReplicationController`.
- Improved current replica counts for second-level workload owners and kept same-named owners of different kinds separate.

---

## [4.0.19] - 2026-11-19

### Changed
- Updated the pinned data collection image tag to `4.8.2`.
- Fixed NVIDIA DCGM GPU queries to accept both the new `hostname` label and the legacy `Hostname` label.

---

## [4.0.18] - 2026-11-09

### Added
- Added support for pinning the data collection image to `4.8.1` with `images.dataCollection.useFloatingTag: false`. The floating tag `4` remains the default, and an explicit `images.dataCollection.tag` overrides either choice.
- Exposed the Kubex host, tenant ID, and cluster name in the ConfigMap for stack integrations.

### Changed
- Changed the default pull policy for the Azure token, Google OAuth token, and Prometheus readiness images to `Always`.
- Fixed compatibility with the legacy metric label scheme.

---

## [4.0.17] - 2026-05-19

### Changed
- Updated the chart icon to the Kubex landscape logo.

---

## [4.0.16] - 2026-05-07

### Added
- Published the chart to GitHub Container Registry (GHCR) as an OCI artifact signed with Cosign.

---

## [4.0.15] - 2026-04-17

### Added
- Added per-image repository, tag, and pull policy settings under `images`. Existing image overrides and the legacy `pullPolicy` still take precedence when set.

---

## [4.0.14] - 2026-01-29

### Added
- Added configurable `extraLabels` and `extraAnnotations` to Job and CronJob resources and their pod templates.
- Added support for setting `cronJob.concurrencyPolicy`.

### Changed
- Set the `app.kubernetes.io/name` label on Jobs and CronJobs to the fully qualified chart name.
- Simplified ARM64 setup so it no longer needs a separate `values-arm64.yaml` file.
- Rebranded the chart as Kubex Data Collector.

---

## [4.0.13] - 2026-01-21

### Added
- Added `assignedUIDs` so OpenShift can assign pod user and group IDs while retaining the non-root requirement.
- Added `cronJob.backoffLimit` to configure retries for both the one-time Job and scheduled Jobs.

### Changed
- Changed the default `nameOverride` from `densify-forwarder` to `kubex-forwarder`.

---

## [4.0.12] - 2025-11-26

### Added
- Added Google Cloud Managed Service for Prometheus authentication through GKE credentials or a service account key stored in a Secret.
- Added configurable `topologySpreadConstraints` for Job and CronJob pods.

---

## [4.0.11] - 2025-11-05

### Added
- Added optional CronJob history limits for successful and failed Jobs, plus `cronJob.ttlSecondsAfterFinished` for both scheduled and one-time Jobs.

---

## [4.0.10] - 2025-07-23

### Fixed
- Removed the hard-coded Linux/AMD64 node selector. The Job and CronJob now use `nodeSelector` only when configured, allowing ARM64 scheduling.

---

## [4.0.9] - 2025-07-23

### Fixed
- Changed the default `tolerations` value to an empty list to match the Kubernetes field type.

---

## [4.0.8] - 2025-07-16

### Fixed
- Moved the one-time Job's upgrade hook from `pre-upgrade` to `post-upgrade`.

---

## [4.0.7] - 2025-07-16

### Fixed
- Moved the one-time Job's install hook from `pre-install` to `post-install`.

---

## [4.0.6] - 2025-07-15

### Added
- Added `pre-install` and `pre-upgrade` Helm hooks for the one-time Job so it can run on upgrades.

---

## [4.0.5] - 2025-07-08

### Security
- Hardened Job and CronJob pods with non-root execution and the `RuntimeDefault` seccomp profile. Containers use read-only root filesystems, disallow privilege escalation, and drop all Linux capabilities.

---

## [4.0.4] - 2025-04-29

### Added
- Added `job.enable` to control whether Helm creates the one-time Job.
- Added `imageCheckPrometheusReady` to configure the Prometheus readiness init container image.

---

## [4.0.3] - 2025-01-03

### Added
- Added `job.checkPrometheusReady` to run an init container that waits for the Prometheus port to accept connections before starting the one-time Job.

---

## [4.0.2] - 2024-12-23

### Changed
- Removed placeholder defaults for the Densify and Prometheus hosts, leaving both values for users to supply.

---

## [4.0.1] - 2024-08-28

### Added
- Added `config.prometheus.CaCertSecretName` to mount an external Prometheus CA certificate from a Secret.

### Changed
- Disabled RBAC and service account creation by default. When using a service account, the chart defaults to its mounted token and CA certificate.

---

## [4.0.0] - 2024-05-31

### Added
- Added support for collecting from multiple clusters using Prometheus label selectors.
- Added authentication support for Azure Monitor Managed Prometheus and Amazon Managed Service for Prometheus.

### Changed
- Updated the forwarder image to major version `4`.
- Restructured chart values for the forwarder, Prometheus, and collection settings. Existing overrides need to use the new values layout.
- Moved `cronJob.schedule` to the top level and changed the default to five minutes past each hour.

---

## [3.0.0] - 2023-05-01

### Changed
- Updated the forwarder image tag to `3`.

---

## [2.2.0] - 2022-01-05

### Changed
- Switched the CronJob from `batch/v1beta1` to the stable `batch/v1` API.

---

## [2.1.0] - 2021-06-09

### Added
- Added `config.prometheus.nodeGroupList` to configure which Prometheus labels identify node groups.
- Added support for using an existing service account by name.

### Changed
- Reworked RBAC settings around `rbac.create`, `serviceAccount.create`, and `serviceAccount.name`.

---

## [2.0.0] - 2020-11-05

### Changed
- Upgraded the chart metadata to Helm `apiVersion: v2`.
- Made creation and naming of the ServiceAccount, ClusterRole, and ClusterRoleBinding independently configurable.

---

## [1.0.2] - 2020-10-30

### Added
- Initial Helm chart for the Densify Container Optimization Data Forwarder, with a one-time Job and an hourly CronJob.

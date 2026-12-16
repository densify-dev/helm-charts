
# Changelog

All notable changes to the Kubex AI CDI Helm chart will be documented in this file.

## [Unreleased]

### Added
- Optional pod `affinity`, `priorityClassName`, and `topologySpreadConstraints` scheduling controls.

---

## [1.16.0] - 2026-11-13

### Changed
- No functional changes. Image updated from 1.15.0 to 1.16.0.

---

## [1.15.0] - 2026-11-12

### Changed
- No functional changes. Image updated from 1.14.0 to 1.15.0.

---

## [1.14.0] - 2026-11-09

### Changed
- No functional changes. Image updated from 1.13.0 to 1.14.0.

---

## [1.13.0] - 2026-10-26

### Added
- `openshift.enabled` (default `false`) switches on the OpenShift-specific ClusterRole rules. The groups `openshift`, `openshiftApps`, `openshiftAutoscaling`, `openshiftConfig`, `openshiftOperator` and `openshiftMachineConfig` follow it unless a group sets `enabled` to `true` or `false` explicitly.
- ClusterRole read access (`get`, `list`) for the `config.openshift.io`, `operator.openshift.io` and `machineconfiguration.openshift.io` API groups (`openshiftConfig`, `openshiftOperator`, `openshiftMachineConfig`) and for CustomResourceDefinitions (`customResourceDefinitions`, on by default).
- `rbac.additionalRules` appends extra rules to the ClusterRole. It accepts a list or a string, and a string is rendered as a Helm template.

### Changed
- These ClusterRole permission groups are now on by default (read-only: `get`, `list`): `kedaHTTP`, `kedaEventing`, `vpaCheckpoints`, `serviceAccounts`, `knativeServing`, `knativeAutoscaling`, `knativeNetworking`, `prometheusObjects`, `storageCore`, `storage`, `clusterAPI`, `clusterAPIExperimental`, `karpenter` and `karpenterAWS`. Set a group's `enabled` to `false` to remove it. `kedaAuthentication` stays off because it can reference credential Secrets.
- `openshiftApps` (previously on by default) now follows `openshift.enabled`, so clusters that are not OpenShift no longer get that rule.
- Image updated from 1.12.0 to 1.13.0.

---

## [1.12.0] - 2026-10-23

### Changed
- No functional changes. Image updated from 1.11.0 to 1.12.0.

---

## [1.11.0] - 2026-10-22

### Changed
- No functional changes. Image updated from 1.9.0 to 1.11.0.

---

## [1.9.0] - 2026-10-20

### Added
- ClusterRole read access (`get`, `list`) for the Cluster API Karpenter node classes (`karpenterClusterAPI`, on by default).

### Changed
- `karpenterAzure` is now on by default.
- The `kubexCRDs` group now also covers `clustercompactionpolicies`, `clustergpureactivepolicies`, `clusterobjectpatches`, `containerargspolicies`, `gpureactivepolicies` and `objectpatches`.
- Image updated from 1.7.0 to 1.9.0.

---

## [1.7.0] - 2026-10-15

### Added
- 21 new ClusterRole permission groups, all read-only (`get`, `list`). On by default: `hpa`, `keda`, `vpa`, `disruptionBudgets`, `priorityClasses`, `endpointSlices` and `apiServices`. Off by default: `kedaAuthentication`, `kedaHTTP`, `kedaEventing`, `vpaCheckpoints`, `serviceAccounts`, `knativeServing`, `knativeAutoscaling`, `knativeNetworking`, `prometheusObjects`, `storageCore`, `storage`, `clusterAPI`, `clusterAPIExperimental` and `openshiftAutoscaling`. Each group is controlled by `rbac.permissions.<group>.enabled`.

### Changed
- Image updated from 1.6.0 to 1.7.0.

---

## [1.6.0] - 2026-09-24

### Added
- `nodeSelector` sets the CDI pod's node selector (default: none).

### Changed
- Image updated from 1.5.0 to 1.6.0.

---

## [1.5.0] - 2026-09-17

### Changed
- No functional changes. Image updated from 1.4.0 to 1.5.0.

---

## [1.4.0] - 2026-09-10

### Added
- `prometheus.url` sets the Prometheus URL the CDI uses (exported as `PROMETHEUS_URL`; default: not set).

### Changed
- Image updated from 1.2.0 to 1.4.0.

---

## [1.2.0] - 2026-08-20

### Added
- `imagePullSecrets` sets the image pull secrets of the CDI pod (default: none).

### Changed
- Image updated from 1.1.0 to 1.2.0.

---

## [1.1.1] - 2026-08-12

### Breaking
- **The CDI is no longer deployed unless `enabled: true` is set**: every template is now rendered only when `enabled` is `true`, and it defaults to `false`. Installing or upgrading the chart on its own without setting it deploys nothing, and an upgrade removes the existing CDI. The Kubex Automation Stack sets it through its own `kubex-ai-cdi.enabled` switch, so stack users are not affected.

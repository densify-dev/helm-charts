
# Changelog

All notable changes to the Kubex Connector Helm chart will be documented in this file.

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

### Changed
- No functional changes. Image updated from 1.12.0 to 1.13.0.

---

## [1.12.0] - 2026-10-23

### Changed
- No functional changes. Image updated from 1.11.0 to 1.12.0.

---

## [1.11.1] - 2026-10-22

### Changed
- Image updated from 1.9.0 to 1.11.0.
- The relay gateway image (`relay.image.tag`) is updated from 1.7 to 1.9.

---

## [1.9.0] - 2026-10-20

### Changed
- No functional changes. Image updated from 1.7.0 to 1.9.0.

---

## [1.7.0] - 2026-10-15

### Changed
- No functional changes. Image updated from 1.6.0 to 1.7.0.

---

## [1.6.0] - 2026-09-24

### Added
- `nodeSelector` sets the connector pod's node selector (default: none).

### Changed
- Image updated from 1.5.0 to 1.6.0.

---

## [1.5.0] - 2026-09-17

### Changed
- No functional changes. Image updated from 1.4.0 to 1.5.0.

---

## [1.4.0] - 2026-09-10

### Changed
- Image updated from 1.2.0 to 1.4.0.
- The relay gateway image (`relay.image.tag`) is updated from 1.5 to 1.7.

---

## [1.2.0] - 2026-08-20

### Added
- `imagePullSecrets` sets the image pull secrets of the connector pod (default: none).

### Changed
- Image updated from 1.1.0 to 1.2.0.

---

## [1.1.1] - 2026-08-12

### Breaking
- **The connector is no longer deployed unless `enabled: true` is set**: every template is now rendered only when `enabled` is `true`, and it defaults to `false`. Installing or upgrading the chart on its own without setting it deploys nothing, and an upgrade removes the existing connector. The Kubex Automation Stack sets it through its own `kubex-connector.enabled` switch, so stack users are not affected.

### Changed
- `forwarderConfigMap.name` now defaults to `kubex-connector-runtime` (previously empty).

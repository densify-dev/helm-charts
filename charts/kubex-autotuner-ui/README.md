# Kubex autotuner UI

Read-only cluster-wide GPU dashboard. Requires Kubernetes and an existing Prometheus with Kubex metrics. Default access is authenticated HTTP over a loopback-only port-forward. This chart installs neither Prometheus nor an Ingress.

## Install

The default image is `densify/autotuner-ui:<appVersion>`. Chart `version` and `appVersion` must match the release tag without its leading `v`. Verify successful image publication, both architecture scans and both SBOMs before installing. The image must support `AUTOTUNER_AUTH_TOKEN_FILE` and `-healthcheck`; older binaries are incompatible. Override `image.tag` to use another compatible release.

**Upgrade warning:** existing proxy installations must set `access.mode=proxy` before upgrading. Otherwise the new default removes their Service and binds the application to loopback.

```sh
helm upgrade --install autotuner ./charts/kubex-autotuner-ui \
  --namespace kubex --create-namespace \
  --set prometheus.url=http://kubex-prometheus-server.kubex.svc
kubectl -n kubex get secret autotuner-kubex-autotuner-ui-auth \
  -o jsonpath='{.data.AUTOTUNER_AUTH_TOKEN}' | base64 --decode; echo
kubectl -n kubex port-forward --address=127.0.0.1 deployment/autotuner-kubex-autotuner-ui 8080:8080
```

Retrieve the token only in a private terminal. Open http://127.0.0.1:8080 and enter it in the login form. For an external Secret, retrieve the same key from that Secret instead.

After chart publication, add the repository with `helm repo add kubex https://densify-dev.github.io/helm-charts/` and use `kubex/kubex-autotuner-ui` in place of the local chart path.

The application uses its pod's ServiceAccount. Do not supply a kubeconfig or KUBECONFIG/context overrides. The chart enables projected credentials; the default UID, GID and fsGroup are 65532. Standard projected ServiceAccount files are readable by that UID.

Important values:

| Value | Default |
| --- | --- |
| image.repository | densify/autotuner-ui |
| image.tag | Empty, uses Chart appVersion |
| access.mode | port-forward |
| image.pullPolicy | IfNotPresent |
| imagePullSecrets | [] |
| prometheus.url | http://kubex-prometheus-server.kubex.svc |
| replicaCount | 1 |
| auth.existingSecret | Empty, generate a managed Secret |
| serviceAccount.create | true |
| serviceAccount.name | Generated, required when create=false |
| service.port | 8080 |

Resource requests/limits, podSecurityContext and securityContext are configurable. Keep nonroot, read-only filesystem, dropped capabilities and RuntimeDefault seccomp settings unless your platform requires different values.

## Prometheus prerequisites

The UI uses one Prometheus endpoint, configured by `prometheus.url`. That endpoint must contain all required metrics and recording rules. The current default, `http://kubex-prometheus-server.kubex.svc`, has not been verified as a complete backend. Missing series or rules leave dashboard data unavailable; this documentation does not fix backend collection or rules.

Required series and labels, as queried in `internal/live`:

| Source | Required series | Labels used by the UI |
| --- | --- | --- |
| Autotuner engine | `kubex_local_proactive_target_gpus`, `kubex_local_proactive_compute_demand_gpus`, `kubex_local_proactive_memory_demand_bytes` | `namespace`, `workload_kind`, `workload_name`, `container`, `usage`, `policy`, `mode`; targets need both `usage="request"` and `usage="limit"`, and demands must match target policy/mode |
| GPU exporter | `kubex_gpu_container_memory_bytes`, `kubex_gpu_container_sm_utilization_percent_seconds_total`, `kubex_gpu_container_requests`, `kubex_gpu_container_limits` | `namespace`, `pod`, `container`, `container_id`; memory series also need `node` and `gpu_uuid` for device joins, and `gpu_model` for model display |
| GPU device inventory | `kubex_gpu_device_memory_total_bytes` | Matching `node` and `gpu_uuid`; the current join does not copy `gpu_model` from device inventory |

Policy history remains unknown because recording rules do not identify workload UIDs. Historical observed telemetry follows namespace, workload and container names within the requested range and Prometheus retention, including removed replicas, retired runtime container IDs and recreated same-name workloads. Pod selection uses controller-specific name patterns plus exact currently verified Pod names. KubeAI Models in `kubeai.org` support the v0.25.1 `model-{name}-{hash}-{random5}` Pod naming pattern, including generated-prefix truncation at 58 characters. AnalysisRun, StrimziPodSet and arbitrary grouped descendants have no universal Pod naming rule, so deleted-child history may be incomplete. Name matching does not verify ownership; overlapping or truncated names can be ambiguous. Current inventory, allocation, UID-backed ownership and provenance are unchanged. Historical vLLM estimates use each runtime's controller non-KV baseline, bytes-per-block conversion and cache configuration at that timestamp, before headroom. Recalculation or runtime replacement does not remove previously supported estimates. Missing or conflicting evidence leaves gaps, including older controllers without the baseline metric; current calibration never backfills history.

GPU memory joins device capacity on `node,gpu_uuid`. Aggregate coverage uses `kubex_gpu_container_requests` presence as expected membership, including zero-valued requests, and matches normalized runtime container IDs. Missing telemetry for an expected container leaves an aggregate gap. Containers absent from requests are excluded from expected membership, so complete exporter omissions cannot be detected. This is scrape-observed membership, not an exact running-container lifecycle log; normal Prometheus staleness and lookback apply. The UI requires neither cAdvisor nor kube-state-metrics. Preserve workload labels when scraping rather than replacing them with scrape-target labels, for example with `honor_labels` where appropriate.

If selecting the autotuner Prometheus proposed in [helm-charts PR #351](https://github.com/densify-dev/helm-charts/pull/351), that backend requires `kubex-autotuner.enabled=true`. Its availability and compatibility remain unverified. Before using it, verify engine scraping, all series above, exporter support for device memory and preserved workload labels. Do not assume PR #351 has landed. The default endpoint is unchanged; a complete default backend remains outstanding.

## Access modes

`access.mode=port-forward` binds to `127.0.0.1:8080` inside the pod and creates no Service. Direct Pod-IP access fails. Browser login, reload, API reads and logout use same-origin cookies over the HTTP port-forward. Cookies remain HttpOnly and SameSite=Strict but omit Secure only because the listener is loopback-bound.

Set `access.mode=proxy` to bind to `:8080` and create a ClusterIP Service. Point your existing HTTPS proxy at that Service on port 8080. Preserve the public Host header and serve at the origin root. Browser login/logout require same-origin requests. Network-bound instances require HTTPS and set Secure cookies. Host and forwarded headers never select a less secure cookie mode. Only these two access modes are accepted.

ClusterIP does not limit access to the proxy. Enforce backend restrictions with your existing network policies/firewalls. The proxy-to-app hop is unencrypted HTTP; protect that network or provide transport encryption outside this chart. Allow application egress to Kubernetes, Prometheus and DNS. Static assets are public. Exec probes run `/autotuner-ui -healthcheck`, which requests `http://127.0.0.1:8080/` with a two-second timeout and no proxy or redirects. They prove only process/assets availability, not Kubernetes or Prometheus connectivity.

The token is mounted read-only at `/var/run/secrets/autotuner-ui/token` with mode `0440` and the existing fsGroup. Only its file path enters the environment. OpenShift support is unverified and deferred; security defaults are unchanged. A file mount alone does not establish DIKI/STIG compliance.

The shared token grants cluster-wide dashboard visibility. RBAC permits namespace/Pod and ReplicaSet lists, supported controller get/list, LocalProactivePolicy lists, AutomationStrategy gets and a get of the `global-config` GlobalConfiguration. Controller and Pod reads can expose literal environment values even without Secret access. The pod has no Secret read or write permissions.

Discovery covers Deployment, StatefulSet, DaemonSet, Job, CronJob, Rollout, AnalysisRun, StrimziPodSet and KubeAI Model. GPU containers appear without a policy; CPU-only sidecars do not. Pod ownership resolves to the highest supported controller, with ReplicaSets used only for traversal. GPU templates allow discovery without Pods. Models are always assumed to need GPUs, including at zero replicas; without observations they have no container rows. Other workloads require GPU evidence, so zero-Pod AnalysisRuns may be absent. Standalone Pods and unsupported controllers are excluded. Missing optional CRDs are allowed, but permission errors are reported.

Discovery does not establish policy eligibility or recommendations. StrimziPodSet requires explicit policy scope selection. When supported child controllers merge into a higher owner, policy and recommendation identity can be ambiguous; these fields remain unknown rather than assuming the display owner is the policy owner. Recorded owner identity does not prove historical membership.

## Tokens, upgrades and GitOps

Helm generates one cryptographically random 64-character token on initial install. Upgrades reuse the managed Secret with `lookup`; an existing Secret with a missing or empty token fails rendering. The Helm operator needs permission to read that Secret, unlike the pod. API permission errors fail the operation.

The managed Secret stays in the release manifests and is deleted on uninstall. Reinstall creates a new token. Pod restarts do not rotate tokens. Avoid concurrent release operations.

Use `auth.existingSecret` for production. Plain `helm template` cannot look up cluster state and generates a new token on every render. GitOps render-and-apply systems must use an externally managed Secret:

```sh
helm upgrade --install autotuner ./charts/kubex-autotuner-ui -n kubex \
  --set auth.existingSecret=autotuner-auth
```

Create that Secret separately in the release namespace with key `AUTOTUNER_AUTH_TOKEN` and a strong random value. External Secret contents are outside this chart's manifests. This chart does not own, modify or delete external Secrets. Switching from managed to external mode removes the former managed Secret, so provision the external Secret first.

Generated Secrets appear in rendered manifests and Helm release records. Never log or commit those outputs. Retrieve tokens privately; NOTES prints only the retrieval command.

To rotate, update the selected Secret's `AUTOTUNER_AUTH_TOKEN` securely, then restart every replica:

```sh
kubectl -n kubex rollout restart deployment/autotuner-kubex-autotuner-ui
kubectl -n kubex rollout status deployment/autotuner-kubex-autotuner-ui
```

The application reads the token file only at startup. Projected volume updates do not reload authentication. Old sessions fail after every replica has restarted. Until then replicas can accept different credentials. A later Helm upgrade preserves the updated managed token. Helm rollback restores historical manifests, including the managed Secret; after a rotation, avoid rollback to revisions containing the old token or immediately reapply the new token and restart all replicas.

Switching managed/external Secret modes does not erase Helm release history. Historical managed revisions can restore old managed credentials or Secret references, even after switching to an external Secret.

## Release ordering and verification

Follow the [source release sequence](../../README.md#kubernetes-deployment-and-releases): prepare matching metadata on a release branch, review and merge the source PR, then tag the merged commit with that exact version. Main independently opens a scoped helm-charts PR. Merge that downstream PR only after the matching image publication, both Trivy scans and both SBOMs succeed. Recheck its default image against the successful release whenever PR contents change. Then verify downstream Pages/GHCR publication and OCI signing/verification, and test a fresh installation.

Beta and final tags require separately matching chart metadata. Build metadata is unsupported. Publication pushes images before scanning, so failure can leave a public image. Use a new version for fixes; never recreate final Git tags or overwrite published image tags. The scripts do not enforce tag immutability.

On a disposable cluster, verify distroless exec probes, nonroot reads of both managed and external token files, browser login/reload/protected reads/logout over port-forward, unauthenticated rejection, blocked Pod-IP access, HTTPS proxy authentication and rotation after every replica restarts. Frontend fetch mocks do not establish cookie behavior.

Helm references: [secure random generation](https://helm.sh/docs/chart_template_guide/function_list/#randalphanum-randalpha-randnumeric-and-randascii), [lookup and cluster access](https://helm.sh/docs/chart_template_guide/functions_and_pipelines/#using-the-lookup-function).

# Kubex autotuner UI

Read-only cluster-wide GPU dashboard. Requires Kubernetes, an existing Prometheus with Kubex metrics and an existing HTTPS reverse proxy. This chart installs neither Prometheus nor an Ingress.

## Install

Publish the image before installing. The default image tag follows Chart.yaml's appVersion; override it to select an available release.

```sh
helm upgrade --install autotuner ./charts/kubex-autotuner-ui \
  --namespace kubex --create-namespace \
  --set image.tag=0.1.0 \
  --set prometheus.url=http://kubex-prometheus-server.kubex.svc
kubectl -n kubex get secret autotuner-kubex-autotuner-ui-auth \
  -o jsonpath='{.data.AUTOTUNER_AUTH_TOKEN}' | base64 --decode; echo
```

After chart publication, use `densify/kubex-autotuner-ui` from the repository at https://densify-dev.github.io/helm-charts/.

The application uses its pod's ServiceAccount. Do not supply a kubeconfig or KUBECONFIG/context overrides. The chart enables projected credentials; the default UID, GID and fsGroup are 65532. Standard projected ServiceAccount files are readable by that UID.

Important values:

| Value | Default |
| --- | --- |
| image.repository | densify/autotuner-ui |
| image.tag | Chart appVersion |
| image.pullPolicy | IfNotPresent |
| imagePullSecrets | [] |
| prometheus.url | http://kubex-prometheus-server.kubex.svc |
| replicaCount | 1 |
| auth.existingSecret | Empty, generate a managed Secret |
| serviceAccount.create | true |
| serviceAccount.name | Generated, required when create=false |
| service.port | 8080 |

Resource requests/limits, podSecurityContext and securityContext are configurable. Keep nonroot, read-only filesystem, dropped capabilities and RuntimeDefault seccomp settings unless your platform requires different values.

## HTTPS and access

Point your existing HTTPS proxy at the chart's ClusterIP Service on port 8080. Preserve the public Host header and serve at the origin root. Browser login/logout require same-origin requests. Network-bound instances set Secure, HttpOnly, SameSite=Strict cookies; plain HTTP port-forwarding does not validate browser login.

ClusterIP does not limit access to the proxy. Enforce backend restrictions with your existing network policies/firewalls. The proxy-to-app hop is unencrypted HTTP; protect that network or provide transport encryption outside this chart. Allow application egress to Kubernetes, Prometheus and DNS. Static assets are public. Probes request `/` and prove only process/assets availability, not Kubernetes or Prometheus connectivity.

The shared token grants cluster-wide dashboard visibility. RBAC permits only namespace/pod lists, Deployment get/list, ReplicaSet lists, LocalProactivePolicy lists and AutomationStrategy gets. Pod/Deployment reads can expose literal environment values even without Secret access. The pod has no Secret read or write permissions.

## Tokens, upgrades and GitOps

Helm generates one cryptographically random 64-character token on initial install. Upgrades reuse the managed Secret with `lookup`; an existing Secret with a missing or empty token fails rendering. The Helm operator needs permission to read that Secret, unlike the pod. API permission errors fail the operation.

The managed Secret stays in the release manifests and is deleted on uninstall. Reinstall creates a new token. Pod restarts do not rotate tokens. Avoid concurrent release operations.

Plain `helm template` cannot look up cluster state and generates a new token on every render. GitOps render-and-apply systems must use an externally managed Secret:

```sh
helm upgrade --install autotuner ./charts/kubex-autotuner-ui -n kubex \
  --set auth.existingSecret=autotuner-auth
```

Create that Secret separately in the release namespace with key `AUTOTUNER_AUTH_TOKEN` and a strong random value. This chart does not own, modify or delete external Secrets. Switching from managed to external mode removes the former managed Secret, so provision the external Secret first.

Generated Secrets appear in rendered manifests and Helm release records. Never log or commit those outputs. Retrieve tokens privately; NOTES prints only the retrieval command.

To rotate, update the selected Secret's `AUTOTUNER_AUTH_TOKEN` securely, then restart every replica:

```sh
kubectl -n kubex rollout restart deployment/autotuner-kubex-autotuner-ui
kubectl -n kubex rollout status deployment/autotuner-kubex-autotuner-ui
```

Environment variables do not refresh on Secret updates. Old sessions fail after every replica has restarted. Until then replicas can accept different credentials. A later Helm upgrade preserves the updated managed token. Helm rollback restores historical manifests, including the managed Secret; after a rotation, avoid rollback to revisions containing the old token or immediately reapply the new token and restart all replicas.

Helm references: [secure random generation](https://helm.sh/docs/chart_template_guide/function_list/#randalphanum-randalpha-randnumeric-and-randascii), [lookup and cluster access](https://helm.sh/docs/chart_template_guide/functions_and_pipelines/#using-the-lookup-function).

#!/usr/bin/env bash
# Requires Helm 3.20.2, Python 3 and PyYAML. Run helm dependency build first.
set -euo pipefail
export STACK_CHART="$(cd "$(dirname "$0")/.." && pwd)"
python3 - <<'PY'
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

import yaml

chart = Path(os.environ["STACK_CHART"])
engine = "kubex-automation-engine"
autotuner = "kubex-autotuner"
external = "https://metrics.example:9443/api"
route_name = "kubex-stack-prometheus"
label = "kubex.ai/stack-prometheus"


def render(flags, release="kubex", namespace="validation", overlays=(), error=None, crd_skip=True):
    cmd = ["helm", "template", release, str(chart), "--namespace", namespace,
           "-f", str(chart / "values-edit.yaml")]
    for overlay in overlays:
        cmd += ["-f", str(chart / overlay)]
    if crd_skip:
        cmd += ["--set", f"{engine}.crdCheck.skip=true"]
    for flag in flags:
        cmd += ["--set-string" if ".prometheus.url=" in flag else "--set", flag]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if error:
        assert result.returncode and error in result.stderr, f"{flags}: expected {error}, got {result.stderr}"
        return
    assert result.returncode == 0, result.stderr
    resources = [r for r in yaml.safe_load_all(result.stdout) if r]
    identities = [(r["apiVersion"].split("/")[0] if "/" in r["apiVersion"] else "",
                   r["kind"], r["metadata"].get("namespace", namespace), r["metadata"]["name"])
                  for r in resources]
    assert len(identities) == len(set(identities)), "duplicate resource identities"
    return resources


def check(flags, enabled, provider, enterprise, auto, release, namespace, overlays, url=None):
    resources = render(flags, release, namespace, overlays)
    deployments = [r for r in resources if r["kind"] == "Deployment"]
    engines = [r for r in deployments
               if r["metadata"].get("labels", {}).get("app.kubernetes.io/name") == "automation-engine"]
    assert len(engines) == int(enabled), "stack must own exactly one engine when enabled"
    assert sum(r["kind"] == "DaemonSet" and r["metadata"]["name"] == "gpu-process-exporter"
               for r in resources) == 1, "stack must own one GPU exporter"
    configs = [r for r in resources if r["kind"] == "GlobalConfiguration"]
    assert len(configs) == int(enabled)
    if enabled:
        if "values-openshift.yaml" in overlays:
            pod = engines[0]["spec"]["template"]["spec"]
            contexts = [pod.get("securityContext", {})] + [
                c.get("securityContext", {}) for c in pod["containers"]]
            assert all(not {"runAsUser", "runAsGroup", "fsGroup"}.intersection(context)
                       for context in contexts), "OpenShift must assign engine UID/GID"
        assert configs[0]["spec"]["prometheus"]["url"] == (url or f"http://{route_name}")
        rules = [rule for r in resources if r["kind"] == "ClusterRole"
                 and r["metadata"].get("labels", {}).get("app.kubernetes.io/name") == "automation-engine"
                 for rule in r.get("rules", [])]
        for resource in ["localproactivepolicies", "localproactivepolicies/status", "localproactivepolicies/finalizers"]:
            assert any(resource in rule["resources"] for rule in rules), resource
    for r in resources:
        if (r["kind"] in ["Role", "ClusterRole"]
                and r["metadata"].get("labels", {}).get("app.kubernetes.io/name") == "automation-engine"):
            assert not any(p in rule.get("resources", []) for rule in r.get("rules", [])
                           for p in ["pods/log", "pods/exec"]), "KV access must be opt-in"
    routes = [r for r in resources if r["kind"] == "Service" and r["metadata"]["name"] == route_name]
    assert len(routes) == int(enabled and provider is not None), "missing or unbacked route"
    servers = [r for r in deployments if label in r["spec"]["template"]["metadata"].get("labels", {})]
    assert {r["spec"]["template"]["metadata"]["labels"][label] for r in servers} == (
        ({"enterprise"} if enterprise else set()) | ({"autotuner"} if auto else set()))
    services = {r["metadata"]["name"] for r in resources if r["kind"] == "Service"}
    assert ("kubex-prometheus-server" in services) == enterprise
    assert ("kubex-autotuner-prometheus-server" in services) == auto
    ui = [r for r in deployments
          if r["metadata"].get("labels", {}).get("app.kubernetes.io/name") == "kubex-autotuner-ui"]
    assert len(ui) == int(f"{autotuner}.enabled=true" in flags), "UI follows Autotuner, not Prometheus"
    assert "kubex-autotuner-ui" not in services, "port-forward UI must not expose a Service"
    if ui:
        args = ui[0]["spec"]["template"]["spec"]["containers"][0]["args"]
        assert args[args.index("-prometheus-url") + 1] == (
            external if ui_url_flag in flags else f"http://{route_name}")
        assert args[args.index("-listen") + 1] == "127.0.0.1:8080"
    if auto:
        prometheus = next(r for r in resources if r["kind"] == "ConfigMap"
                          and r["metadata"]["name"] == "kubex-autotuner-prometheus-server")
        scrape = yaml.safe_load(prometheus["data"]["prometheus.yml"])
        job = next(j for j in scrape["scrape_configs"] if j["job_name"] == "kubernetes-service-endpoints")
        assert job["kubernetes_sd_configs"] == [{"role": "endpointslice"}]
        keep = next(r for r in job["relabel_configs"] if r.get("action") == "keep")
        assert keep["source_labels"] == ["__meta_kubernetes_service_label_app_kubernetes_io_name",
                                         "__meta_kubernetes_endpointslice_port_name"]
        assert keep["regex"] == "(gpu-process-exporter|automation-engine|kubex-automation-engine);metrics"
        targets = [(r["metadata"]["labels"]["app.kubernetes.io/name"], p["name"])
                   for r in resources if r["kind"] == "Service"
                   and r["metadata"].get("labels", {}).get("app.kubernetes.io/name")
                   in ["automation-engine", "gpu-process-exporter"]
                   for p in r["spec"]["ports"]]
        assert {port for _, port in targets} == {"metrics", "gateway-metrics", "webhook"}
        assert {name for name, port in targets if port == "metrics"} == {
            "automation-engine", "gpu-process-exporter"}
        for name, port in targets:
            assert bool(re.fullmatch(keep["regex"], f"{name};{port}")) == (port == "metrics"), "scrape target mismatch"
    if enterprise:
        prometheus = next(r for r in resources if r["kind"] == "ConfigMap"
                          and r["metadata"]["name"] == "kubex-prometheus-server")
        scrape = yaml.safe_load(prometheus["data"]["prometheus.yml"])
        jobs = [j for j in scrape["scrape_configs"] if j["job_name"] == "kubex-automation-engine"]
        assert len(jobs) == 1, "Enterprise Prometheus must scrape engine metrics exactly once"
        job = jobs[0]
        assert job["honor_labels"] is True, "engine workload labels must survive scraping"
        assert job["kubernetes_sd_configs"] == [{"role": "endpointslice"}]
        assert job["relabel_configs"][1:] == [
            {"source_labels": [f"__meta_kubernetes_{source}"], "target_label": target}
            for source, target in [("namespace", "namespace"), ("pod_name", "pod"),
                                   ("service_name", "service"), ("pod_node_name", "node")]]
        keep = next(r for r in job["relabel_configs"] if r.get("action") == "keep")
        assert keep["source_labels"] == ["__meta_kubernetes_service_label_app_kubernetes_io_name",
                                         "__meta_kubernetes_endpointslice_port_name"]
        for name, port in [("automation-engine", "metrics"), ("kubex-automation-engine", "metrics"),
                           ("automation-engine", "gateway-metrics"), ("automation-engine", "webhook"),
                           ("gpu-process-exporter", "metrics")]:
            assert bool(re.fullmatch(keep["regex"], f"{name};{port}")) == (
                name in ["automation-engine", "kubex-automation-engine"] and port == "metrics")
        assert job["metric_relabel_configs"] == [
            {"source_labels": ["__name__"], "regex": "kubex_.*", "action": "keep"}]
    if routes:
        route = routes[0]
        assert route["metadata"]["namespace"] == namespace
        assert route["spec"]["ports"][0]["port"] == 80
        selector = route["spec"]["selector"]
        assert selector[label] == provider
        matches = [r for r in servers if all(r["spec"]["template"]["metadata"]["labels"].get(k) == v
                                             for k, v in selector.items())]
        assert len(matches) == 1, "route must select only its intended provider"
        assert matches[0]["metadata"].get("namespace", namespace) == namespace
        ports = [p["containerPort"] for c in matches[0]["spec"]["template"]["spec"]["containers"]
                 for p in c.get("ports", [])]
        assert route["spec"]["ports"][0]["targetPort"] == 9090 in ports
    forwarder = next(r for r in resources if r["kind"] == "ConfigMap"
                     and "config.yaml" in r.get("data", {}))
    config = yaml.safe_load(forwarder["data"]["config.yaml"])
    expected_host = "thanos-querier.openshift-monitoring.svc" if "values-openshift.yaml" in overlays else "kubex-prometheus-server"
    assert config["prometheus"]["url"]["host"] == expected_host, "forwarder endpoint changed"
    if enabled:
        pod = engines[0]["spec"]["template"]["spec"]
        cluster_env = next(env for c in pod["containers"] for env in c.get("env", [])
                           if env["name"] == "CLUSTER_NAME")
        ref = cluster_env["valueFrom"]["configMapKeyRef"]
        runtime = next(r for r in resources if r["kind"] == "ConfigMap"
                       and r["metadata"]["name"] == ref["name"]
                       and r["metadata"].get("namespace", namespace) == namespace)
        assert ref["key"] in runtime["data"], "engine cluster ConfigMap key missing"
        assert runtime["data"][ref["key"]] == config["clusters"][0]["name"], "engine/forwarder cluster mismatch"
        gateway = next(c for c in pod["containers"] if c["name"] == "automation-gateway")
        assert any(m["name"] == "densify-config" for m in gateway["volumeMounts"])
        secret_ref = next(v["secret"] for v in pod["volumes"] if v["name"] == "densify-config")
        secret = next(r for r in resources if r["kind"] == "Secret"
                      and r["metadata"]["name"] == secret_ref["secretName"]
                      and r["metadata"].get("namespace", namespace) == namespace)
        keys = set(secret.get("data", {})) | set(secret.get("stringData", {}))
        assert secret_ref["items"], "gateway must project credential keys"
        assert all(item["key"] in keys for item in secret_ref["items"]), "gateway Secret key missing"


e = f"{engine}.enabled=true"
a = f"{autotuner}.enabled=true"
no_enterprise = "stack.prometheus.deploy=false"
no_auto = f"{autotuner}.autotuner-prometheus.enabled=false"
url_flag = f"{engine}.globalConfiguration.prometheus.url={external}"
ui_url = f"{autotuner}.kubex-autotuner-ui.prometheus.url"
ui_url_flag = f"{ui_url}={external}"
no_ui = f"{autotuner}.kubex-autotuner-ui.enabled=false"
cases = [
    ([], False, None, True, False, None),
    ([e], True, "enterprise", True, False, None),
    ([e, a], True, "autotuner", True, True, None),
    ([e, a, no_enterprise], True, "autotuner", False, True, None),
    ([e, a, no_auto, url_flag], True, "enterprise", True, False, external),
    ([e, a, no_auto, no_enterprise, url_flag, ui_url_flag], True, None, False, False, external),
    ([e, no_enterprise, no_auto, url_flag], True, None, False, False, external),
    ([e, a, url_flag], True, "autotuner", True, True, external),
]
render([e, a, no_auto], error=f"{engine}.globalConfiguration.prometheus.url")
for overlays in [[], ["values-openshift.yaml"]]:
    render([e, no_enterprise], overlays=overlays,
           error=f"{engine}.globalConfiguration.prometheus.url")
    render([e, a, no_enterprise, no_auto], overlays=overlays,
           error=f"{engine}.globalConfiguration.prometheus.url")
    for engine_flags in [[url_flag], [f"{engine}.globalConfiguration.enabled=false"]]:
        flags = [e, a, no_enterprise, no_auto, *engine_flags]
        render(flags, overlays=overlays, error=ui_url)
        for ui_flags in [[ui_url_flag], [no_ui]]:
            resources = render([*flags, *ui_flags], overlays=overlays)
            uis = [r for r in resources if r["kind"] == "Deployment"
                   and r["metadata"].get("labels", {}).get("app.kubernetes.io/name") == "kubex-autotuner-ui"]
            assert len(uis) == int(no_ui not in ui_flags)
            if uis:
                args = uis[0]["spec"]["template"]["spec"]["containers"][0]["args"]
                assert args[args.index("-prometheus-url") + 1] == external
    for flags in [[e, no_enterprise, url_flag],
                  [e, no_enterprise, f"{engine}.globalConfiguration.enabled=false"],
                  [e, a, no_auto, ui_url_flag, f"{engine}.globalConfiguration.enabled=false"],
                  [e, a, no_auto, no_enterprise, ui_url_flag, f"{engine}.globalConfiguration.enabled=false"],
                  [no_enterprise]]:
        resources = render(flags, overlays=overlays)
        if f"{engine}.globalConfiguration.enabled=false" in flags:
            assert not any(r["kind"] == "GlobalConfiguration" for r in resources)
# The documented extraScrapeConfigs override must not remove the engine job.
with tempfile.TemporaryDirectory() as tmp:
    override = Path(tmp) / "extra-scrape.yaml"
    override.write_text(yaml.safe_dump({"prometheus": {"extraScrapeConfigs": '''
{{ include "kubex-automation-stack.appScrapeConfigs" . }}
- job_name: custom
  static_configs:
    - targets: ["localhost:9999"]
'''}}))
    check([], False, None, True, False, "kubex", "validation", [override])
count = 0
for release, namespace in [("kubex", "validation"), ("other", "other-validation")]:
    for size in [None, "xsmall", "small", "medium", "large"]:
        overlays = [f"values-{size}.yaml"] if size else []
        for flags, enabled, provider, enterprise, auto, url in cases:
            check(flags, enabled, provider, enterprise, auto, release, namespace, overlays, url)
            count += 1
        # OpenShift disables enterprise Prometheus. Supply external engine and UI URLs
        # when Autotuner Prometheus is absent, not the forwarder's Thanos URL.
        for flags, enabled, provider, enterprise, auto, url in cases:
            flags = [*flags]
            if enabled and not auto:
                flags.append(url_flag)
                url = external
                if a in flags:
                    flags.append(ui_url_flag)
            check(flags, enabled, "autotuner" if enabled and auto else None, False, auto,
                  release, namespace, [*overlays, "values-openshift.yaml"], url)
            count += 1
resources = render([e, a, f"{autotuner}.kubex-autotuner-ui.access.mode=proxy"])
ui = next(r for r in resources if r["kind"] == "Deployment" and r["metadata"]["name"] == "kubex-autotuner-ui")
args = ui["spec"]["template"]["spec"]["containers"][0]["args"]
assert args[args.index("-listen") + 1] == ":8080", "proxy UI must listen beyond pod loopback"
service = next(r for r in resources if r["kind"] == "Service" and r["metadata"]["name"] == "kubex-autotuner-ui")
assert service["spec"]["selector"], "proxy UI Service needs a selector"
assert all(ui["spec"]["template"]["metadata"]["labels"].get(k) == v
           for k, v in service["spec"]["selector"].items()), "proxy Service must select UI"
assert service["metadata"].get("namespace", "validation") == ui["metadata"].get("namespace", "validation")
assert service["spec"]["ports"][0]["name"] == service["spec"]["ports"][0]["targetPort"] == "http"
assert any(p["name"] == "http" and p["containerPort"] == 8080
           for c in ui["spec"]["template"]["spec"]["containers"] for p in c.get("ports", []))
render([a], error="kubex-autotuner.enabled=true requires kubex-automation-engine.enabled=true")
for component in [engine, "gpu-process-exporter"]:
    render([e, a, f"{autotuner}.{component}.enabled=true",
            f"{autotuner}.{engine}.kubex.clusterName=validation",
            f"{autotuner}.{engine}.crdCheck.skip=true"],
           error=f"kubex-autotuner.{component}.enabled")
render([e], crd_skip=False, error="requires kubex-crds >= 1.21.1")
render([e, f"{engine}.rbac.vllm.podExec.enabled=true",
        f"{engine}.rbac.vllm.podExec.allNamespaces=false"], error="podExec.namespaces")
for flag, resource in [("podLogs", "pods/log"), ("podExec", "pods/exec")]:
    flags = [e, a, f"{engine}.rbac.vllm.{flag}.enabled=true",
             f"{engine}.rbac.vllm.{flag}.namespaces[0]=workloads"]
    if flag == "podExec":
        flags.append(f"{engine}.rbac.vllm.podExec.allNamespaces=false")
    namespace = "rbac-validation"
    resources = render([*flags, f"{engine}.serviceAccount.name=custom-engine"],
                       release="rbac-other", namespace=namespace)
    deployment = next(r for r in resources if r["kind"] == "Deployment"
                      and r["metadata"].get("labels", {}).get("app.kubernetes.io/name") == "automation-engine")
    account_name = deployment["spec"]["template"]["spec"]["serviceAccountName"]
    assert account_name == "custom-engine", "engine must honor ServiceAccount override"
    account = next(r for r in resources if r["kind"] == "ServiceAccount"
                   and r["metadata"]["name"] == account_name
                   and r["metadata"].get("namespace", namespace) == namespace)
    grants = [r for r in resources if r["kind"] in ["Role", "ClusterRole"]
              and r["metadata"].get("labels", {}).get("app.kubernetes.io/name") == "automation-engine"
              and any(resource in rule.get("resources", []) for rule in r.get("rules", []))]
    assert len(grants) == 1 and grants[0]["kind"] == "Role"
    assert grants[0]["metadata"]["namespace"] == "workloads"
    bindings = [r for r in resources if r["kind"] == "RoleBinding"
                and r["roleRef"]["name"] == grants[0]["metadata"]["name"]]
    assert len(bindings) == 1
    assert bindings[0]["subjects"] == [{"kind": "ServiceAccount", "name": account["metadata"]["name"],
                                         "namespace": account["metadata"].get("namespace", namespace)}]
with tarfile.open(chart / "charts" / "kubex-automation-engine-1.21.1.tgz") as package:
    values = yaml.safe_load(package.extractfile("kubex-automation-engine/values.yaml"))
    assert values["crdCheck"]["minCRDsHelmVersion"] == "1.21.1"
    assert values["crdCheck"]["skip"] is False
print(f"Passed {count} render configurations plus proxy UI, ownership, CRD and opt-in RBAC checks")
PY

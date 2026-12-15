#!/usr/bin/env bash
# Requires Helm 3.20.2, Python 3 and PyYAML. Run helm dependency build first.
set -euo pipefail
export STACK_CHART="$(cd "$(dirname "$0")/.." && pwd)"
python3 - <<'PY'
import os
from pathlib import Path
import subprocess
import tarfile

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


e = f"{engine}.enabled=true"
a = f"{autotuner}.enabled=true"
no_enterprise = "stack.prometheus.deploy=false"
no_auto = f"{autotuner}.autotuner-prometheus.enabled=false"
url_flag = f"{engine}.globalConfiguration.prometheus.url={external}"
cases = [
    ([], False, None, True, False, None),
    ([e], True, "enterprise", True, False, None),
    ([e, a], True, "autotuner", True, True, None),
    ([e, a, no_enterprise], True, "autotuner", False, True, None),
    ([e, a, no_auto], True, "enterprise", True, False, None),
    ([e, no_enterprise, no_auto, url_flag], True, None, False, False, external),
    ([e, a, url_flag], True, "autotuner", True, True, external),
]
count = 0
for release, namespace in [("kubex", "validation"), ("other", "other-validation")]:
    for size in [None, "xsmall", "small", "medium", "large"]:
        overlays = [f"values-{size}.yaml"] if size else []
        for flags, enabled, provider, enterprise, auto, url in cases:
            check(flags, enabled, provider, enterprise, auto, release, namespace, overlays, url)
            count += 1
        # OpenShift intentionally disables enterprise Prometheus. Supply an engine URL
        # explicitly when Autotuner Prometheus is absent, not the forwarder's Thanos URL.
        for flags, enabled, provider, enterprise, auto, url in cases:
            flags = [*flags]
            if enabled and not auto:
                flags.append(url_flag)
                url = external
            check(flags, enabled, "autotuner" if enabled and auto else None, False, auto,
                  release, namespace, [*overlays, "values-openshift.yaml"], url)
            count += 1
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
    resources = render(flags)
    grants = [r for r in resources if r["kind"] in ["Role", "ClusterRole"]
              and r["metadata"].get("labels", {}).get("app.kubernetes.io/name") == "automation-engine"
              and any(resource in rule.get("resources", []) for rule in r.get("rules", []))]
    assert len(grants) == 1 and grants[0]["kind"] == "Role"
    assert grants[0]["metadata"]["namespace"] == "workloads"
    bindings = [r for r in resources if r["kind"] == "RoleBinding"
                and r["roleRef"]["name"] == grants[0]["metadata"]["name"]]
    assert len(bindings) == 1
    assert bindings[0]["subjects"][0]["name"] == "kubex-automation-engine"
with tarfile.open(chart / "charts" / "kubex-automation-engine-1.21.1.tgz") as package:
    values = yaml.safe_load(package.extractfile("kubex-automation-engine/values.yaml"))
    assert values["crdCheck"]["minCRDsHelmVersion"] == "1.21.1"
    assert values["crdCheck"]["skip"] is False
print(f"Passed {count} render configurations plus ownership, CRD and opt-in RBAC checks")
PY

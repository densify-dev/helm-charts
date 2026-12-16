#!/usr/bin/env bash
# Requires Helm, Python 3 + PyYAML, and the stack's downloaded dependencies.
# Run helm dependency build charts/kubex-automation-stack after the engine is published.
# Before publication, download the existing dependencies before updating the engine pin.
set -euo pipefail
cd "$(dirname "$0")/.."
HELM=${HELM:-helm}
PYTHON=${PYTHON:-python3}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp -R charts/kubex-automation-stack "$work/stack"
rm -rf "$work/stack/charts"/kubex-automation-engine*
"$HELM" package charts/kubex-automation-engine --destination "$work/stack/charts" >/dev/null

"$PYTHON" - "$HELM" "$work/stack" <<'PY'
import subprocess
import sys
import yaml

helm, stack = sys.argv[1:]
engine = "charts/kubex-automation-engine"
prefix = "kubex-automation-engine."
base = {
    "stack.densify.createSecret": "false",
    "container-optimization-data-forwarder.config.forwarder.densify.url.host": "example.kubex.ai",
    "container-optimization-data-forwarder.config.clusters[0].name": "test",
    prefix + "enabled": "true",
    prefix + "crdCheck.skip": "true",
}


def render(chart=stack, overrides=None, error=None):
    values = base if chart == stack else {
        "global.clusterName": "test", "createSecrets": "false", "crdCheck.skip": "true",
    }
    command = [helm, "template", "test", chart, "--namespace", "kubex"]
    for key, value in (values | (overrides or {})).items():
        command += ["--set", f"{key}={value}"]
    result = subprocess.run(command, capture_output=True, text=True)
    if error:
        assert result.returncode != 0 and error in result.stderr, result.stderr
        return
    assert result.returncode == 0, result.stderr
    docs = [doc for doc in yaml.safe_load_all(result.stdout) if doc]
    keys = [(d["kind"], d["metadata"].get("namespace"), d["metadata"]["name"]) for d in docs]
    assert len(keys) == len(set(keys)), "duplicate Kubernetes resources"
    if chart == stack and (overrides or {}).get(prefix + "enabled") != "false":
        deployments = [d for d in docs if d["kind"] == "Deployment"
                       and d["metadata"].get("labels", {}).get("control-plane") == "controller-manager"]
        assert len(deployments) == 1, "expected exactly one engine Deployment"
    return docs


def grants(docs, logs=True, exec_=True, namespaces=None, name="test-automation-engine", sa=None, sa_namespace="kubex"):
    optional = [d for d in docs if d["metadata"]["name"].startswith(name + "-vllm-pod-")]
    assert len(optional) == 2 * (int(logs) + int(exec_)) * len(namespaces or [None]), optional
    expected = []
    for enabled, suffix, resource, verb in [(logs, "logs", "pods/log", "get"), (exec_, "exec", "pods/exec", "create")]:
        if not enabled:
            continue
        for namespace in namespaces or [None]:
            role_name = name + "-vllm-pod-" + suffix
            role_kind = "Role" if namespace else "ClusterRole"
            binding_kind = role_kind + "Binding"
            role = next(d for d in optional if d["kind"] == role_kind and d["metadata"].get("namespace") == namespace and d["metadata"]["name"] == role_name)
            assert role["rules"] == [{"apiGroups": [""], "resources": [resource], "verbs": [verb]}], role
            binding = next(d for d in optional if d["kind"] == binding_kind and d["metadata"].get("namespace") == namespace and d["metadata"]["name"] == role_name)
            assert binding["roleRef"] == {"apiGroup": "rbac.authorization.k8s.io", "kind": role_kind, "name": role_name}, binding
            assert binding["subjects"] == [{"kind": "ServiceAccount", "name": sa or name, "namespace": sa_namespace}], binding
            assert role["metadata"]["labels"]["helm.sh/chart"].startswith("kubex-automation-engine-"), role
            expected += [role, binding]
    assert len(optional) == len(expected), optional


grants(render(engine), False, False, name="test-kubex-automation-engine")
grants(render(), False, False)
autotuner = {"kubex-autotuner.enabled": "true"}
grants(render(overrides=autotuner))
for flag, kwargs in [("podLogs", {"logs": False}), ("podExec", {"exec_": False})]:
    grants(render(overrides=autotuner | {prefix + f"rbac.vllm.{flag}.enabled": "false"}), **kwargs)
    grants(render(overrides=autotuner | {prefix + f"rbac.vllm.{flag}.enabled": "true"}))
explicit = {prefix + f"rbac.vllm.{flag}.enabled": "true" for flag in ["podLogs", "podExec"]}
grants(render(overrides=explicit))
grants(render(overrides=autotuner | explicit))
grants(render(overrides=autotuner | {prefix + "rbac.create": "false"}), False, False)
grants(render(overrides=autotuner | explicit | {prefix + "rbac.create": "false"}), False, False)
grants(render(engine, {"rbac.create": "false", "rbac.vllm.podLogs.enabled": "true",
                       "rbac.vllm.podExec.enabled": "true"}), False, False, name="test-kubex-automation-engine")
grants(render(overrides=autotuner | {prefix + f"rbac.vllm.{flag}.enabled": "false" for flag in ["podLogs", "podExec"]}), False, False)
scoped = {prefix + f"rbac.vllm.{flag}.namespaces": "{gpu-a,gpu-b}" for flag in ["podLogs", "podExec"]}
scoped[prefix + "rbac.vllm.podExec.allNamespaces"] = "false"
grants(render(overrides=autotuner | scoped), namespaces=["gpu-a", "gpu-b"])
grants(render(overrides=autotuner | explicit | scoped), namespaces=["gpu-a", "gpu-b"])
grants(render(engine, {key.removeprefix(prefix): value for key, value in (explicit | scoped).items()}),
       namespaces=["gpu-a", "gpu-b"], name="test-kubex-automation-engine")
for sa in ["existing-engine", "default"]:
    custom = {prefix + "fullnameOverride": "custom-engine", prefix + "serviceAccount.create": "false",
              prefix + "serviceAccount.name": "" if sa == "default" else sa,
              prefix + "namespaceOverride": "engine-system"}
    grants(render(overrides=autotuner | custom), name="custom-engine", sa=sa, sa_namespace="engine-system")
    grants(render(overrides=autotuner | explicit | custom), name="custom-engine", sa=sa, sa_namespace="engine-system")
grants(render(overrides=autotuner | {prefix + "nameOverride": "renamed"}), name="test-renamed")
for config in [autotuner, autotuner | explicit]:
    render(overrides=config | {prefix + "rbac.vllm.podExec.allNamespaces": "false"}, error="needs rbac.vllm.podExec.namespaces")
    render(overrides=config | {prefix + "rbac.vllm.podExec.namespaces": "{gpu-a}"}, error="sets both namespaces and allNamespaces")
render(overrides=autotuner | {prefix + "enabled": "false"}, error="requires kubex-automation-engine.enabled=true")
print("PASS: standalone/stack defaults, Autotuner grants, opt-outs, explicit grants, scopes, validation, names and ServiceAccounts")
PY

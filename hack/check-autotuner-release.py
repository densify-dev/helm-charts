#!/usr/bin/env python3
"""Offline release checks. Requires Helm 3 on PATH and PyYAML. Run from repo root."""
import subprocess
import tarfile
import tempfile
from pathlib import Path

import yaml


def helm(*args):
    return subprocess.check_output(["helm", *map(str, args)], text=True)


def check_kv_grants(docs, namespaces):
    engine = next(d for d in docs if d["kind"] == "Deployment"
                  and d["metadata"]["name"] == "kubex-automation-engine")
    account = engine["spec"]["template"]["spec"]["serviceAccountName"]
    subject = {"kind": "ServiceAccount", "name": account,
               "namespace": engine["metadata"].get("namespace", "default")}
    for resource, verb in (("pods/log", "get"), ("pods/exec", "create")):
        roles = [d for d in docs if d["kind"] in ("Role", "ClusterRole")
                 and any(resource in r.get("resources", []) for r in d.get("rules", []))]
        assert len(roles) == len(namespaces), (resource, namespaces)
        assert {d["metadata"].get("namespace") for d in roles} == set(namespaces), resource
        for role in roles:
            assert role["kind"] == ("ClusterRole" if namespaces == [None] else "Role")
            assert role["rules"] == [{"apiGroups": [""], "resources": [resource], "verbs": [verb]}]
            bindings = [d for d in docs
                        if d["kind"] == role["kind"] + "Binding"
                        and d["metadata"].get("namespace") == role["metadata"].get("namespace")
                        and d["roleRef"] == {"apiGroup": "rbac.authorization.k8s.io",
                                             "kind": role["kind"], "name": role["metadata"]["name"]}]
            assert len(bindings) == 1, resource
            assert bindings[0]["subjects"] == [subject], resource


def check_local_recommendations(docs, namespace, filename="recommendations.json"):
    engine = next(d for d in docs if d["kind"] == "Deployment"
                  and d["metadata"]["name"] == "kubex-automation-engine")
    config = next(d for d in docs if d["kind"] == "ConfigMap"
                  and d["metadata"]["name"] == "kubex-autotuner-empty-recommendations")
    assert engine["metadata"].get("namespace", namespace) == namespace
    assert config["metadata"].get("namespace", namespace) == namespace
    assert config["data"] == {filename: '{"results":[]}'}
    pod = engine["spec"]["template"]["spec"]
    volume = next(v for v in pod["volumes"] if v["name"] == "local-recommendations")
    assert volume["configMap"]["name"] == config["metadata"]["name"]
    assert volume["configMap"]["items"] == [{"key": filename, "path": filename}]
    controller = next(c for c in pod["containers"] if "automation-controller" in c["image"])
    mount = next(m for m in controller["volumeMounts"] if m["name"] == volume["name"])
    env = {e["name"]: e.get("value") for e in controller["env"]}
    assert env["RECOMMENDATIONS_PATH"] == f'{mount["mountPath"]}/{filename}'


chart = Path("charts/kubex-autotuner")
fixture = chart / "values-edit.yaml"
for profile in ("xsmall", "small", "medium", "large"):
    for openshift in (False, True):
        args = ["template", "autotuner", chart, "-f", fixture,
                "-f", chart / f"values-{profile}.yaml"]
        if openshift:
            args += ["-f", chart / "values-openshift.yaml"]
        docs = [d for d in yaml.safe_load_all(helm(*args)) if d]
        ui = [d for d in docs if "kubex-autotuner-ui" in d["metadata"]["name"]]
        if openshift:
            assert not ui, profile
        else:
            assert not any(d["kind"] == "Service" for d in ui)
            deployment = next(d for d in ui if d["kind"] == "Deployment")
            container = deployment["spec"]["template"]["spec"]["containers"][0]
            assert "127.0.0.1:8080" in container["args"]
            assert container["image"] == "densify/autotuner-ui:0.9.6"
            role = next(d for d in ui if d["kind"] == "ClusterRole")
            for group, resources in (
                ("batch", ["jobs", "cronjobs"]),
                ("argoproj.io", ["rollouts", "analysisruns"]),
                ("core.strimzi.io", ["strimzipodsets"]),
                ("kubeai.org", ["models"]),
            ):
                assert {"apiGroups": [group], "resources": resources,
                        "verbs": ["list"]} in role["rules"], group
        engine = next(d for d in docs if d["kind"] == "Deployment"
                      and d["metadata"]["name"] == "kubex-automation-engine")
        pod = engine["spec"]["template"]["spec"]
        controller = next(c for c in pod["containers"] if "automation-controller" in c["image"])
        env = {e["name"]: e.get("value") for e in controller["env"]}
        assert env["CLUSTER_NAME"] == "lint-test"
        assert env["GATEWAY_URL"] == "" and env["USE_GATEWAY_API"] == "false"
        assert not any(v["name"] == "densify-config" for v in pod["volumes"])
        assert controller["image"] == "densify/automation-controller:1.21.0"
        service_account_env = next(e for e in controller["env"]
                                   if e["name"] == "POD_SERVICE_ACCOUNT")
        assert service_account_env["valueFrom"]["fieldRef"]["fieldPath"] == "spec.serviceAccountName"
        webhook = next(d for d in docs if d["kind"] == "ValidatingWebhookConfiguration")
        global_config_webhook = next(w for w in webhook["webhooks"]
                                     if w["name"] == "vglobalconfiguration-v1alpha1.kb.io")
        assert any("globalconfigurations/status" in r["resources"]
                   for r in global_config_webhook["rules"])
        roles = [d for d in docs if d["kind"] in ("Role", "ClusterRole")]
        rules = [r for d in roles for r in d.get("rules", [])]
        check_kv_grants(docs, [None])
        for resource in ("localproactivepolicies", "localproactivepolicies/status",
                         "localproactivepolicies/finalizers"):
            assert any(resource in r.get("resources", []) for r in rules), resource
        check_local_recommendations(docs, "default")

for namespace in ("default", "autotuner-test"):
    for override in ("", namespace):
        docs = [d for d in yaml.safe_load_all(helm(
            "template", "autotuner", chart, "--namespace", namespace, "-f", fixture,
            "--set-string", f"kubex-automation-engine.namespaceOverride={override}")) if d]
        check_local_recommendations(docs, namespace)

for filename in ("custom.json", ""):
    docs = [d for d in yaml.safe_load_all(helm(
        "template", "autotuner", chart, "-f", fixture,
        "--set-string", f"kubex-automation-engine.localRecommendations.fileName={filename}")) if d]
    check_local_recommendations(docs, "default", filename or "recommendations.json")

for extra in ([], ["--set-string", "kubex-automation-engine.localRecommendations.configMapName=custom"],
              ["--set", "kubex-automation-engine.localRecommendations.enabled=false"]):
    result = subprocess.run([
        "helm", "template", "autotuner", str(chart), "--namespace", "autotuner-test",
        "-f", str(fixture), "--set-string", "kubex-automation-engine.namespaceOverride=other",
        *extra], text=True, capture_output=True)
    assert result.returncode != 0, "different engine namespace must be rejected"
    assert ("kubex-automation-engine.namespaceOverride must be empty or equal to the release namespace"
            in result.stdout + result.stderr), result.stdout + result.stderr

docs = [d for d in yaml.safe_load_all(helm(
    "template", "autotuner", chart, "-f", fixture,
    "--set", "kubex-automation-engine.enabled=false",
    "--set-string", "kubex-automation-engine.namespaceOverride=other")) if d]
assert not any((d["kind"], d["metadata"]["name"]) in (
    ("Deployment", "kubex-automation-engine"),
    ("ConfigMap", "kubex-autotuner-empty-recommendations")) for d in docs)

for namespaces in ([], ["inference", "inference-canary"]):
    overrides = {"kubex-automation-engine": {"rbac": {"vllm": {
        "podLogs": {"enabled": bool(namespaces), "namespaces": namespaces},
        "podExec": {"enabled": bool(namespaces), "allNamespaces": False,
                    "namespaces": namespaces},
    }}}}
    with tempfile.TemporaryDirectory() as dest:
        values = Path(dest) / "values.yaml"
        values.write_text(yaml.safe_dump(overrides))
        docs = [d for d in yaml.safe_load_all(helm(
            "template", "autotuner", chart, "--namespace", "autotuner-test",
            "-f", fixture, "-f", values)) if d]
        check_kv_grants(docs, namespaces)

standalone = [d for d in yaml.safe_load_all(helm(
    "template", "engine", "charts/kubex-automation-engine",
    "--set", "fullnameOverride=kubex-automation-engine",
    "--namespace", "standalone-release", "--set-string", "namespaceOverride=standalone-engine",
    "-f", "charts/kubex-automation-engine/values-edit.yaml")) if d]
check_kv_grants(standalone, [])
assert next(d for d in standalone if d["kind"] == "Deployment")["metadata"]["namespace"] == "standalone-engine"

with tempfile.TemporaryDirectory() as dest:
    for source in ("charts/kubex-crds", chart):
        helm("package", source, "--destination", dest)
    with tarfile.open(Path(dest) / "kubex-crds-1.21.0.tgz") as archive:
        assert any(n.endswith("rightsizing.kubex.ai_localproactivepolicies.yaml") for n in archive.getnames())
    with tarfile.open(Path(dest) / "kubex-autotuner-1.0.0-rc1.tgz") as archive:
        prefix = "kubex-autotuner/charts/kubex-automation-engine/"
        assert yaml.safe_load(archive.extractfile(prefix + "Chart.yaml"))["version"] == "1.21.0"
        assert yaml.safe_load(archive.extractfile(prefix + "values.yaml"))["crdCheck"]["minCRDsHelmVersion"] == "1.21.0"
        for source in Path("charts/kubex-automation-engine/templates").rglob("*"):
            if source.is_file():
                name = "kubex-autotuner/charts/" + str(source.relative_to("charts"))
                assert archive.extractfile(name).read() == source.read_bytes(), name
print("All eight profiles, engine namespaces/filenames, KV-cache RBAC overrides, standalone override and release packages passed")

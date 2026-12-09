#!/usr/bin/env python3
"""Offline release checks. Requires Helm 3 on PATH and PyYAML. Run from repo root."""
import subprocess
import tarfile
import tempfile
from pathlib import Path

import yaml


def helm(*args):
    return subprocess.check_output(["helm", *map(str, args)], text=True)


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
        engine = next(d for d in docs if d["kind"] == "Deployment"
                      and d["metadata"]["name"] == "kubex-automation-engine")
        pod = engine["spec"]["template"]["spec"]
        controller = next(c for c in pod["containers"] if "automation-controller" in c["image"])
        env = {e["name"]: e.get("value") for e in controller["env"]}
        assert env["CLUSTER_NAME"] == "lint-test"
        assert env["GATEWAY_URL"] == "" and env["USE_GATEWAY_API"] == "false"
        assert not any(v["name"] == "densify-config" for v in pod["volumes"])
        assert controller["image"] == "densify/automation-controller:1.21.0-beta1"
        roles = [d for d in docs if d["kind"] in ("Role", "ClusterRole")]
        rules = [r for d in roles for r in d.get("rules", [])]
        assert not any(set(r.get("resources", [])) & {"pods/log", "pods/exec"} for r in rules)
        for resource in ("localproactivepolicies", "localproactivepolicies/status",
                         "localproactivepolicies/finalizers"):
            assert any(resource in r.get("resources", []) for r in rules), resource
        empty = next(d for d in docs if d["metadata"]["name"] == "kubex-autotuner-empty-recommendations")
        assert '{"results":[]}' in empty["data"].values()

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
print("All eight profiles and release packages passed")

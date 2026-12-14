#!/usr/bin/env python3
"""Run with Helm 3 and PyYAML: python tests/check_cluster_name.py."""

from pathlib import Path
import subprocess
import tempfile

import yaml


CHART = Path(__file__).resolve().parents[1]


def render(values, skip_crd_check=True):
    values = {"createSecrets": False, **values}
    if skip_crd_check:
        values["crdCheck"] = {"skip": True}
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "values.yaml"
        path.write_text(yaml.safe_dump(values))
        return subprocess.run(
            ["helm", "template", "cluster-name-check", str(CHART), "-f", str(path)],
            capture_output=True, text=True, check=False,
        )


def cluster_name(values):
    result = render(values)
    assert result.returncode == 0, result.stderr
    deployment = next(
        doc for doc in yaml.safe_load_all(result.stdout)
        if doc and doc.get("kind") == "Deployment"
    )
    manager = next(
        container for container in deployment["spec"]["template"]["spec"]["containers"]
        if container["name"] == "manager"
    )
    return next(env for env in manager["env"] if env["name"] == "CLUSTER_NAME")


def main():
    for values in ({}, {"global": {"clusterName": ""}, "kubex": {"clusterName": ""}}):
        result = render(values)
        assert result.returncode != 0, "Missing identity must prevent rendering"
        assert "--set global.clusterName=<name>" in result.stderr, result.stderr
        assert "must be set to the Kubex cluster identifier" in result.stderr, result.stderr

    for values, expected in (
        ({"global": {"clusterName": "global"}}, "global"),
        ({"kubex": {"clusterName": "local"}}, "local"),
        ({"global": {"clusterName": "global"}, "kubex": {"clusterName": "local"}}, "local"),
    ):
        assert cluster_name(values) == {"name": "CLUSTER_NAME", "value": expected}

    for source in (
        {"configMapKeyRef": {"name": "identity", "key": "cluster"}},
        {"secretKeyRef": {"name": "identity", "key": "cluster"}},
        {"fieldRef": {"fieldPath": "metadata.name"}},
        {"resourceFieldRef": {"resource": "limits.cpu"}},
    ):
        for names in ({}, {"clusterName": "local"}):
            values = {"kubex": {**names, "clusterNameFrom": source}}
            if names:
                values["global"] = {"clusterName": "global"}
            assert cluster_name(values) == {"name": "CLUSTER_NAME", "valueFrom": source}

    for values, field in (
        ({"global": {"clusterName": 42}}, "global.clusterName"),
        ({"kubex": {"clusterName": False}}, "kubex.clusterName"),
        ({"kubex": {"clusterNameFrom": "invalid"}}, "kubex.clusterNameFrom"),
        ({"kubex": {"clusterNameFrom": {}}}, "kubex.clusterNameFrom"),
        ({"kubex": {"clusterNameFrom": {"configMapKeyRef": {"name": "identity"}}}}, "kubex.clusterNameFrom"),
        ({"kubex": {"clusterNameFrom": {"secretKeyRef": {"name": "", "key": "cluster"}}}}, "kubex.clusterNameFrom"),
        ({"kubex": {"clusterNameFrom": {"fieldRef": {"fieldPath": 42}}}}, "kubex.clusterNameFrom"),
    ):
        result = render(values)
        assert result.returncode != 0, f"Invalid values accepted: {values}"
        assert "values don't meet the specifications" in result.stderr, result.stderr
        assert "/" + field.replace(".", "/") in result.stderr, result.stderr

    result = render({"global": {"clusterName": "production"}}, skip_crd_check=False)
    assert result.returncode != 0, "Default CRD gate must remain enabled"
    assert "The 'kubex-crds' chart is not installed" in result.stderr, result.stderr
    print("Cluster identity regression checks passed; default CRD gate remains enabled.")


if __name__ == "__main__":
    main()

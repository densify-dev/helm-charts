"""Render the chart's vLLM helper and check literal OR discovery semantics.

Run: python3 charts/kubex-autotuner/tests/test_vllm_discovery.py
Requires Helm and PyYAML, as used by the other chart tests.
"""

from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import yaml


def accepts(job, pod_labels, port="http"):
    labels = {"__meta_kubernetes_pod_container_port_name": port}
    for key, value in pod_labels.items():
        meta = re.sub(r"[^A-Za-z0-9_]", "_", key)
        labels[f"__meta_kubernetes_pod_labelpresent_{meta}"] = "true"
        labels[f"__meta_kubernetes_pod_label_{meta}"] = value
    for rule in job["relabel_configs"]:
        # Only discovery filters precede the namespace/pod identity mapping.
        if rule.get("target_label") == "namespace":
            break
        source = rule.get("separator", ";").join(labels.get(key, "") for key in rule["source_labels"])
        matches = re.fullmatch(rule.get("regex", "(.*)"), source) is not None
        if rule.get("action", "replace") == "keep":
            if not matches:
                return False
        else:
            assert rule.get("action", "replace") == "replace", rule
            if matches:
                labels[rule["target_label"]] = rule["replacement"]
    return True


def main():
    chart = Path(__file__).resolve().parents[1]
    defaults = yaml.safe_load((chart / "values.yaml").read_text())["autotuner-prometheus"]
    with TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "templates").mkdir()
        (root / "Chart.yaml").write_text("apiVersion: v2\nname: discovery-test\nversion: 0.1.0\n")
        (root / "templates/_helpers.tpl").write_text((chart / "templates/_helpers.tpl").read_text())
        (root / "templates/config.yaml").write_text(
            'apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: discovery-test\ndata:\n  scrape.yaml: |\n'
            '{{ include "kubex-autotuner.vllmScrapeConfig" . | nindent 4 }}\n'
        )

        def render(labels, port="http", fails=False):
            values = {**defaults, "appScrapeConfigs": {"vllm": {"podLabels": labels, "containerPortName": port}}}
            (root / "values.yaml").write_text(yaml.safe_dump(values))
            output = subprocess.run(["helm", "template", "test", str(root)], capture_output=True, text=True)
            if fails:
                assert output.returncode and "duplicate discovery label" in output.stderr, output.stderr
                return
            assert output.returncode == 0, output.stderr
            return yaml.safe_load(yaml.safe_load(output.stdout)["data"]["scrape.yaml"])

        job, = render({"app.kubernetes.io/name": "vllm", "app": "vllm.prod"})
        for labels in ({"app.kubernetes.io/name": "vllm"}, {"app": "vllm.prod"},
                       {"app.kubernetes.io/name": "other", "app": "vllm.prod"},
                       {"app.kubernetes.io/name": "vllm", "app": "vllm.prod"}):
            assert accepts(job, labels), labels
        for labels in ({}, {"app": "other"}, {"app": "vllmXprod"}):
            assert not accepts(job, labels), labels
        assert not accepts(job, {"app": "vllm.prod"}, port="metrics")
        empty, = render({"empty": "", "app": "vllm"})
        assert accepts(empty, {"empty": ""})
        assert not accepts(empty, {})
        literal, = render({"app": "team-a[blue]|vllm.*"}, port="")
        assert accepts(literal, {"app": "team-a[blue]|vllm.*"}, port="metrics")
        assert not accepts(literal, {"app": "vllm-server"})
        single, = render({"app": "vllm"})
        assert accepts(single, {"app": "vllm"}) and not accepts(single, {})
        assert render({}) is None
        render({"app.name": "vllm", "app_name": "vllm"}, fails=True)
    print("PASS: vLLM any-label discovery, literals, presence, ports, disabled discovery and collisions")


if __name__ == "__main__":
    main()

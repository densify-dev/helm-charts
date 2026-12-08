"""Check the EndpointSlice target and scraped metric allowlists."""

from pathlib import Path
import re

import yaml


def main():
    charts = Path(__file__).resolve().parents[2]
    values = yaml.safe_load((charts / "kubex-autotuner/values.yaml").read_text())
    prometheus = values["autotuner-prometheus"]
    job = prometheus["scrapeConfigs"]["kubernetes-service-endpoints"]
    assert prometheus["scrapeConfigs"]["kubernetes-nodes-cadvisor"]["enabled"] is False
    assert job["enabled"] and job["honor_labels"]
    assert job["kubernetes_sd_configs"] == [{"role": "endpointslice"}]
    assert "scrape_configs" not in prometheus["serverFiles"]["prometheus.yml"]
    keeps = [rule for rule in job["relabel_configs"] if rule.get("action") == "keep"]
    assert keeps

    def accepted(labels):
        return all(
            re.fullmatch(
                rule["regex"],
                ";".join(labels.get(label, "") for label in rule["source_labels"]),
            ) is not None
            for rule in keeps
        )

    for chart in ("kubex-autotuner", "kubex-automation-stack"):
        parent = yaml.safe_load((charts / chart / "values.yaml").read_text())
        engine = parent["kubex-automation-engine"]
        engine_app = engine.get("nameOverride") or "kubex-automation-engine"
        for release in ("kubex", "densify", "kubex-autotuner", "custom-release"):
            for service, app in (
                ("gpu-process-exporter", "gpu-process-exporter"),
                ((engine.get("fullnameOverride") or f"{release}-{engine_app}") + "-metrics-service", engine_app),
            ):
                assert accepted({
                    "__meta_kubernetes_service_name": service,
                    "__meta_kubernetes_service_label_app_kubernetes_io_name": app,
                    "__meta_kubernetes_endpointslice_port_name": "metrics",
                })
    assert accepted({
        "__meta_kubernetes_service_label_app_kubernetes_io_name": "kubex-automation-engine",
        "__meta_kubernetes_endpointslice_port_name": "metrics",
    })
    for app, port in (
        ("unrelated", "metrics"),
        ("gpu-process-exporter", "http"),
        ("automation-engine", "gateway-metrics"),
        ("automation-engine", "webhook"),
        ("automation-engine", ""),
        ("", "metrics"),
    ):
        assert not accepted({
            "__meta_kubernetes_service_label_app_kubernetes_io_name": app,
            "__meta_kubernetes_endpointslice_port_name": port,
        })

    metric_rule, = job["metric_relabel_configs"]
    assert metric_rule["action"] == "keep"
    assert metric_rule["source_labels"] == ["__name__"]
    for metric in (
        "kubex_gpu_container_memory_bytes",
        "kubex_gpu_device_memory_total_bytes",
        "kubex_pod_owner",
        "kubex_pod_owner_extra",
        "kubex_local_proactive_target_gpus",
        "kubex_local_proactive_compute_demand_gpus",
        "kubex_local_proactive_memory_demand_bytes",
        "kubex_local_proactive_target_gpus_extra",
        "kubex_local_proactive_other",
    ):
        assert re.fullmatch(metric_rule["regex"], metric)
    for metric in (
        "process_cpu_seconds_total",
        "go_goroutines",
        "vllm:kv_cache_usage_perc",
        "other_kubex_gpu_metric",
    ):
        assert not re.fullmatch(metric_rule["regex"], metric)
    print("PASS: chart release names, metrics ports, scraped metric allowlist, and no duplicate jobs")


if __name__ == "__main__":
    main()

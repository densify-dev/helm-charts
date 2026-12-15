#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
CHART_DIR="${ROOT_DIR}/charts/kubex-connector"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT

helm lint "${CHART_DIR}"

helm template test "${CHART_DIR}" --set enabled=true >"${TMP_DIR}/default.yaml"
helm template test "${CHART_DIR}" \
  --set enabled=true \
  --set priorityClassName=test-priority \
  --set-json 'affinity={"nodeAffinity":{"requiredDuringSchedulingIgnoredDuringExecution":{"nodeSelectorTerms":[{"matchExpressions":[{"key":"kubex.densify.com/workload","operator":"In","values":["connector"]}]}]},"preferredDuringSchedulingIgnoredDuringExecution":[{"weight":100,"preference":{"matchExpressions":[{"key":"topology.kubernetes.io/zone","operator":"In","values":["zone-a"]}]}}]}}' \
  --set-json 'topologySpreadConstraints=[{"maxSkew":1,"topologyKey":"topology.kubernetes.io/zone","whenUnsatisfiable":"DoNotSchedule","labelSelector":{"matchLabels":{"app.kubernetes.io/name":"kubex-connector"}}}]' \
  >"${TMP_DIR}/configured.yaml"

python3 - "${TMP_DIR}/default.yaml" "${TMP_DIR}/configured.yaml" <<'PY'
import sys

import yaml


def deployment(path):
    with open(path, encoding="utf-8") as stream:
        return next(
            document
            for document in yaml.safe_load_all(stream)
            if document and document.get("kind") == "Deployment"
        )


def pod_spec(path):
    return deployment(path)["spec"]["template"]["spec"]


default = pod_spec(sys.argv[1])
for field in ("affinity", "priorityClassName", "topologySpreadConstraints"):
    assert field not in default, f"default manifest unexpectedly contains {field}"

configured = pod_spec(sys.argv[2])
assert configured["priorityClassName"] == "test-priority"
assert configured["affinity"]["nodeAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"]
assert configured["affinity"]["nodeAffinity"]["preferredDuringSchedulingIgnoredDuringExecution"]
assert configured["topologySpreadConstraints"][0]["maxSkew"] == 1
PY

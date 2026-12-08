#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
chart=charts/kubex-autotuner
helm dependency build "$chart"
helm lint "$chart" --set global.clusterName=test --set kubex-automation-engine.crdCheck.skip=true
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
chmod 700 "$tmp"
for enabled in true false; do
  helm template check "$chart" -n kubex --set global.clusterName=test --set kubex-automation-engine.crdCheck.skip=true --set kubex-autotuner-ui.enabled="$enabled" > "$tmp/$enabled.yaml"
done
helm template kubex-autotuner "$chart" -n kubex --set global.clusterName=test --set kubex-automation-engine.crdCheck.skip=true > "$tmp/ui-names.yaml"
python - "$tmp" <<'PY'
import pathlib, sys, yaml
p = pathlib.Path(sys.argv[1])
for enabled in (True, False):
    objects = [o for o in yaml.safe_load_all((p / f'{str(enabled).lower()}.yaml').read_text()) if o]
    deployments = [o for o in objects if o['kind'] == 'Deployment']
    ui = [o for o in deployments if o['metadata']['name'].endswith('kubex-autotuner-ui')]
    assert bool(ui) == enabled
    if enabled:
        assert ui[0]['metadata']['name'] == 'kubex-autotuner-ui'
        assert ui[0]['spec']['template']['spec']['containers'][0]['image'] == 'densify/autotuner-ui:0.9.3'
    assert not any(o['metadata'].get('labels', {}).get('app.kubernetes.io/name') == 'kube-state-metrics' for o in objects)
    engine = next(o for o in deployments if o['metadata']['name'] == 'kubex-automation-engine')
    spec = engine['spec']['template']['spec']
    assert len(spec['containers']) == 1
    env = {e['name']: e.get('value') for e in spec['containers'][0]['env']}
    assert env['CLUSTER_NAME'] == 'test'
    assert env['USE_GATEWAY_API'] == 'false' and env['GATEWAY_URL'] == ''
    assert not any(v['name'] == 'densify-config' for v in spec['volumes'])
    assert not any(o['kind'] == 'ProactivePolicy' for o in objects)
    empty = next(o for o in objects if o['kind'] == 'ConfigMap' and o['metadata']['name'] == 'kubex-autotuner-empty-recommendations')
    assert empty['data']['recommendations.json'] == '{"results":[]}'
    cm = next(o for o in objects if o['kind'] == 'ConfigMap' and 'prometheus.yml' in o.get('data', {}))
    config = yaml.safe_load(cm['data']['prometheus.yml'])
    assert not any(job['job_name'] == 'kube-state-metrics' for job in config['scrape_configs'])
    for job in config['scrape_configs']:
        if job['job_name'] in ('gpu-process-exporter', 'kubex-automation-engine'):
            assert job['honor_labels']
    rules = yaml.safe_load(cm['data']['recording_rules.yml'])
    names = {r['record'] for g in rules['groups'] for r in g['rules']}
    assert 'kubex:gpu_sm_fraction:windows1h' in names
    assert 'kubex:gpu_memory_total_bytes:1h' in names
objects = [o for o in yaml.safe_load_all((p / 'ui-names.yaml').read_text()) if o]
ui = {o['kind']: o for o in objects if o['metadata'].get('labels', {}).get('app.kubernetes.io/name') == 'kubex-autotuner-ui'}
for kind in ('Deployment', 'Service', 'ServiceAccount'):
    assert ui[kind]['metadata']['name'] == 'kubex-autotuner-ui'
assert ui['Secret']['metadata']['name'] == 'kubex-autotuner-ui-auth'
assert ui['Service']['spec']['type'] == 'ClusterIP'
for o in ui.values():
    assert 'kubex-autotuner-kubex-autotuner-ui' not in o['metadata']['name']
assert ui['ClusterRole']['metadata']['name'].startswith('kubex-autotuner-ui-')
assert ui['ClusterRoleBinding']['roleRef']['name'] == ui['ClusterRole']['metadata']['name']
assert ui['ClusterRoleBinding']['subjects'][0]['name'] == ui['ServiceAccount']['metadata']['name']
spec = ui['Deployment']['spec']['template']['spec']
args = spec['containers'][0]['args']
assert args[args.index('-listen') + 1] == ':8080'
assert spec['serviceAccountName'] == ui['ServiceAccount']['metadata']['name']
assert next(v for v in spec['volumes'] if v['name'] == 'auth-token')['secret']['secretName'] == ui['Secret']['metadata']['name']
assert ui['Service']['spec']['selector'] == ui['Deployment']['spec']['selector']['matchLabels']
print('Autotuner render checks passed')
PY

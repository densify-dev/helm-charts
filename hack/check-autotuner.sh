#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
chart=charts/kubex-autotuner
helm dependency build "$chart"
stack=charts/kubex-automation-stack
helm dependency build "$stack"
helm lint "$chart" --set global.clusterName=test --set kubex-automation-engine.kubex.clusterName=test --set kubex-automation-engine.crdCheck.skip=true
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
chmod 700 "$tmp"
for enabled in true false; do
  helm template check "$chart" -n kubex --set global.clusterName=test --set kubex-automation-engine.kubex.clusterName=test --set kubex-automation-engine.crdCheck.skip=true --set kubex-autotuner-ui.enabled="$enabled" > "$tmp/$enabled.yaml"
done
helm template kubex-autotuner "$chart" -n kubex --set global.clusterName=test --set kubex-automation-engine.kubex.clusterName=test --set kubex-automation-engine.crdCheck.skip=true > "$tmp/ui-names.yaml"
stack_args=(--set stack.densify.username=test --set stack.densify.encrypted_password=test
  --set container-optimization-data-forwarder.config.forwarder.densify.url.host=test.kubex.ai
  --set 'container-optimization-data-forwarder.config.clusters[0].name=test')
render_stack() {
  local name=$1
  shift
  helm template check "$stack" -n kubex "${stack_args[@]}" "$@" > "$tmp/stack-$name.yaml"
}
render_stack default
render_stack disabled --set kubex-autotuner.enabled=false
render_stack enabled --set kubex-autotuner.enabled=true
render_stack no-exporter --set kubex-autotuner.enabled=true --set gpu-process-exporter.enabled=false
render_stack engine --set kubex-autotuner.enabled=true --set kubex-automation-engine.enabled=true --set kubex-automation-engine.crdCheck.skip=true
render_stack custom --set kubex-autotuner.enabled=true \
  --set kubex-autotuner.autotuner-prometheus.server.retention=72h \
  --set kubex-autotuner.autotuner-prometheus.server.persistentVolume.size=23Gi \
  --set kubex-autotuner.autotuner-prometheus.server.resources.requests.cpu=321m \
  --set kubex-autotuner.autotuner-prometheus.server.resources.requests.memory=654Mi \
  --set kubex-autotuner.autotuner-prometheus.server.resources.limits.memory=987Mi \
  --set 'kubex-autotuner.autotuner-prometheus.appScrapeConfigs.vllm.podLabels.app=custom-vllm' \
  --set kubex-autotuner.autotuner-prometheus.appScrapeConfigs.vllm.containerPortName=custom-http
for size in xsmall small medium large; do
  render_stack "$size" -f "$stack/values-$size.yaml" --set kubex-autotuner.enabled=true
done
render_stack openshift -f "$stack/values-openshift.yaml" --set kubex-autotuner.enabled=true
for component in gpu-process-exporter kubex-automation-engine; do
  if helm template check "$stack" -n kubex "${stack_args[@]}" \
    --set kubex-autotuner.enabled=true \
    --set "$component.enabled=true" --set "kubex-autotuner.$component.enabled=true" \
    --set kubex-automation-engine.crdCheck.skip=true \
    --set kubex-autotuner.kubex-automation-engine.crdCheck.skip=true \
    --set kubex-autotuner.global.clusterName=test \
    --set kubex-autotuner.kubex-automation-engine.kubex.clusterName=test \
    > "$tmp/duplicate-$component.yaml" 2> "$tmp/duplicate-$component.err"; then
    echo "Expected duplicate $component ownership to fail" >&2
    exit 1
  fi
  grep -q "$component.enabled and kubex-autotuner.$component.enabled cannot both be true" "$tmp/duplicate-$component.err"
done
python3 - "$tmp" <<'PY'
import base64, pathlib, re, sys, yaml
p = pathlib.Path(sys.argv[1])

def named(objects, kind, name):
    matches = [o for o in objects if o['kind'] == kind and o['metadata']['name'] == name]
    assert len(matches) == 1, (kind, name, len(matches))
    return matches[0]

def dedicated_config(objects):
    cm = named(objects, 'ConfigMap', 'kubex-autotuner-prometheus-server')
    return {key: yaml.safe_load(cm['data'][key]) for key in ('prometheus.yml', 'recording_rules.yml')}

standalone = [o for o in yaml.safe_load_all((p / 'true.yaml').read_text()) if o]
expected_config = dedicated_config(standalone)
for scenario in ('default', 'disabled', 'enabled', 'no-exporter', 'engine', 'custom', 'xsmall', 'small', 'medium', 'large', 'openshift'):
    objects = []
    for document in (p / f'stack-{scenario}.yaml').read_text().split('---'):
        obj = yaml.safe_load(document)
        if obj:
            obj['_source'] = re.search(r'# Source: (.+)', document).group(1)
            objects.append(obj)
    keys = [(o['kind'], o['metadata'].get('namespace', 'kubex'), o['metadata']['name']) for o in objects]
    assert len(keys) == len(set(keys)), (scenario, 'duplicate resources')
    active = scenario not in ('default', 'disabled')
    deployments = [o for o in objects if o['kind'] == 'Deployment']
    for name in ('kubex-autotuner-prometheus-server', 'kubex-autotuner-ui'):
        assert sum(o['metadata']['name'] == name for o in deployments) == int(active), (scenario, name)
    assert not any(o['metadata']['name'] == 'kubex-autotuner-empty-recommendations' for o in objects)
    exporters = [o for o in objects if o['kind'] == 'DaemonSet' and 'gpu-process-exporter' in o['metadata']['name']]
    assert len(exporters) == int(scenario != 'no-exporter'), scenario
    assert all('/charts/kubex-autotuner/' not in o['_source'] for o in exporters)
    engines = [o for o in deployments if 'automation-engine' in o['metadata']['name']]
    assert len(engines) == int(scenario == 'engine'), scenario
    if engines:
        engine = engines[0]
        assert '/charts/kubex-autotuner/' not in engine['_source']
        spec = engine['spec']['template']['spec']
        env = {e['name']: e for e in spec['containers'][0]['env']}
        assert env['CLUSTER_NAME']['valueFrom']['configMapKeyRef'] == {'name': 'kubex-stack-runtime', 'key': 'kubex_cluster_name'}
        assert env['GATEWAY_URL']['value'] == 'http://localhost:8181'
        # The stack pins the published engine 1.20.0; standalone uses the local engine chart.
        gateway = next(c for c in spec['containers'] if any(e['name'] == 'DENSIFY_USERNAME' for e in c.get('env', [])))
        gateway_env = {e['name']: e for e in gateway['env']}
        for key, secret_key in (('DENSIFY_USERNAME', 'username'), ('DENSIFY_EPASSWORD', 'epassword'), ('DENSIFY_URL', 'url')):
            assert gateway_env[key]['valueFrom']['secretKeyRef'] == {'name': 'densify-api-secret', 'key': secret_key}
        assert next(v for v in spec['volumes'] if v['name'] == 'densify-config')['secret']['secretName'] == 'densify-api-secret'
        secret = named(objects, 'Secret', 'densify-api-secret')['data']
        assert {key: base64.b64decode(secret[key]).decode() for key in ('username', 'epassword', 'url')} == {'username': 'test', 'epassword': 'test', 'url': 'test.kubex.ai'}
        assert named(objects, 'ConfigMap', 'kubex-stack-runtime')['data']['kubex_cluster_name'] == 'test'
    if not active:
        continue
    args = named(objects, 'Deployment', 'kubex-autotuner-ui')['spec']['template']['spec']['containers'][0]['args']
    assert args[args.index('-prometheus-url') + 1] == 'http://kubex-autotuner-prometheus-server'
    config = dedicated_config(objects)
    if scenario != 'custom':
        assert config == expected_config, scenario
    else:
        assert config['recording_rules.yml'] == expected_config['recording_rules.yml']
        vllm = next(j for j in config['prometheus.yml']['scrape_configs'] if j['job_name'] == 'vllm')
        assert any(r.get('regex') == 'true;custom-vllm' for r in vllm['relabel_configs'])
        assert any(r.get('regex') == 'custom-http' for r in vllm['relabel_configs'])
    sizes = {'xsmall': ('100m', '256Mi', '512Mi', '10Gi', '15d'),
             'small': ('250m', '512Mi', '1Gi', '50Gi', '15d'),
             'medium': ('500m', '1Gi', '2Gi', '100Gi', '15d'),
             'large': ('1000m', '2Gi', '4Gi', '200Gi', '15d'),
             'custom': ('321m', '654Mi', '987Mi', '23Gi', '72h')}
    server = named(objects, 'Deployment', 'kubex-autotuner-prometheus-server')['spec']['template']['spec']
    if scenario in sizes:
        cpu, memory, limit, storage, retention = sizes[scenario]
        container = next(c for c in server['containers'] if '--config.file=/etc/config/prometheus.yml' in c.get('args', []))
        assert container['resources'] == {'requests': {'cpu': cpu, 'memory': memory}, 'limits': {'memory': limit}}, scenario
        assert f'--storage.tsdb.retention.time={retention}' in container['args'], scenario
        assert named(objects, 'PersistentVolumeClaim', 'kubex-autotuner-prometheus-server')['spec']['resources']['requests']['storage'] == storage
    if scenario == 'openshift':
        assert not server.get('securityContext'), server.get('securityContext')
        ui_security = named(objects, 'Deployment', 'kubex-autotuner-ui')['spec']['template']['spec']['securityContext']
        assert ui_security['runAsNonRoot']
        assert not any(ui_security.get(key) for key in ('runAsUser', 'runAsGroup', 'fsGroup')), ui_security
        assert not any(o['kind'] in ('Deployment', 'StatefulSet') and o['metadata']['name'].endswith('prometheus-server') and o['metadata']['name'] != 'kubex-autotuner-prometheus-server' for o in objects)
        sccs = [o for o in objects if o['kind'] == 'SecurityContextConstraints']
        assert len(sccs) == 2, [o['metadata']['name'] for o in sccs]
        assert all('/charts/kubex-autotuner/' not in o['_source'] for o in sccs)
        assert any('beyla' in o['_source'] for o in sccs)
        assert any('gpu-process-exporter' in o['_source'] for o in sccs)
print('Autotuner stack render checks passed', flush=True)

for enabled in (True, False):
    objects = [o for o in yaml.safe_load_all((p / f'{str(enabled).lower()}.yaml').read_text()) if o]
    deployments = [o for o in objects if o['kind'] == 'Deployment']
    ui = [o for o in deployments if o['metadata']['name'].endswith('kubex-autotuner-ui')]
    assert bool(ui) == enabled
    if enabled:
        assert ui[0]['metadata']['name'] == 'kubex-autotuner-ui'
        assert ui[0]['spec']['template']['spec']['containers'][0]['image'] == 'densify/autotuner-ui:0.9.5'
    assert not any(o['metadata'].get('labels', {}).get('app.kubernetes.io/name') == 'kube-state-metrics' for o in objects)
    engine = next(o for o in deployments if o['metadata']['name'] == 'kubex-automation-engine')
    spec = engine['spec']['template']['spec']
    assert len(spec['containers']) == 1
    env = {e['name']: e.get('value') for e in spec['containers'][0]['env']}
    assert env['CLUSTER_NAME'] == 'test'
    assert 'USE_GATEWAY_API' not in env
    assert env['GATEWAY_URL'] == 'http://kubex-stub.kubex.svc.cluster.local:8080'
    assert env['RECOMMENDATIONS_PATH'] == '/etc/automation-controller/recommendations/recommendations.json'
    assert not any(v['name'] == 'densify-config' for v in spec['volumes'])
    assert not any(o['kind'] == 'ProactivePolicy' for o in objects)
    empty = next(o for o in objects if o['kind'] == 'ConfigMap' and o['metadata']['name'] == 'kubex-autotuner-empty-recommendations')
    assert empty['data']['recommendations.json'] == '{"results":[]}'
    cm = next(o for o in objects if o['kind'] == 'ConfigMap' and 'prometheus.yml' in o.get('data', {}))
    config = yaml.safe_load(cm['data']['prometheus.yml'])
    assert not any(job['job_name'] == 'kube-state-metrics' for job in config['scrape_configs'])
    for job in config['scrape_configs']:
        if job['job_name'] == 'kubernetes-service-endpoints':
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

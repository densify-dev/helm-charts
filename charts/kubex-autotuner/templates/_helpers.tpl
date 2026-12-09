{{- define "kubex-autotuner.vllmScrapeConfig" -}}
{{- $appScrapeConfigs := .Values.appScrapeConfigs | default dict -}}
{{- $vllm := $appScrapeConfigs.vllm | default dict -}}
{{- $podLabels := $vllm.podLabels | default dict -}}
{{- if gt (len $podLabels) 0 }}
- job_name: vllm
  kubernetes_sd_configs:
    - role: pod
  relabel_configs:
    {{- $seenLabels := dict }}
    {{- range $label, $value := $podLabels }}
    {{- $metaLabel := regexReplaceAll "[^A-Za-z0-9_]" $label "_" }}
    {{- if hasKey $seenLabels $metaLabel }}{{ fail (printf "vLLM pod label %s normalizes to duplicate discovery label name %s" $label $metaLabel) }}{{ end }}
    {{- $_ := set $seenLabels $metaLabel true }}
    - source_labels: [{{ printf "__meta_kubernetes_pod_labelpresent_%s" $metaLabel | quote }}, {{ printf "__meta_kubernetes_pod_label_%s" $metaLabel | quote }}]
      regex: {{ printf "true;%s" (regexQuoteMeta (toString $value)) | quote }}
      target_label: __tmp_kubex_vllm_match
      replacement: 'true'
      action: replace
    {{- end }}
    - source_labels: [__tmp_kubex_vllm_match]
      regex: 'true'
      action: keep
    {{- with $vllm.containerPortName }}
    - source_labels: [__meta_kubernetes_pod_container_port_name]
      regex: {{ regexQuoteMeta (toString .) | quote }}
      action: keep
    {{- end }}
    - source_labels: [__meta_kubernetes_namespace]
      target_label: namespace
    - source_labels: [__meta_kubernetes_pod_name]
      target_label: pod
    - source_labels: [__meta_kubernetes_pod_container_name]
      target_label: container
    - source_labels: [__meta_kubernetes_pod_container_id]
      regex: '(?:[^:]+://)?([^:]+)'
      replacement: '$1'
      target_label: container_id
  metric_relabel_configs:
    - source_labels: [__name__]
      regex: 'vllm:(kv_cache_usage_perc|num_preemptions_total|cache_config_info|num_requests_running)'
      action: keep
{{- end }}
{{- end }}

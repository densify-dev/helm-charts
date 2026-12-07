{{- define "kubex-automation-engine.gatewayEnabled" -}}
{{- if .Values.gateway.enabled -}}true{{- else -}}false{{- end -}}
{{- end -}}

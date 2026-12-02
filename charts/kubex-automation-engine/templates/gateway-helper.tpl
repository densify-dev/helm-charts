{{- define "kubex-automation-engine.gatewayEnabled" -}}
{{- $kubexEnt := true -}}
{{- if hasKey (.Values.global | default dict) "kubex-ent" -}}
{{- $kubexEnt = index .Values.global "kubex-ent" -}}
{{- end -}}
{{- if and .Values.gateway.enabled $kubexEnt -}}true{{- else -}}false{{- end -}}
{{- end -}}

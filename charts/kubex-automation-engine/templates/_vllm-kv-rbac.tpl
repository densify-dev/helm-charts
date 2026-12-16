{{- /* Shared renderer. Pass the real engine context and the selected vLLM grant configuration. */}}
{{- define "kubex-automation-engine.vllmRBAC" -}}
{{- $engine := .engine }}
{{- if $engine.Values.rbac.create }}
{{- $vllm := (.vllm | default dict) }}
{{- $grants := list
  (dict "flag" "podLogs" "name" "pod-logs" "resource" "pods/log" "verbs" (list "get"))
  (dict "flag" "podExec" "name" "pod-exec" "resource" "pods/exec" "verbs" (list "create"))
}}
{{- range $g := $grants }}
{{- $cfg := (index $vllm $g.flag) | default dict }}
{{- if $cfg.enabled }}
{{- $name := printf "%s-vllm-%s" (include "kubex-automation-engine.fullname" $engine) $g.name }}
{{- $namespaces := $cfg.namespaces | default list }}
{{- /* pods/exec runs commands as the container's user, so granting it everywhere takes its own setting. */}}
{{- if and (eq $g.flag "podExec") (empty $namespaces) (not $cfg.allNamespaces) }}
{{- fail "rbac.vllm.podExec.enabled needs rbac.vllm.podExec.namespaces, or rbac.vllm.podExec.allNamespaces: true to grant pods/exec in every namespace" }}
{{- end }}
{{- if and $cfg.allNamespaces (not (empty $namespaces)) }}
{{- fail (printf "rbac.vllm.%s sets both namespaces and allNamespaces: list the namespaces, or set allNamespaces: true with no list" $g.flag) }}
{{- end }}
{{- if empty $namespaces }}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: {{ $name }}
  labels:
    {{- include "kubex-automation-engine.labels" $engine | nindent 4 }}
rules:
- apiGroups: [""]
  resources: [{{ $g.resource | quote }}]
  verbs: {{ toJson $g.verbs }}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: {{ $name }}
  labels:
    {{- include "kubex-automation-engine.labels" $engine | nindent 4 }}
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: {{ $name }}
subjects:
- kind: ServiceAccount
  name: {{ include "kubex-automation-engine.serviceAccountName" $engine }}
  namespace: {{ include "kubex-automation-engine.namespace" $engine }}
{{- else }}
{{- range $ns := $namespaces }}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: {{ $name }}
  namespace: {{ $ns }}
  labels:
    {{- include "kubex-automation-engine.labels" $engine | nindent 4 }}
rules:
- apiGroups: [""]
  resources: [{{ $g.resource | quote }}]
  verbs: {{ toJson $g.verbs }}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: {{ $name }}
  namespace: {{ $ns }}
  labels:
    {{- include "kubex-automation-engine.labels" $engine | nindent 4 }}
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: {{ $name }}
subjects:
- kind: ServiceAccount
  name: {{ include "kubex-automation-engine.serviceAccountName" $engine }}
  namespace: {{ include "kubex-automation-engine.namespace" $engine }}
{{- end }}
{{- end }}
{{- end }}
{{- end }}
{{- end }}
{{- end }}

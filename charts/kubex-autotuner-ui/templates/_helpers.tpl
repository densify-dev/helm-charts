{{- define "ui.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- define "ui.fullname" -}}
{{- default (printf "%s-%s" .Release.Name (include "ui.name" .)) .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- define "ui.clusterName" -}}
{{- $identity := printf "%s/%s" .Release.Namespace (include "ui.fullname" .) -}}
{{- printf "%s-%s" (include "ui.fullname" . | trunc 46 | trimSuffix "-") (sha256sum $identity | trunc 16) -}}
{{- end -}}
{{- define "ui.selectorLabels" -}}
app.kubernetes.io/name: {{ include "ui.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}
{{- define "ui.labels" -}}
{{ include "ui.selectorLabels" . }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimAll "-._" | quote }}
app.kubernetes.io/version: {{ .Chart.AppVersion | trunc 63 | trimAll "-._" | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}
{{- define "ui.serviceAccount" -}}
{{- if .Values.serviceAccount.create -}}
{{- default (include "ui.fullname" .) .Values.serviceAccount.name -}}
{{- else -}}
{{- required "serviceAccount.name is required when create=false" .Values.serviceAccount.name -}}
{{- end -}}
{{- end -}}
{{- define "ui.secret" -}}
{{- default (printf "%s-auth" (include "ui.fullname" . | trunc 58 | trimSuffix "-")) .Values.auth.existingSecret -}}
{{- end -}}

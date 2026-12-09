# Kubex Autotuner

The Kubex Autotuner allows you to do GPU optimization on up to 8 GPUs for free, for life. Get access at: https://autotuner.kubex.ai/

Set `global.clusterName` to identify this cluster. Install or upgrade `kubex/kubex-crds` to version **1.21.0 or later** before installing Autotuner; this supplies the LocalProactivePolicy API. Production CRD version checks remain enabled.

The UI defaults to authenticated pod port-forwarding on `127.0.0.1:8080`, without a UI Service. Follow the [UI authentication and access instructions](../kubex-autotuner-ui/README.md#install), using Deployment `kubex-autotuner-ui` in your release namespace.

The `values-openshift.yaml` profile disables the UI. OpenShift UI support is deferred.

This chart does not enable the Log/Exec KV-cache sources or grant `pods/log` or `pods/exec` permissions.

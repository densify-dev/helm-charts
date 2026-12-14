# Kubex Autotuner

The Kubex Autotuner allows you to do GPU optimization on up to 8 GPUs for free, for life. Get access at: https://autotuner.kubex.ai/

## Namespace and local recommendations

Choose the installation namespace with Helm's `--namespace`. When the engine is enabled, `kubex-automation-engine.namespaceOverride` must be empty or equal to that release namespace. This restriction applies only to this umbrella chart, not the standalone engine chart.

The generated recommendations ConfigMap key follows `kubex-automation-engine.localRecommendations.fileName`, defaulting to `recommendations.json` when empty. If you set a custom `localRecommendations.configMapName`, create that ConfigMap in the release namespace with the matching filename key.


# vLLM KV-cache sizing

vLLM reserves a fixed share of the GPU memory it sees when it starts, and fills it with KV-cache blocks. Its memory usage therefore shows that reservation, not what it needs. Autotuner (`LocalProactivePolicy`) sizes a vLLM container's GPU fraction from its KV-cache occupancy instead: the memory the engine needs to hold the blocks in use, and never less than one request at `--max-model-len`, both with headroom.

KV-cache sizing is off by default. With it off, Autotuner detects vLLM containers from their pod spec and doesn't size them: they're skipped with `vllm-kv-sizing` and keep the fraction they run with. Turn it on to automate their GPU allocation.

## Enable KV-cache sizing

Set the switch on the LocalProactivePolicy:

```yaml
spec:
  analysis:
    gpu:
      memory:
        kvCacheSizing:
          enabled: true
```

The memory `requests` and `limits` signals then read KV-cache occupancy with their own statistic, percentile and headroom. A cache pinned with `--kv-cache-memory-bytes` or `--num-gpu-blocks-override` doesn't follow the fraction, so it's sized from its memory bytes instead.

Try it in `RecommendOnly` mode first to review the targets.

## Before you start

All of these are required:

- **KAI GPU sharing**, with HAMi-core in `HamiCore` mode or with `NvFractions`. See [GPU Sharing with KAI](./GPU-Sharing-with-KAI.md).
- **One vLLM engine per pod, on one GPU.**
- **An explicit `--max-model-len`** in the pod spec, as a number. Without it the container is skipped with `max-model-len-unknown`, since there's no floor that keeps vLLM able to start.
- **The vLLM metrics** `vllm:kv_cache_usage_perc`, `vllm:num_preemptions_total` and `vllm:cache_config_info`, scraped at least every 5 minutes with `namespace`, `pod`, `container` and `container_id` labels.
- **gpu-process-exporter**, for `kubex_gpu_container_memory_total_bytes`, the GPU memory each container sees.
- **The automation engine's own metrics**, scraped with `honor_labels`, for `kubex_pod_owner`.
- **The `kubex-autotuner` chart's recording rules** in Prometheus, which record KV-cache occupancy, preemptions and cache configs per workload and container. Include `kubex:vllm_kv_cache_coverage` to count history across cache sizes.
- **History.** Autotuner normally waits for `minimumHistory` of records for the current engine (24h by default). A cache that preempts requests can grow sooner.

Autotuner also needs the bytes of one KV-cache block. It reads them from the model's geometry, or, where RBAC allows, from vLLM's startup log or the model's `config.json` in the container. See [RBAC Guide](./RBAC-Guide.md#optional-vllm-log-and-exec-permissions) for those grants, which the `kubex-autotuner` chart turns on.

## History after a resize or restart

Restarting vLLM with the same engine configuration keeps its history. Changing the model, image or engine arguments withdraws the previous target. The new history starts on the first run that sees only the new engine, so the old engine's demand during the rollout doesn't count.

After a resize, Autotuner still uses demand at earlier cache sizes, measured in blocks in use. This works even without coverage records. The new cache can grow, but Autotuner won't shrink it until it has `minimumHistory` at that size.

The coverage rule counts each 5-minute interval with an occupancy record once, even if two cache sizes overlap during a rollout. It starts when you install the rule and doesn't backfill earlier intervals. Without the rule, or until coverage reaches `minimumHistory`, each new cache size must meet the history requirement on its own.

## Small changes

In `Apply` mode a new target replaces the previous one only when it moves by `minimumChangePercent` (default 5), so pods aren't restarted for a small step. When there's no previous target, as after the policy ran in `RecommendOnly`, which clears it, the fraction the pods already run stands in for it: a new target within `minimumChangePercent` of it keeps that fraction, and the pods aren't restarted for a step such as 0.30 to 0.31 GPU.

The running fraction isn't kept, and the new target replaces it, when:
- the change is larger than `minimumChangePercent`;
- the running fraction is under what the KV cache needs, or it's above one GPU;
- the live pods don't all run the container at the same fraction, or a pod was started under another sharing mode.

## When a vLLM container isn't sized

The policy reports a skip reason against memory:

| Reason | What it means |
|---|---|
| `vllm-kv-sizing` | KV-cache sizing is off. Enable it as above. |
| `short-history` | Neither the current cache size nor the engine's coverage records meet `minimumHistory`, a new size is waiting for its first preemption record, or a rollout is in progress. A larger recovery size waiting for that record doesn't withdraw the target. |
| `max-model-len-unknown` | `--max-model-len` isn't set as a number. |
| `kv-bytes-unknown` | No source gave the bytes per KV-cache block. |
| `kv-bytes-disagree` | Two sources of the bytes per block disagree. |
| `kv-layout-unverified` | Applying, and no source confirmed the model uses full attention. |
| `vllm-whole-gpu` | The engine sees the whole GPU while it runs on a slice. |
| `rules-missing` | A required recording rule's series is missing. Missing coverage records alone don't cause this skip. |

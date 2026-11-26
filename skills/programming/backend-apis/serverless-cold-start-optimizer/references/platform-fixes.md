# Platform Fixes

## Bundling and lazy loading

- Node: esbuild/rspack with tree-shaking and minification; AWS SDK v3 per-service clients (`@aws-sdk/client-dynamodb`);
  ESM output; source maps uploaded separately.
- Python: avoid importing heavy libraries at module load when only some paths need them:
  ```python
  def handler(event, ctx):
      if event.get("report"):
          import pandas as pd          # lazy: only report requests pay for it
  ```
  Strip tests/docs from wheels; prefer stdlib or lighter libraries; container images for large native deps.
- Initialise clients once at module level but connect lazily on first use.

## SnapStart (Lambda: Java, Python, .NET)

- Snapshot of the initialised environment restored on cold start (Java cold starts commonly drop from seconds to a few
  hundred ms).
- Priming: exercise code paths during init (before snapshot) so classes are loaded and JIT-warm.
- Restore hooks: re-create connections, refresh credentials and reseed randomness after restore (CRaC `afterRestore`,
  Python `@register_after_restore`).
- Requires published versions/aliases; small charges for caching and restore apply to Python and .NET.

## Native compilation

GraalVM native image (Spring Native/AOT, Quarkus, Micronaut) and .NET Native AOT cut startup to tens of ms; trade build
time and reflection configuration.

## Provisioned concurrency (Lambda)

```
needed ~ peak requests/s x p95 duration (s) for latency-critical traffic
```
- Apply to an alias; autoscale with Application Auto Scaling on `ProvisionedConcurrencyUtilization` (target ~0.7) and
  scheduled scaling for known peaks.
- Cost accrues while provisioned; compare against the latency SLO's value.

## Azure Functions

Flex Consumption with always-ready instances, or Premium plan pre-warmed instances; keep the app package small; use
isolated worker with ReadyToRun.

## Cloud Run / Cloud Functions (2nd gen)

`min-instances` for baseline, startup CPU boost, `cpu-throttling=false` for background work, smaller images (distroless),
and concurrency > 1 per instance so fewer instances start.

## Edge runtimes (Cloudflare Workers, Vercel Edge)

V8 isolates start in single-digit ms; limits on APIs, CPU time and bundle size make them suited to light request handling.

## Warmers

Scheduled pings keep one environment warm and do nothing for concurrent bursts; prefer provisioned concurrency or min
instances.

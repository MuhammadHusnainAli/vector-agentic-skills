---
name: serverless-cold-start-optimizer
description: "Measure and cut serverless cold starts on AWS Lambda, Azure Functions, Google Cloud Run/Functions and Vercel/Cloudflare: measuring the real cold-start rate and init duration from logs (REPORT Init Duration, traces) before optimising, the cold-start budget (download, runtime boot, init code, first request), runtime choice and its cost, package size and bundling (esbuild tree-shaking, slim Python wheels, lazy imports), SnapStart for Java, Python and .NET with restore hooks, GraalVM native images, provisioned concurrency and its autoscaling, Azure Premium and Flex Consumption always-ready instances, Cloud Run min instances and startup CPU boost, keeping connection setup out of the critical path, memory sizing, avoiding warm-up ping hacks, and when cold starts don't matter (async work). Reviews functions for heavy imports, giant bundles, blocking init I/O and guessed provisioned concurrency. Use when serverless latency spikes or p99 is dominated by cold starts."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# Serverless Cold Start Optimizer

Cold starts are usually blamed and rarely measured. On a busy function they hit well under 1% of requests, yet they can
own the p99. The fix depends on where the time goes: a 40 MB bundle, a framework that scans the classpath at boot, an SDK
that imports 300 modules, or a secrets call made before the first byte. This skill measures first, attributes the init
time, applies the cheap fixes (bundle, lazy-load, memory), and then the paid ones (SnapStart, provisioned concurrency,
min instances) sized from data.

## Trigger Conditions

Activate this skill when the user:
- Sees latency spikes or high p99 on Lambda, Azure Functions, Cloud Run/Functions or edge functions
- Asks about SnapStart, provisioned concurrency, min instances, warmers or runtime choice for latency
- Ships large serverless bundles or heavyweight frameworks (Spring, NestJS, Django) on functions

Function design: [aws-lambda-function-writer](../aws-lambda-function-writer/SKILL.md). Deployment config: [serverless-framework-config-writer](../serverless-framework-config-writer/SKILL.md).

## Workflow

```
1. MEASURE   -> cold-start rate and init duration per function (references/measure-and-attribute.md)
2. MATTER?   -> sync user-facing paths only; async/queue work rarely needs fixing
3. ATTRIBUTE -> package size, runtime boot, imports, init I/O (profile init with -X importtime, --cpu-prof, tracing)
4. CHEAP     -> bundle and tree-shake, lazy-load rarely used deps, drop unused SDK clients, more memory (more CPU)
5. RUNTIME   -> SnapStart (Java/Python/.NET), native images, lighter frameworks, arm64
6. PAID      -> provisioned concurrency / always-ready / min instances, sized from concurrency at peak (references/platform-fixes.md)
7. VERIFY    -> compare init duration and p99 before/after; alert on regressions in CI (bundle size budget)
```

## Typical Init Costs

| Cause | Typical cost | Fix |
|-------|--------------|-----|
| Node bundle unminified with full aws-sdk/node_modules | 300-1,500 ms | esbuild bundle, SDK v3 modular clients, externalise nothing unused |
| Python heavy imports (pandas, boto3 resources, ML libs) | 500 ms-several s | Lazy import inside the code path, slimmer libraries, layers don't help speed |
| Java with Spring Boot | 2-10 s | SnapStart with priming, Spring AOT/GraalVM native, Micronaut/Quarkus |
| .NET | 300-1,500 ms | Native AOT, ReadyToRun, SnapStart |
| Secret/config fetch at init | 50-300 ms per call | Parameters/Secrets extension cache, fetch in parallel, fewer secrets |
| DB connection at init | 50-500 ms (TLS) | Lazy connect, RDS Proxy, HTTP-based data APIs |
| Low memory setting | Slower everything (less CPU) | Raise memory; measure cost per request |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| CS001 | high | Optimising without measured cold-start rate and init duration |
| CS002 | medium | Unbundled packages or whole SDKs imported for one client |
| CS003 | medium | Heavy imports at module load for rarely used paths |
| CS004 | medium | Sequential network calls during init |
| CS005 | medium | Provisioned concurrency/min instances sized by guess (idle cost or still cold) |
| CS006 | low | Scheduled "warmer" pings instead of platform features (they warm one instance only) |
| CS007 | low | SnapStart enabled without restore hooks (stale connections, duplicated randomness) |

## Output

Measurement queries, attribution of init time, prioritised fixes with expected savings, platform configuration
(SnapStart, provisioned concurrency, min instances) with cost, and a regression guard.

## Additional Resources

| File | Content |
|------|---------|
| [measure-and-attribute.md](references/measure-and-attribute.md) | Log queries per platform, cold-start rate math, profiling init per runtime, bundle budgets |
| [platform-fixes.md](references/platform-fixes.md) | Bundling, lazy loading, SnapStart, native images, provisioned concurrency sizing, Azure, Cloud Run, edge runtimes |

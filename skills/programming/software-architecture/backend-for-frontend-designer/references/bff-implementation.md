# BFF Implementation

## Parallel fan-out with partial responses (TypeScript)

```ts
async function homeScreen(userId: string, signal: AbortSignal) {
  const withTimeout = <T>(p: (s: AbortSignal) => Promise<T>, ms: number) =>
    p(AbortSignal.any([signal, AbortSignal.timeout(ms)]));
  const [profile, orders, recs, banners] = await Promise.allSettled([
    withTimeout((s) => profiles.get(userId, { signal: s }), 300),
    withTimeout((s) => ordersApi.recent(userId, { signal: s, limit: 3 }), 400),
    withTimeout((s) => recommendations.forUser(userId, { signal: s }), 250),
    withTimeout((s) => cms.banners("home", { signal: s }), 200),
  ]);
  if (profile.status === "rejected") throw new UpstreamError("profile");         // essential
  return {
    greeting: `Hi ${profile.value.firstName}`,
    recentOrders: orders.status === "fulfilled" ? orders.value.map(toOrderCard) : [],   // optional: degrade
    recommendations: recs.status === "fulfilled" ? recs.value.slice(0, 10) : fallbackRecs,
    banners: banners.status === "fulfilled" ? banners.value : [],
    partial: [orders, recs, banners].some((r) => r.status === "rejected"),
  };
}
```
Mark each downstream as essential (fail the screen) or optional (degrade); keep the overall budget below the client's
timeout.

## Kotlin (coroutines)

```kotlin
coroutineScope {
  val profile = async { withTimeout(300) { profiles.get(userId) } }
  val recs = async { withTimeoutOrNull(250) { recommendations.forUser(userId) } ?: fallbackRecs }
  HomeScreen(profile.await(), recs.await())
}
```

## Go

`errgroup.WithContext` plus `context.WithTimeout` per call; optional calls swallow errors and fill defaults.

## Caching and coalescing

Cache reference data (categories, config, CMS content) in the BFF with short TTLs; coalesce identical concurrent
requests (singleflight); use HTTP caching headers for cacheable screens.

## Observability

Trace each fan-out (one span per downstream); metrics for partial responses per downstream; per-screen latency SLOs;
client version as a dimension.

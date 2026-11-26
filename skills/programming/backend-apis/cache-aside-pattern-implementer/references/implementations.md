# Implementations

## Python (asyncio, redis.asyncio)

```python
import asyncio, json, random, time

_inflight: dict[str, asyncio.Future] = {}
MISS = object()

async def get_or_load(r, key, loader, ttl, *, soft_ttl=None, negative_ttl=60):
    try:
        raw = await asyncio.wait_for(r.get(key), timeout=0.05)
    except Exception:                                   # Redis slow/down: fall back (bounded by a semaphore upstream)
        metrics.cache_error(key); return await loader()
    if raw is not None:
        env = json.loads(raw)
        if soft_ttl and env["t"] + soft_ttl < time.time():
            asyncio.create_task(_refresh(r, key, loader, ttl, soft_ttl, negative_ttl))   # stale-while-revalidate
        metrics.hit(key)
        return None if env.get("n") else env["v"]
    metrics.miss(key)
    if key in _inflight:                                # single-flight within this process
        return await asyncio.shield(_inflight[key])
    fut = asyncio.get_running_loop().create_future(); _inflight[key] = fut
    try:
        value = await _refresh(r, key, loader, ttl, soft_ttl, negative_ttl)
        fut.set_result(value); return value
    except Exception as e:
        fut.set_exception(e); raise
    finally:
        _inflight.pop(key, None)

async def _refresh(r, key, loader, ttl, soft_ttl, negative_ttl):
    value = await loader()
    env = {"t": time.time(), "v": value} if value is not None else {"t": time.time(), "n": 1}
    jittered = int((ttl if value is not None else negative_ttl) * random.uniform(0.9, 1.1))
    try:
        await r.set(key, json.dumps(env), ex=jittered)
    except Exception:
        metrics.cache_error(key)
    return value
```

## TypeScript (ioredis)

```ts
const inflight = new Map<string, Promise<unknown>>();
export async function getOrLoad<T>(key: string, loader: () => Promise<T | null>, ttlSec: number): Promise<T | null> {
  try {
    const raw = await withTimeout(redis.get(key), 50);
    if (raw !== null) { const env = JSON.parse(raw); return env.n ? null : env.v; }
  } catch { metrics.cacheError(key); return loader(); }
  const existing = inflight.get(key) as Promise<T | null> | undefined;
  if (existing) return existing;
  const p = (async () => {
    const v = await loader();
    const ttl = Math.round((v === null ? 60 : ttlSec) * (0.9 + Math.random() * 0.2));
    redis.set(key, JSON.stringify(v === null ? { n: 1 } : { v }), "EX", ttl).catch(() => metrics.cacheError(key));
    return v;
  })().finally(() => inflight.delete(key));
  inflight.set(key, p);
  return p;
}
```

## Go (go-redis + singleflight)

```go
var group singleflight.Group

func GetOrLoad[T any](ctx context.Context, rdb *redis.Client, key string, ttl time.Duration, load func(context.Context) (*T, error)) (*T, error) {
    cctx, cancel := context.WithTimeout(ctx, 50*time.Millisecond)
    raw, err := rdb.Get(cctx, key).Bytes(); cancel()
    if err == nil { var v T; if json.Unmarshal(raw, &v) == nil { return &v, nil } }
    v, err, _ := group.Do(key, func() (any, error) {
        val, err := load(ctx)
        if err != nil || val == nil { return val, err }
        b, _ := json.Marshal(val)
        j := time.Duration(float64(ttl) * (0.9 + rand.Float64()*0.2))
        _ = rdb.Set(context.WithoutCancel(ctx), key, b, j).Err()
        return val, nil
    })
    if err != nil { return nil, err }
    return v.(*T), nil
}
```

## Java (Spring + Caffeine L1 + Redis L2)

Use Spring Cache with a two-level `CacheManager` (Caffeine with `refreshAfterWrite` for L1, Redis with TTL for L2), or
Caffeine's `AsyncLoadingCache` which coalesces concurrent loads per key. Configure Lettuce timeouts (`commandTimeout`
~50 ms) and a Resilience4j circuit breaker around Redis.

## Batch (get_many)

```python
async def get_many(r, ids, key_fn, load_many, ttl):
    keys = [key_fn(i) for i in ids]
    cached = await r.mget(keys)
    result, missing = {}, []
    for i, raw in zip(ids, cached):
        if raw is None: missing.append(i)
        else: result[i] = json.loads(raw)["v"]
    if missing:
        loaded = await load_many(missing)                  # one DB query: WHERE id = ANY(:ids)
        pipe = r.pipeline()
        for i, v in loaded.items():
            pipe.set(key_fn(i), json.dumps({"v": v}), ex=int(ttl * random.uniform(0.9, 1.1)))
            result[i] = v
        await pipe.execute()
    return [result.get(i) for i in ids]
```

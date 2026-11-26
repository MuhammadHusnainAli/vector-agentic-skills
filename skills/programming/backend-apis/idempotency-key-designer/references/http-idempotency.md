# HTTP Idempotency

## Schema

```sql
CREATE TABLE idempotency_keys (
  account_id       text NOT NULL,
  endpoint         text NOT NULL,               -- 'POST /v1/payments'
  key              text NOT NULL,
  fingerprint      bytea NOT NULL,
  status           text NOT NULL,               -- in_progress | completed
  locked_until     timestamptz,
  response_status  int,
  response_headers jsonb,
  response_body    jsonb,
  resource_id      text,                        -- e.g. the created payment ID
  created_at       timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (account_id, endpoint, key)
);
CREATE INDEX ON idempotency_keys (created_at);  -- expiry sweeps (or partition by day)
```

## Middleware (pseudo-code)

```python
def idempotent(handler):
    def wrapped(req):
        key = req.headers.get("Idempotency-Key")
        if not key:
            return handler(req) if not REQUIRED else problem(400, "idempotency_key_required")
        fp = sha256(canonical_json(req.body) + req.path.encode())
        with db.transaction():
            row = db.insert_or_get(account=req.account, endpoint=req.route, key=key, fingerprint=fp,
                                   status="in_progress", locked_until=now() + 30s)
            if row.existed:
                if row.fingerprint != fp:          return problem(422, "idempotency_key_reused")
                if row.status == "completed":      return replay(row)
                if row.locked_until > now():       return problem(409, "idempotency_key_in_progress", retry_after=1)
                # lock expired: previous attempt crashed; take over
            response = handler(req)                # same transaction when the work is in this DB
            if response.status < 500:
                db.complete(row, response)
            else:
                db.delete(row)                     # let a retry run again
        return response
    return wrapped
```
When the work calls external systems (payment provider), commit the in-progress record first, call the provider with a
derived key (`f"{account}:{key}"`), then store the result: a crash in between resumes safely because the provider
dedupes too.

## Canonical fingerprint

Sort JSON keys, normalise numbers and whitespace; include path and relevant query parameters; exclude volatile headers.

## Replay rules

| Original outcome | Retry gets |
|------------------|-----------|
| 2xx | Same status and body |
| 4xx caused by the request (validation, declined card) | Same 4xx (final) |
| 5xx before side effects | Record deleted; retry executes |
| Timeout while in progress | 409 until finished, then the stored response |

## Client guidance (publish in docs)

- Generate a UUIDv4 per logical operation; reuse it for every retry of that operation; never reuse across operations.
- Retry on network errors, 409 in-progress, 429 and 5xx with backoff.
- Keys valid for 24 hours.

## Storage at scale

- Database table: simplest and transactional with the work; at high volume partition by day and drop partitions.
- Redis: `SET key value NX PX 86400000` for the lock + store the response; fast, but not transactional with the database:
  only when the work itself is idempotent or external.
- Size: requests/s with keys x window x record size. 10k writes/s x 86,400 s x 1 KB = ~864 GB/day: store compact
  responses (status + resource ID) and shorten windows where possible.

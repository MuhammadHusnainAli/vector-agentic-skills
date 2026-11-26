# Client Patterns

## Producer settings

| Setting | Value | Why |
|---------|-------|-----|
| `acks` | `all` | Wait for in-sync replicas |
| `enable.idempotence` | `true` (default in modern clients) | No duplicates from producer retries; ordering kept |
| `compression.type` | `zstd` or `lz4` | 2-5x smaller on text payloads |
| `linger.ms` | 5-20 | Bigger batches, much higher throughput, small latency cost |
| `batch.size` | 64-256 KB | |
| `delivery.timeout.ms` | e.g. 120000 | Upper bound for retries |
| Key | Entity ID that needs ordering | Same key -> same partition |

Handle send failures (callbacks/futures): log, retry at the application level only if the error isn't already retried,
and never ignore them.

## Consumer loop (Java)

```java
props.put("enable.auto.commit", "false");
props.put("isolation.level", "read_committed");
props.put("partition.assignment.strategy", "org.apache.kafka.clients.consumer.CooperativeStickyAssignor");
props.put("group.instance.id", podName);              // static membership: restarts don't trigger rebalances
props.put("max.poll.records", "200");
props.put("max.poll.interval.ms", "300000");
try (var consumer = new KafkaConsumer<String, Event>(props)) {
  consumer.subscribe(List.of("orders.events.v1"));
  while (running) {
    var records = consumer.poll(Duration.ofMillis(500));
    for (var r : records) {
      try { handler.handle(r.value()); }                 // idempotent: dedupe by event ID
      catch (RetryableException e) { retryProducer.send(toRetryTopic(r, e)); }
      catch (Exception e) { dlqProducer.send(toDlq(r, e)); }
    }
    consumer.commitSync();                               // after the batch is processed
  }
}
```

## Go (franz-go)

```go
cl, _ := kgo.NewClient(kgo.SeedBrokers(brokers...), kgo.ConsumerGroup("billing"), kgo.ConsumeTopics("orders.events.v1"),
    kgo.DisableAutoCommit(), kgo.Balancers(kgo.CooperativeStickyBalancer()))
for {
    fetches := cl.PollFetches(ctx)
    fetches.EachRecord(func(r *kgo.Record) { process(ctx, r) })
    if err := cl.CommitUncommittedOffsets(ctx); err != nil { log.Error(err) }
}
```

## Python (confluent-kafka)

```python
c = Consumer({"bootstrap.servers": BROKERS, "group.id": "billing", "enable.auto.commit": False,
              "partition.assignment.strategy": "cooperative-sticky", "isolation.level": "read_committed"})
c.subscribe(["orders.events.v1"])
while running:
    msgs = c.consume(num_messages=200, timeout=0.5)
    for m in msgs:
        if m.error(): continue
        handle(m)                      # idempotent
    if msgs: c.commit(asynchronous=False)
```

## Node (KafkaJS / confluent-kafka-javascript)

Use `eachBatch` with manual `resolveOffset` + `commitOffsetsIfNecessary` after processing, `heartbeat()` during long
batches, and `autoCommit: false`.

## Retries and dead letters

```
orders.events.v1 -> handler fails (retryable) -> orders.events.v1.retry.1m -> .retry.10m -> .dlq
```
- Retry topics with increasing delays (consumers wait until `timestamp + delay`); keep headers: original topic,
  partition, offset, error, attempt count.
- Non-retryable errors (validation, poison) go straight to the DLQ.
- Retrying via separate topics breaks per-key ordering; if ordering matters, pause the partition or park the key.
- Alert on DLQ rate; provide a tool to replay DLQ messages after fixes.

## Exactly-once (Kafka to Kafka)

Producer with `transactional.id`, `initTransactions()`, then per batch: `beginTransaction()`, produce outputs,
`sendOffsetsToTransaction(offsets, groupMetadata)`, `commitTransaction()`. Consumers downstream read with
`isolation.level=read_committed`. Side effects outside Kafka (DB writes, emails) still need idempotency.

## Schemas

Register Avro/Protobuf/JSON Schema in a schema registry with BACKWARD (or FULL) compatibility; producers serialise with
the registry serializer (schema ID in the payload); consumers tolerate unknown fields. Name topics
`<domain>.<entity>.<event-type>.v<major>`.

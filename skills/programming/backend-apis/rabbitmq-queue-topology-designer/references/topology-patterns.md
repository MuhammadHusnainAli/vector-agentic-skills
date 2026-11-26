# Topology Patterns

## Events (pub/sub)

```
producer --(routing key "order.created")--> [topic exchange: orders.events]
     binding "order.*"        -> queue billing.orders.events      (quorum)  -> billing service
     binding "order.created"  -> queue email.order-created         (quorum)  -> email service
     binding "#"              -> stream analytics.orders           (stream)  -> analytics
```
Each subscribing service owns its queue; producers know only the exchange.

## Commands (work queue)

```
[direct exchange: billing.commands] --("charge")--> queue billing.charge (quorum, competing consumers)
```

## Retries with delays and dead-lettering

```
queue billing.charge (x-dead-letter-exchange=billing.retry, delivery-limit=10)
  consumer nacks (requeue=false) on retryable failure
-> [billing.retry exchange] -> queue billing.charge.retry.30s (x-message-ttl=30000, x-dead-letter-exchange=billing.commands)
-> back to billing.charge after 30 s
after N attempts (count in x-death header) -> publish to billing.charge.parking-lot (manual inspection, alert)
```
Alternatives: the delayed message exchange plugin (`x-delayed-message`) for per-message delays; quorum queue
`delivery-limit` to stop poison messages looping.

## Settings per queue

| Argument | Purpose |
|----------|---------|
| `x-queue-type: quorum` | Replicated, durable |
| `x-dead-letter-exchange` (+ routing key) | Where rejected/expired messages go |
| `x-delivery-limit` | Quorum: dead-letter after N redeliveries |
| `x-max-length` / `x-max-length-bytes` + `x-overflow: reject-publish` | Bound backlog; push back on publishers |
| `x-message-ttl` | Expire stale messages (time-sensitive work) |
| `x-single-active-consumer` | Ordered processing with failover |

Prefer policies (`rabbitmqctl set_policy`) over hard-coded arguments so limits can change without redeclaring queues.

## Priorities

Classic queues support `x-max-priority` (keep it small, e.g. 5). Often better: separate queues per priority with more
consumers on the urgent one.

## RPC

Direct reply-to (`amq.rabbitmq.reply-to`) with correlation IDs and timeouts; prefer HTTP/gRPC for synchronous calls.

## Naming

- Exchanges: `<domain>.events`, `<domain>.commands`, `<domain>.retry`
- Queues: `<consumer-service>.<purpose>` (`billing.order-events`)
- Routing keys: `<entity>.<event>` (`order.created`, `order.refunded`)

## RabbitMQ or Kafka?

| Need | Better fit |
|------|-----------|
| Per-message routing, priorities, delays, competing consumers with acks | RabbitMQ |
| Replay history, very high throughput logs, many independent consumers over the same data | Kafka (or RabbitMQ streams) |
| Strict per-key ordering at scale | Kafka (partitions) |

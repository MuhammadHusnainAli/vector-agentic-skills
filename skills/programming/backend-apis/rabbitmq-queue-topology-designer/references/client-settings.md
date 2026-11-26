# Client Settings

## Publishing

- One long-lived connection per process, a few channels (one per thread); never connect per message.
- Publisher confirms: wait for broker acks (batch or async), retry unconfirmed messages (with idempotent consumers).
- `mandatory=true` and handle `basic.return` so unroutable messages aren't silently dropped (or use an alternate exchange).
- Persistent messages (`delivery_mode=2`) for durable queues; message IDs for deduplication.

## Consuming

- Manual acks: ack after processing; nack with `requeue=false` to dead-letter; avoid `requeue=true` loops.
- Prefetch (`basic.qos`): start around 10-100 for fast handlers, lower for slow ones; measure. Unlimited prefetch piles
  messages on one consumer; prefetch 1 starves throughput.
- Consumer timeout (default 30 min in recent versions): unacked messages are redelivered if a consumer holds them too long.
- Graceful shutdown: cancel consumption, finish in-flight work, ack, close.

## Code

**Python (pika / aio-pika)**
```python
channel.confirm_delivery()
channel.basic_publish("orders.events", "order.created", body, properties=pika.BasicProperties(
    delivery_mode=2, message_id=event_id, content_type="application/json"), mandatory=True)

channel.basic_qos(prefetch_count=50)
def on_message(ch, method, props, body):
    try:
        handle(json.loads(body)); ch.basic_ack(method.delivery_tag)
    except Retryable:
        ch.basic_nack(method.delivery_tag, requeue=False)        # -> DLX retry chain
channel.basic_consume("billing.order-events", on_message)
```

**Node (amqplib)**: `createConfirmChannel()`, `ch.publish(...); await ch.waitForConfirms()`, `ch.prefetch(50)`,
`ch.consume(q, msg => { ...; ch.ack(msg) }, { noAck: false })`.

**Java (Spring AMQP)**: `spring.rabbitmq.publisher-confirm-type=correlated`, `publisher-returns=true`,
`listener.simple.acknowledge-mode=manual` (or auto with proper exception handling), `prefetch=50`,
`default-requeue-rejected=false`.

**Go (amqp091-go)**: `ch.Confirm(false)`, `ch.NotifyPublish`, `ch.Qos(50, 0, false)`, `d.Ack(false)` / `d.Nack(false, false)`.

## Monitoring and alarms

- Queue depth and age of oldest message per queue; consumer count; publish/deliver/ack rates; redelivery rate.
- Memory and disk alarms block publishers cluster-wide: alert well before thresholds.
- Unacked message counts per consumer (stuck consumers).
- Quorum queue leader distribution and Raft health.

## Capacity

- Quorum queues: 3-node clusters minimum (5 for higher fault tolerance); throughput per queue is bounded by its leader;
  spread hot workloads over several queues (sharding by routing key with consistent-hash exchange).
- Keep queues short: RabbitMQ is fastest with small backlogs; long backlogs belong in streams or Kafka.

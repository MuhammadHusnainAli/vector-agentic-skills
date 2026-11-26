# Trigger Code

## Service Bus (C# isolated worker)

```csharp
public class OrderHandler(IOrderService orders, ILogger<OrderHandler> log)
{
    [Function(nameof(OrderHandler))]
    public async Task Run(
        [ServiceBusTrigger("orders", Connection = "ServiceBus", AutoCompleteMessages = false)] ServiceBusReceivedMessage msg,
        ServiceBusMessageActions actions)
    {
        try
        {
            await orders.ApplyAsync(msg.MessageId, msg.Body.ToObjectFromJson<Order>());   // idempotent on MessageId
            await actions.CompleteMessageAsync(msg);
        }
        catch (ValidationException ex)
        {
            await actions.DeadLetterMessageAsync(msg, deadLetterReason: "invalid", deadLetterErrorDescription: ex.Message);
        }
        // other exceptions: lock expires / abandon -> redelivery up to MaxDeliveryCount, then DLQ
    }
}
```
App setting `ServiceBus__fullyQualifiedNamespace=myns.servicebus.windows.net` with the function's managed identity granted
"Azure Service Bus Data Receiver".

## Event Hubs batch (TypeScript, v4)

```ts
app.eventHub("telemetry", {
  connection: "EventHub", eventHubName: "telemetry", cardinality: "many",
  handler: async (events: unknown[], ctx) => {
    for (const [i, ev] of events.entries()) {
      try { await process(ev); }
      catch (err) { await deadLetter(ev, ctx.triggerMetadata?.sequenceNumberArray?.[i], err); }  // never throw the batch
    }
  },
});
```
The checkpoint advances after the function returns; throwing either replays the whole batch (with a retry policy) or
skips it. Handle per event and record failures yourself.

## Queue Storage (Python v2)

```python
app = func.FunctionApp()

@app.queue_trigger(arg_name="msg", queue_name="thumbnails", connection="Storage")
def make_thumbnail(msg: func.QueueMessage) -> None:
    job = json.loads(msg.get_body())
    if already_done(job["imageId"]):      # idempotency
        return
    render(job)
```
Messages failing `maxDequeueCount` times go to `thumbnails-poison`; alert on it.

## Timer

```csharp
[Function("Nightly")] public Task Run([TimerTrigger("0 0 2 * * *")] TimerInfo t) => job.RunAsync();   // 6-field NCRONTAB, UTC by default
```
Runs once across instances (blob lease). Make runs idempotent and resumable; check `t.IsPastDue`.

## HTTP

Return quickly; for long work enqueue and return 202 with a status URL, or use the Durable Functions HTTP async pattern.

## Durable Functions patterns

| Pattern | Use |
|---------|-----|
| Function chaining | Ordered steps with state |
| Fan-out/fan-in | Parallel activities then aggregate |
| Async HTTP API | Long operations with status endpoint |
| Monitor | Polling with flexible intervals |
| Human interaction | Wait for external events with timeouts |
| Entities | Small stateful objects (counters, aggregates) |

Orchestrators must be deterministic: use `context.CurrentUtcDateTime`, call I/O only via activities, no random/GUIDs except
`context.NewGuid()`. Version orchestrations carefully when changing in-flight logic.

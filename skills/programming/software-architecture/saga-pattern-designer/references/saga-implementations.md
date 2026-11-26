# Saga Implementations

## Orchestration vs choreography

| | Orchestration | Choreography |
|---|---------------|--------------|
| State | Central, queryable per saga | Spread across services |
| Change | Edit one workflow | Change several services' handlers |
| Coupling | Orchestrator knows participants | Participants know events |
| Fits | 4+ steps, compensations, deadlines | 2-3 steps, simple reactions |

## Temporal (TypeScript)

```ts
export async function placeOrder(order: Order): Promise<void> {
  const compensations: Array<() => Promise<void>> = [];
  try {
    await acts.createOrder(order);                     compensations.unshift(() => acts.rejectOrder(order.id));
    await acts.reserveStock(order);                    compensations.unshift(() => acts.releaseStock(order.id));
    const auth = await acts.authorisePayment(order);   compensations.unshift(() => acts.voidAuthorisation(auth.id));
    await acts.capturePayment(auth.id);                // pivot
  } catch (err) {
    for (const c of compensations) await c();          // activities retried per their retry policy
    throw err;
  }
  await acts.createShipment(order);                    // retriable: activity retry policy with no max attempts
  await acts.confirmOrder(order.id);
}
```
Temporal persists workflow state and retries activities; activities must be idempotent (pass `workflowId + step` as the
idempotency key).

## AWS Step Functions

Task states per step with Retry; Catch on each compensatable step routes to the compensation chain (see
step-functions-workflow-designer saga example). Standard workflows for long sagas.

## Choreography

```
OrderCreated(PENDING) -> Inventory reserves -> StockReserved -> Payments authorises -> PaymentAuthorised
  -> Orders confirms ... ; failures publish StockUnavailable / PaymentDeclined -> upstream services compensate
```
Each service uses the outbox to publish and an inbox/idempotency table to consume. Add a saga tracker (projection of
events per correlation ID) so operators can see where each saga is.

## Hand-rolled orchestrator

State machine table + persisted saga state + command messages sent via outbox + replies consumed idempotently; a timer
service (scheduled messages or a polling job) handles deadlines. Use only when an engine isn't available; engines solve
persistence, retries, timers and visibility.

## Other engines

Camunda 8/Zeebe (BPMN), MassTransit state machines (.NET), Axon sagas (Java), NServiceBus sagas, Dapr workflows,
Netflix Conductor/Orkes.

## Monitoring

Sagas by status, age of running sagas vs deadline, compensation rate per step, stuck sagas (no progress for X), manual
resolution queue size. Each saga instance viewable with its step history.

# Hosting and host.json

## host.json essentials

```json
{
  "version": "2.0",
  "functionTimeout": "00:10:00",
  "extensions": {
    "serviceBus": { "prefetchCount": 0, "maxConcurrentCalls": 16, "maxConcurrentSessions": 8, "autoCompleteMessages": false },
    "eventHubs": { "maxEventBatchSize": 100, "batchCheckpointFrequency": 1, "prefetchCount": 300 },
    "queues": { "batchSize": 16, "newBatchThreshold": 8, "maxDequeueCount": 5, "visibilityTimeout": "00:00:30" }
  },
  "logging": { "applicationInsights": { "samplingSettings": { "isEnabled": true, "excludedTypes": "Request" } } }
}
```
Per-instance concurrency x instances = load on downstream systems; cap scale-out (`functionAppScaleLimit` /
maximum instance count) when a database can't take more.

## Retry policies

Function-level retry policies (fixed delay or exponential backoff) apply to Timer, Event Hubs, Kafka and Cosmos DB
triggers. Service Bus and Storage queues use their own redelivery counts.

## Identity-based connections

```
ServiceBus__fullyQualifiedNamespace = myns.servicebus.windows.net
Storage__accountName                 = mystorage
EventHub__fullyQualifiedNamespace    = myhub.servicebus.windows.net
```
Grant data-plane roles to the function app's managed identity. Secrets that remain: Key Vault references
(`@Microsoft.KeyVault(SecretUri=...)`).

## Hosting plans

| Plan | Fits | Notes |
|------|------|-------|
| Flex Consumption | Most event-driven apps | Per-function scaling, always-ready instances, VNet integration, instance memory choice |
| Consumption (legacy) | Simple low-volume apps | Cold starts, 10-minute max duration, no VNet |
| Premium (Elastic) | Latency-sensitive, VNet, long runs | Pre-warmed instances, unbounded duration |
| Dedicated (App Service) | Existing App Service capacity | Manual/auto scale |
| Container Apps | Containers, KEDA scaling, sidecars | Functions programming model on ACA |

## Monitoring

Application Insights: failures by function, dependency latency, Service Bus DLQ depth and Event Hubs consumer lag (Azure
Monitor metrics), poison queue length, instance count; alerts on each.

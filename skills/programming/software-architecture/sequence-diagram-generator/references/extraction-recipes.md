# Extraction Recipes

## From traces (OpenTelemetry)

1. Pick a representative trace (and a failing one) for the scenario in Jaeger/Tempo/Honeycomb/Datadog.
2. Each service = participant; each client span -> server span pair = a message; span kind PRODUCER/CONSUMER = async.
3. Collapse internal spans (DB queries) into notes unless the DB is a participant at this level.
4. Order by span start time; parallel children become `par`.
5. Use the failing trace for the `alt` branch.

## From code

- Start at the entry point (controller/handler); follow calls that cross a boundary (HTTP clients, DB, queues).
- Mark awaits/blocking calls as sync; publish/send without await as async.
- Note try/catch, retries and timeouts: they become alt/loop blocks.

## From logs

Correlate by request/trace ID; sort by timestamp; map log sources to participants. Good for incident write-ups.

## From API specs

OpenAPI operations give request/response pairs; AsyncAPI channels give async messages; combine with the use case to order
them.

## Granularity rules

| Level | Participants | Use |
|-------|--------------|-----|
| System | Users, your system as one box, external systems | Business process, stakeholders |
| Service | Services, queues, databases | Design reviews, ops |
| Component | Classes/modules inside one service | Code reviews, complex logic |

Stay on one level per diagram; link to a deeper diagram for detail.

## Sources

UML 2.5 specification (interaction diagrams); Mermaid sequence diagram documentation; PlantUML sequence diagram
guide; Martin Fowler, *UML Distilled*.

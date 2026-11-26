# From Board to Architecture

## Harvest checklist

- [ ] Photograph/export the whole board and each section
- [ ] Digitise events in order (spreadsheet or event catalogue)
- [ ] List hotspots with owner and next action
- [ ] Record terms that caused confusion (glossary candidates)
- [ ] Share within 48 hours with participants

## Candidate bounded contexts

Pivotal events and swimlanes suggest boundaries: events between two pivotal events, used by the same people with the
same language, form a candidate context. Validate with the language heuristics in ddd-bounded-context-mapper.

## Outputs

| Board element | Becomes |
|---------------|---------|
| Orange events (Process/Design Level) | Domain event catalogue entries (domain-event-catalog-writer) |
| Commands + actors | API operations, user stories (user-story-writer) |
| Policies | Event handlers, sagas, business rules |
| Read models | Screens, queries, projections |
| External systems | Integrations, ACLs |
| Aggregates (Design Level) | Aggregate designs (ddd-aggregate-designer) |
| Hotspots | Spikes, ADRs, questions for experts, backlog items |
| Confusing terms | Ubiquitous language glossary entries |

## Follow-up rhythm

Big Picture once per major initiative; Process/Design Level per feature area; revisit the board when the business changes.

## Sources

Alberto Brandolini, *Introducing EventStorming* (Leanpub) and eventstorming.com; DDD Crew EventStorming glossary and
cheat sheet; Paul Rayner, "EventStorming Handbook".

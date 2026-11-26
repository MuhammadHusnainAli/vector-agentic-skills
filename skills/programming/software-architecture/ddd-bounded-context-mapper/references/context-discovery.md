# Context Discovery

## Boundary heuristics

| Heuristic | Signal |
|-----------|--------|
| Language | Same word, different meaning or attributes ("Product", "Account", "Policy") |
| Business capability | Distinct thing the business does, with its own experts |
| Pivotal events | Events in event storming where the process hands over (OrderPlaced -> fulfilment) |
| Different rates of change | Rules that change for different reasons and people |
| Team ownership | One team can own the context end to end |
| Data lifecycle | Different owners create and change the data |

## Bounded Context Canvas (DDD Crew)

| Section | Content |
|---------|---------|
| Name and purpose | One sentence on what it's for |
| Strategic classification | Core/supporting/generic; business model role; evolution (genesis to commodity) |
| Domain roles | Specification, execution, analysis, gateway, etc. |
| Inbound communication | Commands, queries, events received, from which contexts |
| Outbound communication | What it sends, to whom |
| Ubiquitous language | Key terms with definitions |
| Business decisions | Key rules and policies |
| Assumptions and open questions | |

## Core Domain Chart

Plot contexts on business differentiation (y) vs model complexity (x): high/high = core (invest), low differentiation +
high complexity = buy or simplify, low/low = generic.

## Team alignment

- Each context owned by one team; a team may own several small contexts.
- Context boundaries crossing team boundaries create coordination costs; adjust teams or contexts (inverse Conway).
- Use Team Topologies interaction modes: collaboration (partnership), X-as-a-service (open host service), facilitating.

## Sources

Eric Evans, *Domain-Driven Design* (2003), Part IV Strategic Design; Vaughn Vernon, *Domain-Driven Design Distilled*;
Vlad Khononov, *Learning Domain-Driven Design*; DDD Crew Bounded Context Canvas and Context Mapping cheat sheet
(github.com/ddd-crew).

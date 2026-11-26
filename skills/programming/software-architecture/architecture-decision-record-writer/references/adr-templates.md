# ADR Templates

## Nygard (classic)

```markdown
# 7. Use PostgreSQL for the order service

Date: 2026-11-27

## Status

Proposed

## Context

Orders need multi-row transactions (order + lines + reservations), ad hoc reporting queries, and ~2k writes/s at peak
(see capacity estimate). The team runs PostgreSQL elsewhere; DynamoDB is used by two other teams.

## Decision

Use PostgreSQL 17 (Aurora) with one schema per module.

## Consequences

+ Transactions and SQL reporting without extra infrastructure.
+ Existing operational knowledge.
- Vertical write scaling limit around 10-20k writes/s: revisit if peak writes exceed 8k/s.
- Schema migrations must be backwards compatible for zero-downtime deploys.
```

## MADR 4 (Markdown Any Decision Records)

```markdown
---
status: proposed          # proposed | rejected | accepted | deprecated | superseded by ADR-0012
date: 2026-11-27
decision-makers: [platform lead, orders tech lead]
consulted: [security, data platform]
informed: [all engineering]
---
# Use PostgreSQL for the order service

## Context and Problem Statement
## Decision Drivers
* transactional integrity across order lines and reservations
* operational familiarity
## Considered Options
* PostgreSQL (Aurora)
* DynamoDB
* MongoDB Atlas
## Decision Outcome
Chosen option: "PostgreSQL (Aurora)", because ...
### Consequences
* Good, because ...
* Bad, because ...
### Confirmation
How compliance is checked (fitness function, review).
## Pros and Cons of the Options
### DynamoDB
* Good, because ...
* Bad, because ...
```

## Y-statement (one paragraph)

"In the context of <use case>, facing <concern>, we decided for <option> and neglected <other options>, to achieve
<quality>, accepting <downside>, because <rationale>."

## Writing guidance

- Context: facts and forces, not the solution in disguise. Include numbers (load, cost, deadlines) and constraints
  (team skills, compliance).
- Options: real ones, each with honest pros and cons; record why the losers lost.
- Decision: active voice, "We will ..."; name who decided.
- Consequences: include negatives, risks, follow-up tasks, and revisit triggers ("revisit if X").
- Length: one to two pages. Link to deeper analysis instead of pasting it.

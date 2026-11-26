---
status: accepted
date: 2026-06-20
---
# Use signed cookies for sessions

Supersedes [2. Use Redis for sessions](0002-use-redis-for-sessions.md)

## Context and Problem Statement

Redis outages logged everyone out twice this quarter.

## Considered Options

* Redis with replicas
* Signed, encrypted cookies

## Decision Outcome

Chosen option: signed, encrypted cookies, because sessions are small and stateless validation removes the dependency.

### Consequences

* Good, because no session store to operate.
* Bad, because revocation needs a deny-list.

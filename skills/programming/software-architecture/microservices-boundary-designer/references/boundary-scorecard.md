# Boundary Scorecard

Score each candidate service 0-2 per row (2 = clearly good).

| Criterion | 0 | 1 | 2 |
|-----------|---|---|---|
| Business capability | Technical layer or entity | Part of a capability | Whole capability with its own language |
| Data ownership | Shares writable tables | Owns most of its data | Owns all data it writes |
| Change independence | Usually changes with another service | Sometimes | Rarely changes with others (change-coupling evidence) |
| Runtime independence | Can't serve requests if a peer is down | Degrades | Works with peers down (async/cached data) |
| Team ownership | Several teams / none | One team, shared with others | One stream-aligned team |
| Size | Too small to have a reason to change alone, or huge | Borderline | One team can understand it fully |
| Contract clarity | Ad hoc calls | Documented API | Versioned API + published events |

12-14: good boundary; 8-11: revisit the weak rows; under 8: merge or redraw.

## Worked example: e-commerce

| Candidate | Problem | Decision |
|-----------|---------|----------|
| ProductService (CRUD for all product data) | Changes with pricing, catalogue and inventory work; called by everything | Split into Catalogue, Pricing, Inventory by capability |
| DiscountService + PricingService | Always deployed together; every price calculation calls both | Merge into Pricing |
| PaymentService | PCI scope, different team, different availability needs | Keep separate |
| EmailService, SmsService, PushService | Same reason to change, one team | Merge into Notifications |

## Warning signs after the split

- Release trains coordinating several services
- A "common" library that every service must update together
- Integration tests needing the whole system to run
- Synchronous call depth greater than 3 on user requests
- One service's outage takes down unrelated features

## Sources

Sam Newman, *Building Microservices* (2nd ed.) and *Monolith to Microservices*; Eric Evans, *Domain-Driven Design*;
Neal Ford, Mark Richards et al., *Software Architecture: The Hard Parts* (granularity disintegrators/integrators);
Matthew Skelton and Manuel Pais, *Team Topologies*; Adam Tornhill, *Your Code as a Crime Scene* (change coupling).

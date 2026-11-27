---
name: event-storming-facilitator
description: "Plan and facilitate EventStorming workshops (Big Picture, Process Level and Design Level) in person or remote, and turn the results into architecture decisions: inviting the right mix of domain experts and engineers, room or Miro/Mural board setup, the colour grammar (domain events, commands, actors, policies, read models, external systems, aggregates, hotspots), chaotic exploration, enforcing the timeline, pivotal events and swimlanes, walking the narrative forwards and backwards, capturing hotspots and opportunities, Process Level modelling of policies and read models, Design Level aggregates, and outputs for bounded contexts, event catalogues and backlogs. Includes agendas, facilitator scripts, prompts for stuck moments, remote templates and a digitising checklist. Reviews sessions for missing domain experts, jumping to solutions, CRUD events, unresolved hotspots and outputs that never reach the backlog. Use when preparing, running or following up an EventStorming session."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# EventStorming Facilitator

EventStorming (Alberto Brandolini) gets the people who know the business and the people who build software in front of
one long timeline of orange stickies, and in a few hours surfaces what months of requirement documents miss:
conflicting definitions, handovers nobody owns, and the places where everyone says "it depends". Its value depends
entirely on facilitation. Without domain experts it becomes developers guessing. Without a facilitator holding the
timeline it becomes a design meeting about database tables. This skill prepares the session, runs it, and turns the wall
into decisions.

## Trigger Conditions

Activate this skill when the user:
- Plans an EventStorming (Big Picture, Process Level or Design Level), in person or remote
- Needs to discover a domain, find bounded contexts, or align business and engineering
- Has a finished board and needs to turn it into contexts, events, aggregates and backlog items

Follow-ups: [ddd-bounded-context-mapper](../ddd-bounded-context-mapper/SKILL.md), [domain-event-catalog-writer](../domain-event-catalog-writer/SKILL.md), [ddd-aggregate-designer](../ddd-aggregate-designer/SKILL.md),
[ubiquitous-language-glossary-builder](../ubiquitous-language-glossary-builder/SKILL.md).

## Formats

| Format | Question | Who | Duration | Output |
|--------|----------|-----|----------|--------|
| Big Picture | How does the whole business flow work? Where does it hurt? | 10-25: experts across departments + engineers | 4 h to 2 days | Timeline, pivotal events, hotspots, candidate contexts |
| Process Level | How does this process work exactly? | 4-10 around one process | 2-4 h | Commands, policies, read models, actors, systems |
| Design Level | What software do we build? | Team + experts | 2-4 h | Aggregates, consistency boundaries, events to implement |

## Colour Grammar

| Sticky | Meaning | Phrasing |
|--------|---------|----------|
| Orange | Domain event | Past tense: "Order Placed" |
| Blue | Command | Imperative: "Place Order" |
| Small yellow | Actor/person | Role: "Customer" |
| Lilac | Policy / reaction | "Whenever X then Y" |
| Green | Read model / information needed | "Order summary" |
| Pink (large) | External system | "Payment provider" |
| Pale yellow (large) | Aggregate / system part | Design Level only |
| Red/magenta (rotated) | Hotspot: problem, question, conflict | Anything |

## Workflow

```
1. GOAL      -> question to answer, format, scope; success = decisions to make afterwards (references/workshop-playbook.md)
2. PEOPLE    -> domain experts who do the work + engineers; one facilitator, one helper
3. SPACE     -> 8+ m of paper or an endless remote board; stickies, markers; no chairs (in person)
4. RUN       -> chaotic exploration -> timeline -> pivotal events -> narrative walk -> hotspots -> opportunities
5. DEEPEN    -> Process/Design Level on selected areas
6. HARVEST   -> photos/export, digitise, outputs: contexts, events, hotspots to backlog (references/from-board-to-architecture.md)
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| ES001 | high | No people who actually do the work in the room |
| ES002 | medium | Session drifts into solution/database design during Big Picture |
| ES003 | medium | Events phrased as CRUD ("Order Updated") or system internals |
| ES004 | medium | Hotspots captured but no owner or follow-up |
| ES005 | low | Board not digitised; outputs not linked to backlog or ADRs |

## Output

Session plan (goal, invitees, agenda, materials or board template), facilitator script, live prompts, and a harvest
document turning the board into contexts, events, hotspots and backlog items.

## Additional Resources

| File | Content |
|------|---------|
| [workshop-playbook.md](references/workshop-playbook.md) | Invitations, agendas per format, facilitator script, prompts for stuck moments, remote setup |
| [from-board-to-architecture.md](references/from-board-to-architecture.md) | Harvesting: contexts from pivotal events, event catalogue, aggregates, backlog, follow-up, sources |

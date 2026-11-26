# RFC Template

```markdown
# RFC-0042: Standardise on OpenTelemetry for tracing
- Author(s): ...      - Shepherd: ...      - Status: Draft | Open | FCP | Accepted | Rejected | Postponed | Withdrawn
- Created: 2026-11-27 - Comment period ends: 2026-12-11
- Affected teams: all backend teams, platform, SRE

## Summary
One paragraph: what changes and for whom.

## Motivation
The problem with evidence: "Three tracing libraries in use; 41% of incidents in 2026 had broken traces across service
boundaries (postmortem tags); vendor X contract renewal in Q2 costs $Y."

## Proposal
### Guide-level explanation    (how a typical engineer experiences the change)
### Reference-level explanation (precise rules, APIs, configuration, compatibility)

## Drawbacks
Honest costs: migration effort, learning curve, performance overhead, lock-in, what gets worse.

## Alternatives
| Option | Pros | Cons |
| Do nothing | | |
| Standardise on vendor SDK | | |

## Prior art
Other companies, open source projects, earlier internal attempts and why they stalled.

## Adoption and migration
| Phase | Who | What | Support provided | Deadline |
| 1 | Platform | Shared library + collector | - | Jan |
| 2 | Tier-1 services | Migrate | Pairing, docs, codemod | Mar |
| 3 | Everyone else | Migrate | Self-service | Jun |
Estimated effort per team; exceptions process.

## Success metrics
How we'll know it worked (trace completeness > 95%, cost, MTTR).

## Unresolved questions
Questions to settle during the comment period, and those deliberately out of scope.
```

## Writing tips

- Lead with the problem in the reader's terms ("you lose traces at service boundaries"), not the technology.
- Quantify cost to affected teams and offer support (tooling, codemods, pairing).
- Address the strongest counter-argument directly in Drawbacks or Alternatives.
- Keep one decision per RFC; split follow-ups.

# RFC Process

## Roles

| Role | Responsibility |
|------|----------------|
| Author | Writes, responds to comments, updates the document |
| Shepherd | Experienced engineer who guides the RFC, ensures concerns are heard, proposes the disposition |
| Approvers | Named group (architecture council, affected tech leads) who accept/reject |
| Commenters | Anyone; affected teams explicitly invited |

## Statuses and timeline

Draft (pre-wiring, 1-2 weeks) -> Open (comment period, ~2 weeks) -> FCP (final comment period, ~1 week, disposition
announced) -> Accepted / Rejected / Postponed. Withdrawn at any time by the author.

## Pre-wiring

Before publishing, meet the 3-5 most affected stakeholders individually: share the draft, hear objections, adjust.
No one important should see the proposal for the first time when it goes public.

## Handling objections

- Restate the objection in the RFC (shows it was understood), then address it: change the proposal, add mitigation, or
  explain the trade-off.
- Distinguish blocking objections (safety, legal, major cost) from preferences.
- Disagree and commit: approvers decide; dissent recorded in the outcome.

## Outcome record

Decision, date, approvers, key changes made during review, dissent, follow-up actions with owners; ADR for architectural
decisions; announcement in engineering channels.

## Repository

`rfcs/NNNN-title.md` in a shared repo; PR per RFC for comments; index with status; template and process README.

## Process health metrics

RFCs per quarter, time to decision, share accepted/rejected, adoption progress of accepted RFCs, participation breadth.

## Sources

Rust RFC process (rust-lang/rfcs README); Python PEP 1; Oxide Computer "Requests for Discussion"; Gergely Orosz,
"Software Engineering RFC and Design Doc Examples and Templates"; HashiCorp and Uber engineering RFC write-ups.

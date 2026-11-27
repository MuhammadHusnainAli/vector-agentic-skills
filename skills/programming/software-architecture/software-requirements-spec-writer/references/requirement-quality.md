# Requirement Quality

## Characteristics (ISO/IEC/IEEE 29148)

| Characteristic | Test question |
|----------------|---------------|
| Necessary | What breaks if we delete it? |
| Appropriate | Is it at the right level (not design detail)? |
| Unambiguous | Would two testers test it the same way? |
| Complete | Are conditions, response and measure stated? |
| Singular | Exactly one requirement? (no "and/or" lists) |
| Feasible | Achievable within constraints? |
| Verifiable | How will we prove it? |
| Correct | Does the source agree? |
| Conforming | Follows the template and terms? |
Set level: consistent, complete, feasible, comprehensible, able to be validated.

## Vague words to replace

user-friendly, intuitive, fast, quickly, efficient, robust, reliable, flexible, scalable, secure, adequate, appropriate,
as needed, etc., and/or, if possible, minimal, maximal, support (as a verb without detail), easy.

## Rewrites

| Before | After |
|--------|-------|
| The system shall be fast and secure. | PERF-001 ... within 2 s for 95% ...; SEC-004 The portal shall require MFA for administrator accounts. |
| The system shall allow users to create, edit and delete orders and send confirmations. | Four requirements, one each. |
| The system shall use PostgreSQL. | Constraint (with reason: "operations team supports only PostgreSQL") or remove. |
| The system shall handle errors gracefully. | If the payment provider returns an error, then the portal shall keep the order in "payment pending" and show "Payment failed, try again or use another method". |

## Change control

Baseline after sign-off; changes via change requests with impact analysis (requirements, design, tests, cost, schedule);
version history per requirement; re-approval for Must-level changes.

## Lean SRS with agile delivery

Keep the SRS at the level of contractual/regulatory obligations and NFRs; refine into stories with acceptance criteria
in the backlog; link stories to requirement IDs; tests carry both IDs. Update the SRS baseline per release.

## Sources

ISO/IEC/IEEE 29148:2018; Alistair Mavin et al., "Easy Approach to Requirements Syntax (EARS)" (2009); Karl Wiegers and
Joy Beatty, *Software Requirements* (3rd ed.); INCOSE Guide to Writing Requirements.

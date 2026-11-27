# Splitting Patterns

| Pattern | Split by | Example (epic: "Customers can pay for orders") |
|---------|----------|-----------------------------------------------|
| Workflow steps | Steps of the journey, thinnest end-to-end first | Pay by card -> save card -> 3-D Secure -> receipt email |
| Business rule variations | Different rules | Domestic cards -> international cards with currency conversion |
| Data variations | Types of input | Visa/Mastercard -> Amex -> PayPal |
| Interfaces / channels | Devices or entry points | Web -> mobile app -> API |
| Happy path vs exceptions | Main flow first, edge cases later | Successful payment -> declined card handling -> timeouts |
| Operations (CRUD) | Create/read/update/delete | Add card -> view cards -> remove card |
| Effort spikes | Unknown part separated | Spike: evaluate PSP SDK -> implement |
| Performance/quality later | Make it work, then fast/robust | Basic search -> search under 200 ms at peak |
| Simple/complex | Simplest version first | Single currency -> multi-currency |

## Vertical slices

Each slice touches every layer needed (UI, API, data) to deliver a thin piece of user value, instead of "backend this
sprint, frontend next sprint". Vertical slices give feedback, reduce integration risk and can ship.

## Splitting checks

- Each resulting story still has a user and an outcome.
- The first slice is usable end to end, even if limited.
- Some slices can be deprioritised (that's the point: you learn which parts matter).
- Avoid splitting into "part 1" and "part 2" of the same thing.

## Technical work and NFRs

| Item | Handle as |
|------|-----------|
| Refactoring needed for a story | Part of that story's estimate |
| Infrastructure for upcoming stories | Enabler item linked to the stories it enables, with a clear done state |
| NFRs (performance, security) | Acceptance criteria on stories, or definition-of-done items for cross-cutting ones |
| Unknowns | Time-boxed spikes with a question and output |
Avoid "As a developer I want..." unless the developer really is the user (internal tools, APIs).

## Sources

Richard Lawrence and Peter Green, "The Humanizing Work Guide to Splitting User Stories"; Bill Wake, "INVEST in Good
Stories" (2003); Mike Cohn, *User Stories Applied*.

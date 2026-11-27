# Example Mapping and Templates

## Example Mapping (Matt Wynne)

Cards: yellow = story, blue = rules, green = examples (under each rule), red = questions. Time-box 25 minutes with
product, development and testing (Three Amigos).
- Many red cards: not ready; get answers first.
- Many blue cards: story too big; split by rule.
- A rule without examples: not understood yet.

## Gherkin style

- Domain language, third person, present tense: "When she applies code WELCOME10".
- Given = state, When = one action, Then = observable outcome. One When per scenario.
- Concrete data (names, amounts, dates); avoid "a valid user", "some items".
- Declarative, not imperative: "When she checks out" not "When she clicks the button with id checkout".
- Group with `Rule:` (Gherkin 6+); background only for truly shared setup.

## Scenario outline

```gherkin
Scenario Outline: Shipping cost by basket total
  Given a basket worth <total> EUR shipped to Germany
  When the shipping cost is calculated
  Then it is <cost> EUR

  Examples:
    | total | cost |
    | 49.99 | 4.90 |
    | 50.00 | 0.00 |
    | 0.01  | 4.90 |
```
Boundaries (49.99/50.00) belong in the table.

## Before / after

| Before | After |
|--------|-------|
| Search should be fast | Search returns results within 500 ms p95 for catalogue of 2M products at 200 req/s |
| User can reset password | Rule: reset links expire after 30 minutes. Example: link created 10:00, used 10:31 -> "This link expired; request a new one" |
| Click "Export", select CSV, click OK, file downloads | When she exports March invoices as CSV, then she receives a CSV with one row per invoice and columns number, date, net, VAT, gross |
| Only authorised users can approve | Given Ben is a "requester", when he tries to approve his own request, then it is refused with "You can't approve your own request" |

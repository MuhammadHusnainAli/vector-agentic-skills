# Edge Cases and Automation

## Edge-case checklist

| Category | Ask |
|----------|-----|
| Empty | No items, no history, first-time user, empty search |
| Boundaries | Min/max lengths and amounts, exactly at thresholds, 0, negative, very large |
| Invalid input | Wrong format, special characters, unicode, too long, missing fields |
| Permissions | Each role; owner vs non-owner; logged out; suspended account |
| State | Already done (double submit), cancelled, expired, deleted meanwhile |
| Concurrency | Two users edit the same thing; stock runs out during checkout |
| Time | Time zones, DST, end of month/year, leap day, expiry exactly now |
| Money | Rounding, currencies, taxes, refunds partial/full |
| Failures | Dependency down/slow, timeout, retry, partial success |
| Volume | 1 vs 10,000 items; pagination; large files |
| Localisation | Languages, number/date formats, right-to-left |
| Accessibility | Keyboard-only, screen reader announcements, focus after errors |

## Non-functional criteria

Attach measurable criteria to stories when they matter: performance (p95 at stated load), accessibility (WCAG 2.2 AA for
new UI), security (authorisation checked server-side; audit log entry written), analytics (event `reorder_clicked`
fired with order_id).

## Automation

| Stack | Tool |
|-------|------|
| JVM | Cucumber-JVM, Serenity |
| .NET | Reqnroll (SpecFlow successor) |
| Python | Behave, pytest-bdd |
| JS/TS | Cucumber.js, Playwright with test.step, playwright-bdd |
| Ruby | Cucumber |

Step design: steps call the application/API layer (fast, stable) for most scenarios; a few run through the UI. Keep
step definitions thin and reusable in domain language; avoid one-off steps per scenario. Plain unit/integration tests
named after the examples are fine when business readers don't read Gherkin.

## Sources

Matt Wynne, "Introducing Example Mapping" (Cucumber blog); Gojko Adzic, *Specification by Example*; Seb Rose, Matt Wynne
and Aslak Hellesøy, *The Cucumber Book*; Cucumber Gherkin reference.

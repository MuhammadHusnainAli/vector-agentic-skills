# TCO Model

## Cost categories

| Category | Build | Buy (SaaS) | Open source (self-hosted) |
|----------|-------|------------|---------------------------|
| Upfront | Design + build effort (engineer-months x loaded cost) | Implementation, integration, data migration, training | Setup, integration, hardening |
| Annual fixed | Maintenance 15-25% of build cost per year, hosting, on-call share | Subscription base, admin time | Hosting, upgrades, on-call, support contract |
| Usage | Infrastructure growth | Per seat/call/GB pricing, overage | Infrastructure growth |
| Escalators | Salary inflation 3-5% | Renewal increases 5-10%+ | Salary inflation |
| Cost of delay | Months to build x value per month | Short | Medium |
| Exit | Low (you own it) | Data export, migration, rewrite of integrations | Low to medium |

Loaded engineer cost = salary x 1.25-1.5 (benefits, equipment, management overhead).

## Estimating build effort

Break into components, estimate in ranges, add integration/testing/hardening (often +30-50%), and multiply by a
historical overrun factor (1.5-2x is common for new domains). Use the high estimate in the TCO and see if the answer
changes (tco_compare.py sensitivity).

## Discounting

Discount rate = company's cost of capital (often 8-12%). It favours options that defer cost (subscriptions) slightly over
upfront spending; with short horizons the effect is small, so the crossover year and sensitivity matter more.

## Worked example

Internal workflow tool: build (600k upfront, 180k/yr, 4% escalator, 9 months delay at 40k/month value) vs SaaS (80k
implementation, 60k/yr base + 12/seat/yr for 2,000 seats growing 25%/yr, 7% escalator, 150k exit). Over 5 years at 8%:
SaaS NPV ~633k vs build ~1.71M; SaaS stays cheaper unless its usage cost turns out about 7x the assumption (+600%). Usage grows 3.2x by
year 5 (TC004): negotiate seat tiers before signing.

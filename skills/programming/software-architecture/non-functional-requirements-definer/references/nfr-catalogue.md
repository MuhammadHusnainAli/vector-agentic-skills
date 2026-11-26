# NFR Catalogue

## ISO/IEC 25010 categories with example requirements

| Quality | Example requirement |
|---------|---------------------|
| Performance efficiency | Search p95 < 200 ms, p99 < 500 ms at 2,000 req/s with 10M products |
| Capacity | 50M stored orders; 5x current peak without redesign |
| Availability (reliability) | 99.95% monthly for checkout, measured as successful requests at the edge |
| Recoverability | RPO 5 min, RTO 30 min for the order database; zone failure tolerated without data loss |
| Fault tolerance | Payment provider outage: orders accepted and captured later within 24 h |
| Security | OWASP ASVS level 2; MFA for admin; secrets rotated every 90 days; pen test yearly |
| Privacy/compliance | Personal data in EU regions only; erasure within 30 days; PCI DSS scope limited to the payment service |
| Maintainability | A new payment method ships in < 2 weeks; build + tests < 10 min |
| Testability | Core domain covered by tests runnable without infrastructure in < 1 min |
| Operability | Every alert has a runbook; deploy in < 15 min; rollback in < 5 min |
| Observability | Traces for 100% of errors; request logs retained 30 days |
| Portability | Runs on any CNCF-conformant Kubernetes |
| Usability/accessibility | WCAG 2.2 AA; checkout in under 3 steps |
| Cost | Infrastructure < $0.02 per order at 1M orders/month |
| Compatibility | Public API changes backward compatible for 12 months |

## Elicitation questions

- What happens to the business if this is down for 5 minutes? An hour? A day? (availability, RTO)
- How much data can we lose? (RPO)
- What's peak load, and when? What growth do we plan for? (capacity)
- Which users are latency-sensitive, on which devices/networks? (performance)
- What data is sensitive and which regulations apply? (security, privacy)
- How often must we change this, and how fast? (maintainability)
- Who operates it at 3 a.m.? (operability)

## Utility tree

```
Utility
  Performance -> Checkout p99 < 400 ms at peak (H, M)
  Availability -> Survive AZ loss with < 1 min of errors (H, H)
  Modifiability -> New payment method < 2 weeks (M, M)
  Security -> No PAN outside the payment service (H, L)
```
(business importance, architectural difficulty); H,H items drive the architecture.

## Traceability

| NFR | Decision (ADR) | Verification |
|-----|----------------|--------------|
| Checkout p99 < 400 ms | ADR-0012 cache prices at the edge | k6 load test in CI weekly; SLO dashboard |
| Survive AZ loss | ADR-0007 3-AZ deployment | Quarterly game day |

## Sources

ISO/IEC 25010:2023; Len Bass, Paul Clements, Rick Kazman, *Software Architecture in Practice* (quality attribute
scenarios, utility trees, ATAM); Google, *Site Reliability Engineering* and *The Site Reliability Workbook*.

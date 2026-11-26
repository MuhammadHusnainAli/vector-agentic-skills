# Selection Process

## Criteria catalogue

| Area | Criteria |
|------|----------|
| Fit | Required features, performance at our load, integration with existing systems |
| People | Team experience, learning curve, hiring market, community knowledge (docs, answers) |
| Operations | Managed options, observability, upgrades, backups, scaling, incident history |
| Risk | Maturity, maintainer/vendor health, security record, licence, lock-in |
| Cost | Licences/subscriptions, infrastructure, people time, migration |
| Strategy | Alignment with company standards and the radar, long-term direction |

## Stack templates (starting points, not prescriptions)

| Product type | Typical boring core | Where tokens are often spent |
|--------------|---------------------|------------------------------|
| B2B SaaS | TypeScript or Java/Kotlin or Python backend, PostgreSQL, Redis, managed queue, React frontend, one cloud | Search, analytics, workflow engine |
| Consumer mobile backend | Go/Kotlin/Node services, PostgreSQL or DynamoDB, Redis, CDN, push services | Real-time (WebSockets), feed ranking |
| Data-heavy platform | Python + SQL, object storage, warehouse/lakehouse, orchestrator (Airflow/Dagster), Kafka | Stream processing, ML platform |
| Regulated fintech | JVM or .NET, PostgreSQL with strong auditing, event sourcing for ledgers, HSM/KMS | Ledger design, compliance automation |

## Spikes

- Question-driven: "Can X handle 5k writes/s with our schema at p99 < 20 ms?"
- Time-boxed (2-5 days), throwaway code, results written down with numbers.
- Test the hard part (integration, failure handling, migration), not the hello-world.

## Tech radar

Rings: Adopt (default choice), Trial (use in production with support), Assess (explore), Hold (don't start new work).
Quarterly review; each entry links to its ADR. Tools: Thoughtworks Build-your-own-Radar, Zalando tech-radar, Backstage
plugin.

## Standardisation

Paved roads: a supported default stack per workload type with templates, CI, observability and security built in.
Teams can deviate with an ADR explaining why; the platform supports the paved road only.

## Sources

Dan McKinley, "Choose Boring Technology" (2015); Thoughtworks Technology Radar; Spotify "golden paths"; Martin Fowler,
"Sacrificial Architecture".

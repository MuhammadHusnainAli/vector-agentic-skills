# Spike Design

## When to spike

- The team gives wildly different estimates or "no idea".
- A decision depends on a fact nobody knows (performance, API capability, licence terms in practice).
- A risky integration or migration step could invalidate the plan.
Don't spike what can be answered by reading docs for an hour, asking the vendor, or what's cheap to change later.

## Framing questions

| Weak | Strong |
|------|--------|
| Explore Kafka | Can our team run Kafka with < 2 h/week ops, or does MSK Serverless meet our throughput (5 MB/s) at < $1k/month? |
| Look into GraphQL | Can a GraphQL BFF serve the home screen in one round trip with p95 < 300 ms using existing services? |
| Try the new payment SDK | Does the SDK support 3-D Secure 2 challenge flows in our mobile app's web view? |

## Experiment design

- Test the hardest, most uncertain part, not the easy demo.
- Realistic data volume and shape (anonymised production copy or generated to match distributions).
- Realistic load (open-model load tools such as k6 constant-arrival-rate) and environment close to production.
- Baseline: compare to the current solution where one exists.
- Decide in advance what result means yes, no, or "needs another spike".

## Time boxing

1-5 days typical; a hard stop. At the end, report what's known even if incomplete; a further spike is a new, explicit
decision with a new question.

## Avoiding bias

Write success criteria before starting; involve someone who doesn't favour the option; report negative results as
clearly as positive ones; note conditions under which the conclusion would change.

## Sources

Kent Beck, *Extreme Programming Explained* (spike solutions); Mike Cohn, *Agile Estimating and Planning* (spikes);
Scaled Agile Framework, "Spikes"; Neal Ford and Mark Richards, *Fundamentals of Software Architecture* (proofs of concept).

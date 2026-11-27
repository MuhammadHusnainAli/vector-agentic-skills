---
name: service-mesh-adoption-evaluator
description: "Decide whether a service mesh is worth it and, if so, which one and how to adopt it without an outage: the problems a mesh solves (mTLS and workload identity, traffic management for canaries and retries, uniform telemetry, authorisation policies, multi-cluster connectivity) versus alternatives (libraries, gateway, cloud-native networking, eBPF CNIs like Cilium), cost in latency, resources and operational complexity, data plane models (sidecar, ambient/ztunnel, sidecarless eBPF), product comparison (Istio, Linkerd, Cilium Service Mesh, Consul, cloud-managed meshes), readiness checks, phased adoption (observe-only, permissive mTLS, strict mTLS, policies, traffic shifting), upgrade strategy and failure modes. Includes a decision scorecard and rollout plan. Reviews proposals for tiny-scale meshes, double retries, strict mTLS on day one and unowned control planes. Use when evaluating or rolling out a service mesh."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Service Mesh Adoption Evaluator

A service mesh moves cross-cutting network concerns, such as mutual TLS, retries, timeouts, traffic splitting and
telemetry, out of application code into infrastructure that every service gets for free. For an organisation with
hundreds of services in several languages, that's a large win. For twelve services in one language, it's a second
distributed system to run, upgrade and debug at 3 a.m. This skill evaluates whether the problems a mesh solves are your
problems, compares data plane models and products, and plans an adoption that can be rolled back at every step.

## Trigger Conditions

Activate this skill when the user:
- Considers Istio, Linkerd, Cilium, Consul or a managed mesh
- Needs mTLS between services, uniform telemetry, canary traffic shifting or multi-cluster connectivity
- Runs a mesh that causes latency, outages or upgrade pain

Edge traffic: [api-gateway-pattern-designer](../api-gateway-pattern-designer/SKILL.md). Retry policy design: [retry-backoff-policy-designer](../../backend-apis/retry-backoff-policy-designer/SKILL.md). Decision method:
[architecture-tradeoff-analyzer](../architecture-tradeoff-analyzer/SKILL.md).

## Do You Need One?

| Need | Without a mesh | With a mesh |
|------|----------------|-------------|
| mTLS / workload identity | Per-service TLS + cert management (cert-manager, SPIFFE libs) | Automatic, rotated |
| Retries, timeouts, circuit breaking | Libraries per language | Uniform policy (still set app timeouts) |
| Canary / traffic splitting | Gateway, Argo Rollouts with ingress, feature flags | Per-service weighted routing |
| Golden-signal telemetry | OpenTelemetry SDKs/auto-instrumentation | From the proxy, no code changes |
| Service-to-service authorisation | App-level checks, network policies | L7 authorization policies |
| Multi-cluster discovery | DNS/gateways per cluster | Built in (with complexity) |

Strong signals for a mesh: many services (dozens+), several languages, zero-trust/compliance mandates for mTLS,
frequent progressive delivery, and a platform team to own it.

## Workflow

```
1. PROBLEMS  -> which needs above are real today; evidence (incidents, audits) (references/mesh-evaluation.md)
2. ALTERNATIVES -> cheaper options per need (libraries, CNI policies, gateway)
3. COST      -> latency per hop, CPU/memory per pod, operational load, upgrade cadence
4. PRODUCT   -> data plane model and product comparison; spike on a staging cluster
5. READY     -> platform team, observability, CI/CD integration, runbooks
6. ADOPT     -> phased rollout with rollback at each step (references/adoption-playbook.md)
7. MEASURE   -> latency, error rates, incidents, developer time saved
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| SM001 | high | Mesh adopted without a team owning control plane operations and upgrades |
| SM002 | high | Strict mTLS enforced cluster-wide before all workloads are meshed (outage) |
| SM003 | medium | Retries in both mesh and client libraries (retry amplification) |
| SM004 | medium | Mesh for a small, single-language system where libraries suffice |
| SM005 | medium | Latency/resource overhead not measured before and after |
| SM006 | low | Mesh telemetry duplicates app tracing without correlation |

## Output

Needs assessment, alternatives, cost estimate, product recommendation with data plane model, readiness gaps, phased
adoption plan with rollback, and success metrics.

## Additional Resources

| File | Content |
|------|---------|
| [mesh-evaluation.md](references/mesh-evaluation.md) | Data plane models, product comparison, overhead numbers to measure, scorecard, sources |
| [adoption-playbook.md](references/adoption-playbook.md) | Phases from observe-only to strict mTLS and policies, rollback, upgrades, failure modes, runbooks |

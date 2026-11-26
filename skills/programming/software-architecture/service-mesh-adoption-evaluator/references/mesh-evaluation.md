# Mesh Evaluation

## Data plane models

| Model | How | Pros | Cons |
|-------|-----|------|------|
| Sidecar proxy (Envoy, linkerd2-proxy) | Proxy container per pod | Mature, full L7 per workload | CPU/memory per pod, injection and restart coupling |
| Ambient / node proxy (Istio ambient: ztunnel + waypoint) | Per-node L4 proxy, optional L7 waypoints | Lower overhead, no sidecar restarts | Newer, L7 needs waypoints |
| eBPF-based (Cilium) | Kernel datapath + per-node Envoy for L7 | Efficient L3/L4, network policy integration | L7 features via shared proxies; kernel requirements |

## Products

| Product | Notes |
|---------|-------|
| Istio | Most features (traffic management, security, multi-cluster), sidecar and ambient modes; steeper learning curve |
| Linkerd | Simpler, Rust micro-proxy, strong mTLS and reliability defaults; fewer traffic features; check licensing of stable releases |
| Cilium Service Mesh | eBPF CNI + mesh features; great if already using Cilium |
| Consul | Works across Kubernetes and VMs; HashiCorp licensing (BSL) |
| Managed (GKE/Anthos Service Mesh, AWS VPC Lattice, Azure Istio add-on) | Less ops; provider coupling |

## Overhead to measure (don't trust generic numbers)

- Added p50/p99 latency per hop at your request sizes and rates (often sub-millisecond to a few ms per hop for sidecars).
- CPU and memory per proxy at peak; total cluster cost increase.
- Control plane resource use and config push latency at your service count.
- Startup ordering issues (app starting before the proxy is ready).

## Scorecard (0-2 each)

| Question | 0 | 2 |
|----------|---|---|
| Number of services | < 15 | > 50 |
| Languages | 1 | 3+ |
| mTLS/zero-trust requirement | None | Mandated by compliance |
| Progressive delivery frequency | Rare | Daily |
| Platform team capacity | None | Dedicated team |
| Multi-cluster needs | No | Yes |
8+: strong case; 4-7: consider alternatives or a lighter mesh; < 4: don't.

## Sources

William Morgan, "What's a service mesh? And why do I need one?" (Buoyant); Istio, Linkerd and Cilium documentation;
CNCF service mesh landscape; Christian Posta and Rinor Maloku, *Istio in Action*.

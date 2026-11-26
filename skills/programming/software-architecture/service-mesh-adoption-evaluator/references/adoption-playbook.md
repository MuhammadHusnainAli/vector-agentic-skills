# Adoption Playbook

## Phases

| Phase | Action | Rollback |
|-------|--------|----------|
| 0. Staging spike | Install, mesh a few services, measure overhead | Uninstall |
| 1. Observe only | Inject proxies in one namespace; no policies; compare telemetry and latency | Remove injection label, restart pods |
| 2. Permissive mTLS | Mesh namespace by namespace; mTLS opportunistic (plaintext still accepted) | Remove namespace from mesh |
| 3. Strict mTLS | Per namespace once all its callers are meshed; verify with mesh metrics (no plaintext traffic) | Back to permissive |
| 4. Authorization policies | Default-deny per namespace with explicit allows, in audit mode first | Delete policy |
| 5. Traffic management | Timeouts, retries (remove duplicate client retries), canaries | Remove VirtualService/route config |
| 6. Multi-cluster (if needed) | East-west gateways, shared trust domain | Per cluster |

## Retry and timeout ownership

Decide one layer for retries (mesh or client) per call path; set retry budgets; keep app-level deadlines so requests
don't outlive their usefulness.

## Upgrades

Canary control plane upgrades (Istio revisions), data plane upgrades by namespace with restarts; follow supported version
skew; upgrade every minor release window (falling behind makes upgrades risky).

## Failure modes

| Failure | Effect | Mitigation |
|---------|--------|-----------|
| Control plane down | Existing config keeps working; no new config/certs | HA control plane, alerts |
| Certificate expiry/rotation issues | mTLS failures across services | Monitor cert TTLs, test rotation |
| Bad config push | Traffic misrouted cluster-wide | Config validation in CI, canary namespaces, GitOps rollback |
| Proxy resource limits | Throttled or OOM-killed proxies | Right-size, monitor |
| Startup race | App calls before proxy ready | holdApplicationUntilProxyStarts / native sidecars |

## Runbooks

Disable injection for a namespace; bypass the mesh for a critical service in an emergency; roll back a policy; debug with
`istioctl proxy-config`/`linkerd viz`.

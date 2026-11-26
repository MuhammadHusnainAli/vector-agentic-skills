# Enforcement at Scale

## Where to enforce

| Layer | Checks | Notes |
|-------|--------|-------|
| Gateway | Authenticated? Token scopes allow this route? | Coarse; cheap; never enough alone |
| Service | `can(subject, action, resource)` on the loaded resource | The real decision |
| Data layer | Tenant filter on every query; row-level security (PostgreSQL RLS) as a safety net | Prevents whole classes of leaks |

## Engines

| Option | Model | Strengths | Consider |
|--------|-------|-----------|----------|
| In-app library (Casbin, Pundit, CanCanCan, django-guardian) | RBAC/ABAC | Simple, fast | Logic spread across services |
| OPA / Rego | Any policy | General, mature, sidecar or library (Wasm) | Data must be provided with the query |
| Cedar (AWS Verified Permissions) | RBAC + ABAC | Analysable, fast, readable | Newer ecosystem |
| OpenFGA / SpiceDB | ReBAC (Zanzibar) | Sharing, hierarchies, ListObjects, consistency tokens | A service to run; tuple sync |
| Cloud IAM style (custom) | RBAC + conditions | Fits your domain | Build and maintain cost |

## Filtering lists

Never load 1,000 rows and check each.
- RBAC/tenant: add `WHERE org_id = :org AND (visibility = 'org' OR owner_id = :user OR id IN (shared ids))`.
- ReBAC: ListObjects/LookupResources to get IDs the user can see (paginate), then query by IDs; or maintain a
  denormalised `acl` table for hot lists.
- Policy engines: partial evaluation (OPA compile API) turns a policy into SQL conditions.

## Caching and consistency

- Decision cost at high RPS: cache role assignments per (subject, scope) in-process for seconds to minutes; cache
  decisions keyed by (subject, action, resource, policy version).
- Invalidate on role/assignment changes (publish an event; bump a per-subject version).
- New-enemy problem (revoking access then adding sensitive content): Zanzibar-style consistency tokens (zookies/ZedTokens)
  ensure checks see writes at least as new as the content.
- Revocation latency must be explicit: "removed users lose access within 60 s".

## Audit

Log: who, what action, which resource, decision, policy version, time, request ID for sensitive actions and all
permission changes. Feed access reviews ("who can approve payouts?").

## Testing

Permission matrix as data:
```
role,action,scope,expected
viewer,invoice:read,own_org,allow
viewer,invoice:approve,own_org,deny
admin,invoice:read,other_org,deny
member,document:edit,shared_folder,allow
```
Generate tests per row; add property tests ("no subject can read resources of an org they have no assignment in").

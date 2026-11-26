---
name: rbac-permission-model-designer
description: "Design authorization models that stay correct as products and organisations grow: permissions as resource:action, roles as bundles of permissions scoped to a tenant, workspace or resource, when RBAC is enough and when to add attributes (ABAC) or relationships (ReBAC, Zanzibar-style with OpenFGA or SpiceDB), ownership and sharing, hierarchies and inheritance, custom roles, deny rules and separation of duties, policy engines (OPA/Rego, Cedar, Casbin, OpenFGA, SpiceDB), where to enforce (gateway, service, data layer), filtering lists without N permission checks, decision caching and consistency at high request rates, audit logs, admin UX and testing with a permission matrix. Reviews designs for role explosion, checks only in the UI, permissions hard-coded by role name, missing tenant scoping, list endpoints leaking rows and no audit trail. Use when designing or reviewing permissions, roles, sharing or multi-tenant access control."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# RBAC Permission Model Designer

Authorization usually starts as `if user.role == "admin"` and ends as a tangle. There are fifty roles, checks copied
across services, a list endpoint that returns rows from another tenant, and nobody able to answer "who can see this
invoice?". A good model separates permissions (what can be done) from roles (bundles granted to people) from scope
(where they apply). It adds relationships when sharing appears, and enforces everything server-side with one decision
function. This skill designs that model and the enforcement path that keeps it fast at scale.

## Trigger Conditions

Activate this skill when the user:
- Designs roles and permissions for a product, admin panel or API
- Adds sharing, teams, folders, organisations or custom roles
- Chooses between RBAC, ABAC and ReBAC, or a policy engine
- Has authorization bugs (cross-tenant access, leaky list endpoints) or role explosion

Authentication and tokens: [jwt-auth-flow-implementer](../jwt-auth-flow-implementer/SKILL.md). API keys with scopes: [api-key-management-designer](../api-key-management-designer/SKILL.md).

## Choosing a Model

| Need | Model |
|------|-------|
| Fixed roles per organisation (admin, member, viewer) | RBAC with tenant-scoped role assignments |
| Rules on attributes (department, region, time, amount limits, data classification) | RBAC + ABAC conditions |
| Sharing, ownership, nested folders/teams, "anyone in this team can edit" | ReBAC (relationship tuples: OpenFGA, SpiceDB, Zanzibar style) |
| Many products with one central policy language and audits | Policy engine (OPA/Rego, Cedar) |

## Workflow

```
1. ACTIONS   -> list resources and actions: invoice:read, invoice:approve, invoice:delete (references/model-patterns.md)
2. ROLES     -> bundle permissions into a few roles per scope; custom roles only if customers need them
3. SCOPE     -> assignments: (subject, role, scope) where scope = org / workspace / resource
4. RELATIONS -> ownership, sharing, groups, inheritance (ReBAC) if needed
5. ENGINE    -> library, policy engine or authorization service (references/enforcement-at-scale.md)
6. ENFORCE   -> one `can(subject, action, resource)` used by every endpoint; list filtering in queries
7. AUDIT     -> log decisions for sensitive actions; access reviews
8. TEST      -> permission matrix tests per role x action x scope, including cross-tenant cases
```

## Rules

| Rule | Why |
|------|-----|
| Check permissions, not role names | Roles change; `can("invoice:approve")` survives |
| Every check includes the tenant/scope | Cross-tenant leaks are the most common severe bug |
| Enforce on the server, for every endpoint, including lists and exports | UI checks are cosmetic |
| Deny by default | New endpoints are private until granted |
| Lists filter in the query, not after loading | No leaks, no N checks per page |
| Separation of duties for sensitive pairs | The requester can't approve their own payout |
| Audit who changed roles and who performed sensitive actions | Compliance and incident response |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| PM001 | high | Authorization only in the UI or gateway path, not enforced in the service |
| PM002 | high | Checks without tenant/scope (can access other organisations' data) |
| PM003 | high | List/search/export endpoints not filtered by permissions |
| PM004 | medium | Code checks role names instead of permissions |
| PM005 | medium | Role explosion (roles per customer or per combination) |
| PM006 | medium | No audit log for permission changes and sensitive actions |
| PM007 | medium | Permission decisions cached without invalidation on role changes |
| PM008 | low | No permission-matrix tests |

## Output

Resource/action catalogue, roles and their permissions, assignment and relationship model, engine choice, enforcement
code pattern, list-filtering approach, caching plan, audit events, and the test matrix.

## Additional Resources

| File | Content |
|------|---------|
| [model-patterns.md](references/model-patterns.md) | RBAC schema, scoped roles, ABAC conditions, ReBAC tuples (OpenFGA model), custom roles, SoD, tables |
| [enforcement-at-scale.md](references/enforcement-at-scale.md) | Where to enforce, policy engines compared, list filtering, caching and consistency, audit, testing |

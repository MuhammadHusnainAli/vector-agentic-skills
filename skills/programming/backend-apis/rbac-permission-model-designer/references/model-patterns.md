# Model Patterns

## Scoped RBAC tables

```sql
CREATE TABLE permissions (key text PRIMARY KEY);                        -- 'invoice:read', 'invoice:approve'
CREATE TABLE roles (id uuid PRIMARY KEY, org_id uuid NULL, name text,  -- org_id NULL = built-in role
                    UNIQUE (org_id, name));
CREATE TABLE role_permissions (role_id uuid, permission text, PRIMARY KEY (role_id, permission));
CREATE TABLE role_assignments (subject_id uuid, role_id uuid, scope_type text, scope_id uuid,
                               PRIMARY KEY (subject_id, role_id, scope_type, scope_id));
CREATE INDEX ON role_assignments (subject_id, scope_type, scope_id);
```
Decision: does the subject hold any role, at the resource's scope or an ancestor scope (org > workspace > project), that
includes the permission?

## Built-in roles (example)

| Role | Permissions |
|------|-------------|
| Owner | everything incl. billing, delete org, manage roles |
| Admin | manage members and settings; all resource actions |
| Member | create and edit own and shared resources; read workspace resources |
| Viewer | read only |
| Billing | billing:* only |

Keep it to about 3-6 built-in roles; offer custom roles (built from permissions) for enterprise customers instead of
adding roles per request.

## ABAC conditions

Add conditions to grants: `invoice:approve` where `invoice.amount <= subject.approval_limit` and
`invoice.created_by != subject.id` (separation of duties), or `document:read` where
`document.classification <= subject.clearance`. Express in the policy engine (Cedar `when`, Rego rules) or as code next to
the decision function.

## ReBAC (Zanzibar style, OpenFGA DSL)

```
model
  schema 1.1
type user
type team
  relations
    define member: [user]
type folder
  relations
    define owner: [user]
    define editor: [user, team#member] or owner
    define viewer: [user, team#member] or editor
type document
  relations
    define parent: [folder]
    define owner: [user]
    define editor: [user, team#member] or owner or editor from parent
    define viewer: [user, team#member] or editor or viewer from parent
```
Tuples: `document:42#parent@folder:7`, `folder:7#editor@team:design#member`. Check: "can user:ann view document:42?".
Good for sharing, inheritance and "list everything Ann can see" (ListObjects).

## Separation of duties and break-glass

- Conflicting permission pairs can't be held by the same person, or the same person can't act on both steps of a flow.
- Break-glass admin access: time-boxed, approved, heavily audited, alerted.

## Service and API key principals

Machines are subjects too: API keys and service accounts get roles/scopes in the same model, narrowly.

#!/usr/bin/env python3
"""Find the least-privilege Azure built-in role for a need, or audit a role-assignment export.

Finder mode prints the role name, its definition ID (identical in every tenant), scope advice and the exact
`az role assignment create` command. Role names and IDs come from the Azure built-in roles reference (Dec 2026).

Audit mode reads `az role assignment list --all -o json` and flags:
  RBAC001 high    Owner assigned to a service principal / managed identity
  RBAC002 high    User Access Administrator assigned to a service principal
  RBAC003 medium  Contributor assigned to a service principal at subscription or management-group scope
  RBAC004 medium  privileged role assigned directly to a user at subscription or management-group scope
  RBAC005 low     assignment to a deleted or unknown principal

Usage:
    python role_finder.py --service storage-blob --access read [--scope ID] [--principal-id OBJECT_ID] [--principal-type ServicePrincipal]
    python role_finder.py --needs needs.json      # [{"service": "...", "access": "...", "scope": "...", "principalId": "..."}]
    python role_finder.py --list
    python role_finder.py --audit ra.json [--json]

Exit codes: 0 ok / clean audit, 1 audit findings (high or medium), 2 bad input or unknown service/access.
"""

import argparse
import json
import re
import sys

R = {  # role name -> definition ID
    "Storage Blob Data Reader": "2a2b9908-6ea1-4ae2-8e65-a410df84e7d1",
    "Storage Blob Data Contributor": "ba92f5b4-2d11-453d-a403-e96b0029c9fe",
    "Storage Blob Data Owner": "b7e6dc6d-f1e8-4753-8033-0f276bb0955b",
    "Storage Queue Data Reader": "19e7f393-937e-4f77-808e-94535e297925",
    "Storage Queue Data Message Sender": "c6a89b2d-59bc-44d0-9896-0f6e12d7b80a",
    "Storage Queue Data Message Processor": "8a0f0c08-91a1-4084-bc3d-661d67233fed",
    "Storage Queue Data Contributor": "974c5e8b-45b9-4653-ba55-5f855dd0fb88",
    "Storage Table Data Reader": "76199698-9eea-4c19-bc75-cec21354c6b6",
    "Storage Table Data Contributor": "0a9a7e1f-b9d0-4cc4-a60d-0319b160aaa3",
    "Azure Service Bus Data Receiver": "4f6d3b9b-027b-4f4c-9142-0e5a2a2247e0",
    "Azure Service Bus Data Sender": "69a216fc-b8fb-44d8-bc22-1f3c2cd27a39",
    "Azure Service Bus Data Owner": "090c5cfd-751d-490a-894a-3ce6f1109419",
    "Azure Event Hubs Data Receiver": "a638d3c7-ab3a-418d-83e6-5f17a39d4fde",
    "Azure Event Hubs Data Sender": "2b629674-e913-4c01-ae53-ef4638d8f975",
    "Azure Event Hubs Data Owner": "f526a384-b230-433a-b45c-95f59c4a2dec",
    "EventGrid Data Sender": "d5a91429-5739-47e2-a06b-3470a27159e7",
    "Key Vault Secrets User": "4633458b-17de-408a-b874-0445c86b69e6",
    "Key Vault Secrets Officer": "b86a8fe4-44ce-4948-aee5-eccb2c155cd7",
    "Key Vault Crypto User": "12338af0-0e69-4776-bea7-57ae8d297424",
    "Key Vault Crypto Officer": "14b46e9e-c2b7-41b4-b07b-48a6ebf60603",
    "Key Vault Certificate User": "db79e9a7-68ee-4b58-9aeb-b90e7c24fcba",
    "Key Vault Certificates Officer": "a4417e6f-fecd-4de8-b567-7b0420556985",
    "Key Vault Administrator": "00482a5a-887f-4fb3-b363-3b7fe8e74483",
    "AcrPull": "7f951dda-4ed3-4680-a7ca-43fe172d538d",
    "AcrPush": "8311e382-0749-4cb8-b61a-304f252e45ec",
    "App Configuration Data Reader": "516239f1-63e1-4d78-a4de-a74fb236a071",
    "App Configuration Data Owner": "5ae67dd6-50cb-40e7-96ff-dc2bfa4b606b",
    "Cognitive Services OpenAI User": "5e0bd9bd-7b93-4f28-af87-19fc36ad61bd",
    "Cognitive Services OpenAI Contributor": "a001fd3d-188f-4b5d-821b-7da978bf7442",
    "Search Index Data Reader": "1407120a-92aa-4202-b7e9-c0e197c71c8f",
    "Search Index Data Contributor": "8ebe5a00-799e-43f5-93ac-243d3dce84a7",
    "Monitoring Metrics Publisher": "3913510d-42f4-4e42-8a64-420c390055eb",
    "Log Analytics Reader": "73c42c96-874c-492b-b04d-ab87d138a893",
    "Website Contributor": "de139f84-1756-47ae-9be6-808fbbe84772",
    "Container Apps Contributor": "358470bc-b998-42bd-ab17-a7e34c199c0f",
    "Container Apps Jobs Operator": "b9a307c4-5aa3-4b52-ba60-2b17c136cd7b",
}

# service -> access -> (roles, scope advice)
SERVICES = {
    "storage-blob": {"read": (["Storage Blob Data Reader"], "the container (or storage account)"),
                     "write": (["Storage Blob Data Contributor"], "the container (or storage account)"),
                     "manage": (["Storage Blob Data Owner"], "the storage account")},
    "storage-queue": {"read": (["Storage Queue Data Reader"], "the queue"),
                      "send": (["Storage Queue Data Message Sender"], "the queue"),
                      "process": (["Storage Queue Data Message Processor"], "the queue"),
                      "write": (["Storage Queue Data Contributor"], "the queue (or storage account)"),
                      "manage": (["Storage Queue Data Contributor"], "the storage account")},
    "storage-table": {"read": (["Storage Table Data Reader"], "the table"),
                      "write": (["Storage Table Data Contributor"], "the table (or storage account)"),
                      "manage": (["Storage Table Data Contributor"], "the storage account")},
    "servicebus": {"read": (["Azure Service Bus Data Receiver"], "the queue or topic subscription"),
                   "write": (["Azure Service Bus Data Sender"], "the queue or topic"),
                   "manage": (["Azure Service Bus Data Owner"], "the namespace")},
    "eventhubs": {"read": (["Azure Event Hubs Data Receiver"], "the event hub"),
                  "write": (["Azure Event Hubs Data Sender"], "the event hub"),
                  "manage": (["Azure Event Hubs Data Owner"], "the namespace")},
    "eventgrid": {"write": (["EventGrid Data Sender"], "the topic or domain")},
    "keyvault-secrets": {"read": (["Key Vault Secrets User"], "the vault (or a single secret)"),
                         "write": (["Key Vault Secrets Officer"], "the vault"),
                         "manage": (["Key Vault Administrator"], "the vault")},
    "keyvault-keys": {"read": (["Key Vault Crypto User"], "the vault (or a single key)"),
                      "write": (["Key Vault Crypto Officer"], "the vault"),
                      "manage": (["Key Vault Administrator"], "the vault")},
    "keyvault-certificates": {"read": (["Key Vault Certificate User"], "the vault (or a single certificate)"),
                              "write": (["Key Vault Certificates Officer"], "the vault"),
                              "manage": (["Key Vault Administrator"], "the vault")},
    "acr": {"read": (["AcrPull"], "the registry"), "write": (["AcrPush"], "the registry")},
    "appconfig": {"read": (["App Configuration Data Reader"], "the App Configuration store"),
                  "write": (["App Configuration Data Owner"], "the App Configuration store")},
    "openai": {"read": (["Cognitive Services OpenAI User"], "the Azure OpenAI / AI Services account"),
               "write": (["Cognitive Services OpenAI Contributor"], "the Azure OpenAI / AI Services account")},
    "search": {"read": (["Search Index Data Reader"], "the search service (or index)"),
               "write": (["Search Index Data Contributor"], "the search service (or index)")},
    "appinsights": {"write": (["Monitoring Metrics Publisher"], "the Application Insights resource (Entra-auth ingestion)")},
    "logs": {"read": (["Log Analytics Reader"], "the Log Analytics workspace")},
    "functions-host-storage": {"manage": (["Storage Blob Data Owner", "Storage Queue Data Contributor",
                                           "Storage Table Data Contributor"], "the function app's storage account")},
    "deploy-appservice": {"write": (["Website Contributor"], "the web app or function app")},
    "deploy-containerapps": {"write": (["Container Apps Contributor", "AcrPush"],
                                       "the container app's resource group (AcrPush on the registry)")},
    "run-containerapps-job": {"write": (["Container Apps Jobs Operator"], "the job")},
}
COSMOS = {"read": ("Cosmos DB Built-in Data Reader", "00000000-0000-0000-0000-000000000001"),
          "write": ("Cosmos DB Built-in Data Contributor", "00000000-0000-0000-0000-000000000002")}
ACCESS_ALIASES = {"reader": "read", "get": "read", "receive": "read", "contributor": "write", "send": "write",
                  "publish": "write", "push": "write", "pull": "read", "owner": "manage", "admin": "manage"}
PRIVILEGED = {"owner", "contributor", "user access administrator", "role based access control administrator"}


class InputError(Exception):
    pass


def resolve(service, access, scope=None, principal=None, ptype="ServicePrincipal"):
    service = (service or "").strip().lower()
    access = (access or "").strip().lower()
    scope = scope or "<SCOPE_RESOURCE_ID>"
    principal = principal or "<PRINCIPAL_OBJECT_ID>"
    if service in ("cosmos", "cosmos-nosql", "cosmosdb"):
        access = ACCESS_ALIASES.get(access, access)
        if access == "manage":
            access = "write"
        if access not in COSMOS:
            raise InputError(f"unknown access {access!r} for cosmos (use read or write)")
        name, rid = COSMOS[access]
        return [{"service": "cosmos", "access": access, "role": name, "roleId": rid,
                 "scope": "the account ('/'), a database or a container (Cosmos DB SQL RBAC, not Azure RBAC)",
                 "command": (f"az cosmosdb sql role assignment create --account-name <ACCOUNT> --resource-group <RG> "
                             f"--role-definition-id {rid} --principal-id {principal} --scope \"/\"")}]
    if service not in SERVICES:
        raise InputError(f"unknown service {service!r}; run --list")
    levels = SERVICES[service]
    if access not in levels:
        access = ACCESS_ALIASES.get(access, access)
    if access not in levels:
        raise InputError(f"unknown access {access!r} for {service}; choose from {', '.join(levels)}")
    roles, advice = levels[access]
    return [{"service": service, "access": access, "role": r, "roleId": R[r], "scope": advice,
             "command": (f"az role assignment create --assignee-object-id {principal} --assignee-principal-type {ptype} "
                         f"--role \"{r}\" --scope \"{scope}\"")} for r in roles]


def is_broad(scope):
    scope = (scope or "").rstrip("/")
    return bool(re.fullmatch(r"(?i)/subscriptions/[^/]+", scope) or "/managementgroups/" in scope.lower() or scope == "")


def audit(items):
    findings = []
    for a in items:
        if not isinstance(a, dict):
            raise InputError("audit file must be a JSON list of role assignments")
        role = str(a.get("roleDefinitionName", "")).strip()
        rl = role.lower()
        ptype = str(a.get("principalType", "")).strip()
        who = a.get("principalName") or a.get("principalId") or "?"
        scope = a.get("scope", "")
        where = f"{role} -> {who} ({ptype or 'unknown type'}) at {scope or '/'}"
        if ptype in ("", "Unknown") or not a.get("principalName"):
            findings.append(("RBAC005", "low", f"{where}: principal deleted or unknown; remove the assignment"))
            if ptype in ("", "Unknown"):
                continue
        if ptype == "ServicePrincipal" and rl == "owner":
            findings.append(("RBAC001", "high", f"{where}: Owner on a service principal; use Contributor plus a "
                             "constrained Role Based Access Control Administrator, or narrower roles"))
        elif ptype == "ServicePrincipal" and rl == "user access administrator":
            findings.append(("RBAC002", "high", f"{where}: User Access Administrator lets this identity grant itself "
                             "any role; use a conditioned Role Based Access Control Administrator"))
        elif ptype == "ServicePrincipal" and rl == "contributor" and is_broad(scope):
            findings.append(("RBAC003", "medium", f"{where}: Contributor at subscription/management-group scope; "
                             "scope it to the resource groups it deploys"))
        elif ptype == "User" and rl in PRIVILEGED and is_broad(scope):
            findings.append(("RBAC004", "medium", f"{where}: privileged role assigned directly to a user; assign to a "
                             "group and make it PIM-eligible"))
    return findings


def print_resolved(rows, as_json):
    if as_json:
        print(json.dumps(rows, indent=2))
        return
    for r in rows:
        print(f"{r['service']} / {r['access']}: {r['role']} ({r['roleId']})")
        print(f"  scope:   {r['scope']}")
        print(f"  command: {r['command']}")


def main():
    ap = argparse.ArgumentParser(description="Least-privilege Azure role finder and role-assignment auditor.")
    ap.add_argument("--service", help="service, e.g. storage-blob, servicebus, keyvault-secrets, cosmos (see --list)")
    ap.add_argument("--access", help="read, write or manage (some services also accept send/process)")
    ap.add_argument("--scope", help="resource ID to scope the assignment to")
    ap.add_argument("--principal-id", help="object (principal) ID of the identity")
    ap.add_argument("--principal-type", default="ServicePrincipal", choices=["ServicePrincipal", "User", "Group"])
    ap.add_argument("--needs", help="JSON file with a list of needs")
    ap.add_argument("--audit", help="JSON export of az role assignment list --all")
    ap.add_argument("--list", action="store_true", help="list known services and access levels")
    ap.add_argument("--json", action="store_true", help="JSON output")
    args = ap.parse_args()

    try:
        if args.list:
            for svc, levels in sorted(SERVICES.items()):
                print(f"{svc:24} {', '.join(levels)}")
            print(f"{'cosmos':24} read, write (Cosmos DB SQL RBAC)")
            return 0
        if args.audit:
            try:
                with open(args.audit, encoding="utf-8-sig") as fh:
                    items = json.load(fh)
            except OSError as e:
                raise InputError(f"cannot read {args.audit}: {e.strerror}")
            except json.JSONDecodeError as e:
                raise InputError(f"{args.audit}: invalid JSON ({e.msg})")
            if not isinstance(items, list):
                raise InputError("audit file must be a JSON list of role assignments")
            findings = audit(items)
            counts = {s: sum(f[1] == s for f in findings) for s in ("high", "medium", "low")}
            if args.json:
                print(json.dumps({"findings": [{"code": c, "severity": s, "message": m} for c, s, m in findings],
                                  "summary": counts}, indent=2))
            else:
                for c, s, m in findings:
                    print(f"{c} [{s}] {m}")
                print(f"{len(items)} assignment(s) checked, {len(findings)} finding(s): "
                      f"{counts['high']} high, {counts['medium']} medium, {counts['low']} low")
            return 1 if counts["high"] or counts["medium"] else 0
        if args.needs:
            try:
                with open(args.needs, encoding="utf-8-sig") as fh:
                    needs = json.load(fh)
            except OSError as e:
                raise InputError(f"cannot read {args.needs}: {e.strerror}")
            except json.JSONDecodeError as e:
                raise InputError(f"{args.needs}: invalid JSON ({e.msg})")
            if not isinstance(needs, list):
                raise InputError("needs file must be a JSON list")
            rows = []
            for n in needs:
                rows += resolve(n.get("service"), n.get("access"), n.get("scope"), n.get("principalId"),
                                n.get("principalType", args.principal_type))
            print_resolved(rows, args.json)
            return 0
        if not args.service or not args.access:
            ap.print_usage(sys.stderr)
            raise InputError("give --service and --access, --needs, --audit or --list")
        print_resolved(resolve(args.service, args.access, args.scope, args.principal_id, args.principal_type), args.json)
        return 0
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

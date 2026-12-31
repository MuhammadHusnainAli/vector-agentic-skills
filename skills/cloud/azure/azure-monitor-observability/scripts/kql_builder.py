#!/usr/bin/env python3
"""Generate ready-to-run KQL for common Application Insights / Log Analytics questions.

Two table styles:
  classic    Application Insights resource (Logs blade on the App Insights resource): requests, dependencies,
             exceptions, traces, availabilityResults; columns timestamp, duration, resultCode, success, cloud_RoleName
  workspace  Log Analytics workspace tables: AppRequests, AppDependencies, AppExceptions, AppTraces,
             AppAvailabilityResults; columns TimeGenerated, DurationMs, ResultCode, Success, AppRoleName

Queries:
  error-rate                     failed request percentage per time bin
  latency-percentiles            p50/p95/p99 request duration per operation
  top-exceptions                 most frequent exception types with a sample message
  slow-dependencies              dependencies by p95 duration and failure count
  failed-requests-by-operation   failures grouped by operation and result code
  cold-starts                    Azure Functions host start events (cold starts) per role instance
  availability                   availability test success rate per location
  trace-by-operation             every telemetry row for one operation_Id (needs --operation-id)

Usage:
    python kql_builder.py --query error-rate [--table-style classic|workspace] [--app-role orders-api]
                          [--window 24h] [--bin 5m] [--operation-id ID]
    python kql_builder.py --list

Exit codes: 0 query printed, 2 unknown query or bad argument.
"""

import argparse
import re
import sys

TIMESPAN = re.compile(r"^\d+(ms|s|m|h|d)$")

COLS = {
    "classic": {"req": "requests", "dep": "dependencies", "exc": "exceptions", "trc": "traces",
                "avail": "availabilityResults", "time": "timestamp", "dur": "duration", "code": "resultCode",
                "ok": "success", "role": "cloud_RoleName", "inst": "cloud_RoleInstance", "op": "operation_Name",
                "opid": "operation_Id", "type": "type", "msg": "outerMessage", "target": "target",
                "dname": "name", "loc": "location", "union": "union requests, dependencies, exceptions, traces"},
    "workspace": {"req": "AppRequests", "dep": "AppDependencies", "exc": "AppExceptions", "trc": "AppTraces",
                  "avail": "AppAvailabilityResults", "time": "TimeGenerated", "dur": "DurationMs", "code": "ResultCode",
                  "ok": "Success", "role": "AppRoleName", "inst": "AppRoleInstance", "op": "OperationName",
                  "opid": "OperationId", "type": "ExceptionType", "msg": "OuterMessage", "target": "Target",
                  "dname": "Name", "loc": "Location",
                  "union": "union AppRequests, AppDependencies, AppExceptions, AppTraces"},
}


def role_filter(c, role):
    return f"\n| where {c['role']} == '{role}'" if role else ""


def build(query, style, role, window, bin_, op_id):
    c = COLS[style]
    rf = role_filter(c, role)
    ago = f"| where {c['time']} > ago({window})"
    if query == "error-rate":
        return (f"{c['req']}\n{ago}{rf}\n"
                f"| summarize total = count(), failed = countif({c['ok']} == false) by bin({c['time']}, {bin_})\n"
                f"| extend error_rate_pct = round(100.0 * failed / total, 2)\n"
                f"| order by {c['time']} asc\n| render timechart")
    if query == "latency-percentiles":
        return (f"{c['req']}\n{ago}{rf}\n"
                f"| summarize requests = count(), p50 = percentile({c['dur']}, 50), p95 = percentile({c['dur']}, 95),\n"
                f"            p99 = percentile({c['dur']}, 99) by {c['op']}\n"
                f"| order by p95 desc\n| take 25")
    if query == "top-exceptions":
        return (f"{c['exc']}\n{ago}{rf}\n"
                f"| summarize occurrences = count(), sample = any({c['msg']}), operations = dcount({c['opid']}) by {c['type']}\n"
                f"| order by occurrences desc\n| take 20")
    if query == "slow-dependencies":
        return (f"{c['dep']}\n{ago}{rf}\n"
                f"| summarize calls = count(), failures = countif({c['ok']} == false), p95 = percentile({c['dur']}, 95)\n"
                f"    by {c['target']}, {c['dname']}\n"
                f"| order by p95 desc\n| take 20")
    if query == "failed-requests-by-operation":
        return (f"{c['req']}\n{ago}{rf}\n| where {c['ok']} == false\n"
                f"| summarize failures = count() by {c['op']}, {c['code']}\n"
                f"| order by failures desc")
    if query == "cold-starts":
        msg_col = "message" if style == "classic" else "Message"
        return (f"{c['trc']}\n{ago}{rf}\n"
                f"| where {msg_col} has 'Host started' or {msg_col} has 'Host initialized'\n"
                f"| summarize cold_starts = count() by bin({c['time']}, {bin_}), {c['inst']}\n"
                f"| order by {c['time']} asc")
    if query == "availability":
        return (f"{c['avail']}\n{ago}\n"
                f"| summarize tests = count(), passed = countif({c['ok']} == true) by {c['dname']}, {c['loc']}\n"
                f"| extend availability_pct = round(100.0 * passed / tests, 3)\n"
                f"| order by availability_pct asc")
    if query == "trace-by-operation":
        return (f"{c['union']}\n{ago}\n| where {c['opid']} == '{op_id}'\n"
                f"| project {c['time']}, itemType = $table, {c['op']}, {c['role']}\n"
                f"| order by {c['time']} asc")
    raise KeyError(query)


QUERIES = ["error-rate", "latency-percentiles", "top-exceptions", "slow-dependencies",
           "failed-requests-by-operation", "cold-starts", "availability", "trace-by-operation"]


def main():
    ap = argparse.ArgumentParser(description="Generate KQL for Application Insights / Log Analytics.")
    ap.add_argument("--query", help="one of: " + ", ".join(QUERIES))
    ap.add_argument("--table-style", choices=["classic", "workspace"], default="workspace",
                    help="classic App Insights tables or Log Analytics workspace tables (default)")
    ap.add_argument("--app-role", default="", help="filter on cloud role name (service.name)")
    ap.add_argument("--window", default="24h", help="look-back window, e.g. 1h, 24h, 7d (default 24h)")
    ap.add_argument("--bin", default="5m", help="time bin for charts (default 5m)")
    ap.add_argument("--operation-id", default="", help="operation/trace ID for trace-by-operation")
    ap.add_argument("--list", action="store_true", help="list available queries")
    args = ap.parse_args()

    if args.list:
        print("\n".join(QUERIES))
        return 0
    if not args.query:
        print("error: --query is required (or use --list)", file=sys.stderr)
        return 2
    if args.query not in QUERIES:
        print(f"error: unknown query '{args.query}'; choose from: {', '.join(QUERIES)}", file=sys.stderr)
        return 2
    for name, value in (("--window", args.window), ("--bin", args.bin)):
        if not TIMESPAN.match(value):
            print(f"error: {name} '{value}' is not a KQL timespan like 15m, 24h or 7d", file=sys.stderr)
            return 2
    if args.query == "trace-by-operation" and not re.fullmatch(r"[0-9a-fA-F-]{8,64}", args.operation_id or ""):
        print("error: trace-by-operation needs --operation-id (hex trace ID)", file=sys.stderr)
        return 2
    if args.app_role and "'" in args.app_role:
        print("error: --app-role must not contain quotes", file=sys.stderr)
        return 2
    print(build(args.query, args.table_style, args.app_role, args.window, args.bin, args.operation_id))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Lint Celery task code for reliability problems that show up in production.

Finds tasks decorated with @app.task, @shared_task, @celery.task (any *.task decorator) and inspects their options,
bodies and the places they are enqueued.

Checks:
  CL001 high    task enqueued (.delay/.apply_async/.s().delay) inside transaction.atomic without transaction.on_commit:
                the worker can run before the commit (row not found) or for a rolled-back transaction
  CL002 high    result.get() on another task inside a task: blocks a worker slot, deadlocks when the pool is full
  CL003 high    max_retries=None (retries forever)
  CL004 medium  retries without backoff: self.retry() without countdown and no retry_backoff, or autoretry_for without retry_backoff
  CL005 medium  autoretry_for=(Exception,) retries permanent errors too
  CL006 medium  no time_limit/soft_time_limit on the task (hung tasks hold workers forever; ok if set globally)
  CL007 medium  task parameter annotated with a model/object type: pass IDs, objects go stale and may not serialise
  CL008 medium  time.sleep() inside a task: use countdown/eta or retry with delay instead of blocking a worker
  CL009 info    acks_late not enabled: a worker crash loses the task (enable with idempotent tasks)

Usage:
    python celery_lint.py app/tasks.py [more.py or directories ...] [--json]

Exit codes: 0 no high/medium findings, 1 findings, 2 unreadable input or syntax error.
"""

import argparse
import ast
import json
import os
import sys

PRIMITIVES = {"int", "str", "float", "bool", "dict", "list", "tuple", "None", "UUID", "Decimal", "bytes", "Any",
              "Optional", "List", "Dict", "Tuple", "datetime", "date", "set"}


def kw(call, name):
    for k in getattr(call, "keywords", []):
        if k.arg == name:
            return k.value
    return None


def is_task_decorator(d):
    target = d.func if isinstance(d, ast.Call) else d
    if isinstance(target, ast.Attribute):
        return target.attr == "task"
    return isinstance(target, ast.Name) and target.id in ("shared_task", "task")


def enqueue_call(node):
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("delay", "apply_async")


def inside_on_commit(stack):
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "on_commit"
               or isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "on_commit" for n in stack)


def atomic_ctx(node):
    for item in getattr(node, "items", []):
        e = item.context_expr
        f = e.func if isinstance(e, ast.Call) else e
        if isinstance(f, ast.Attribute) and f.attr == "atomic" or isinstance(f, ast.Name) and f.id == "atomic":
            return True
    return False


def atomic_func(fn):
    for d in fn.decorator_list:
        f = d.func if isinstance(d, ast.Call) else d
        if isinstance(f, ast.Attribute) and f.attr == "atomic" or isinstance(f, ast.Name) and f.id == "atomic":
            return True
    return False


def lint_file(path):
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src, filename=path)
    found = []
    add = lambda code, sev, line, msg: found.append({"code": code, "severity": sev, "where": f"{path}:{line}", "message": msg})

    def walk(node, stack, in_atomic, in_task):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            in_atomic = in_atomic or atomic_func(node)
        if isinstance(node, (ast.With, ast.AsyncWith)) and atomic_ctx(node):
            in_atomic = True
        if enqueue_call(node) and in_atomic and not inside_on_commit(stack):
            add("CL001", "high", node.lineno, f".{node.func.attr}() inside a transaction: wrap in transaction.on_commit(lambda: ...)")
        if in_task and isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get":
            v = node.func.value
            if enqueue_call(v) or (isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == "AsyncResult"):
                add("CL002", "high", node.lineno, "waiting on another task's result inside a task; chain or chord instead")
        if in_task and isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "sleep" \
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "time":
            add("CL008", "medium", node.lineno, "time.sleep() blocks a worker; use retry(countdown=...) or apply_async(countdown=...)")
        for child in ast.iter_child_nodes(node):
            walk(child, stack + [node], in_atomic, in_task)

    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        decos = [d for d in fn.decorator_list if is_task_decorator(d)]
        if not decos:
            continue
        d = decos[0] if isinstance(decos[0], ast.Call) else ast.Call(func=decos[0], args=[], keywords=[])
        mr = kw(d, "max_retries")
        if isinstance(mr, ast.Constant) and mr.value is None:
            add("CL003", "high", fn.lineno, f"task {fn.name}: max_retries=None retries forever")
        backoff = kw(d, "retry_backoff")
        has_backoff = backoff is not None and not (isinstance(backoff, ast.Constant) and backoff.value is False)
        auto = kw(d, "autoretry_for")
        if auto is not None and not has_backoff:
            add("CL004", "medium", fn.lineno, f"task {fn.name}: autoretry_for without retry_backoff=True (and retry_jitter)")
        if isinstance(auto, (ast.Tuple, ast.List)) and any(isinstance(e, ast.Name) and e.id in ("Exception", "BaseException") for e in auto.elts):
            add("CL005", "medium", fn.lineno, f"task {fn.name}: autoretry_for=(Exception,) also retries permanent errors")
        for n in ast.walk(fn):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "retry" \
                    and isinstance(n.func.value, ast.Name) and n.func.value.id == "self" and kw(n, "countdown") is None \
                    and kw(n, "eta") is None and not has_backoff:
                add("CL004", "medium", n.lineno, f"task {fn.name}: self.retry() without countdown retries immediately")
        if kw(d, "time_limit") is None and kw(d, "soft_time_limit") is None:
            add("CL006", "medium", fn.lineno, f"task {fn.name}: no time_limit/soft_time_limit (fine if task_time_limit is set globally)")
        for arg in fn.args.args + fn.args.kwonlyargs:
            ann = arg.annotation
            name = ann.id if isinstance(ann, ast.Name) else ann.attr if isinstance(ann, ast.Attribute) else None
            if name and name not in PRIMITIVES and arg.arg != "self":
                add("CL007", "medium", fn.lineno, f"task {fn.name}: parameter '{arg.arg}: {name}' passes an object; pass its ID")
        if kw(d, "acks_late") is None:
            add("CL009", "info", fn.lineno, f"task {fn.name}: acks_late not set (set it, or task_acks_late globally, for idempotent tasks)")
        for child in fn.body:
            walk(child, [fn], False, True)
    for node in tree.body:
        if not (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(is_task_decorator(d) for d in node.decorator_list)):
            walk(node, [], False, False)
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    files = []
    for p in a.paths:
        if os.path.isdir(p):
            files += [os.path.join(r, f) for r, _, fs in os.walk(p) for f in fs if f.endswith(".py")]
        else:
            files.append(p)
    found = []
    for f in sorted(files):
        try:
            found += lint_file(f)
        except (OSError, SyntaxError, UnicodeDecodeError) as e:
            print(f"error: {f}: {e}", file=sys.stderr)
            return 2
    order = {"high": 0, "medium": 1, "info": 2}
    found.sort(key=lambda x: (order[x["severity"]], x["code"], x["where"]))
    if a.json:
        print(json.dumps(found, indent=2))
    else:
        for x in found:
            print(f"{x['code']} [{x['severity']}] {x['where']}: {x['message']}")
        c = {s: sum(x["severity"] == s for x in found) for s in order}
        print(f"\n{len(files)} file(s): {c['high']} high, {c['medium']} medium, {c['info']} info")
    return 1 if any(x["severity"] in ("high", "medium") for x in found) else 0


if __name__ == "__main__":
    sys.exit(main())

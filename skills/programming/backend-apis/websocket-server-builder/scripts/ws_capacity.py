#!/usr/bin/env python3
"""Capacity plan for a WebSocket (or SSE) fleet: nodes, delivery throughput, bandwidth, backplane load and reconnect storms.

Model:
  inbound      messages/s = connections x messages per connection per minute / 60
  deliveries   outbound messages/s = inbound x average fan-out (recipients per message) + server pushes
  nodes        max(connections / per-node connection limit, connections x memory per connection / node memory,
                   deliveries / per-node delivery rate, outbound bandwidth / NIC) + 1 spare
  backplane    each published message goes to every node with a subscriber: inbound x min(fan-out, nodes)
  heartbeats   connections / heartbeat interval pings per second
  storms       a failed node's connections reconnect within --reconnect-window-s; a full redeploy reconnects everyone

Warnings:
  WC001 reconnects after one node fails exceed --max-handshakes-per-node across the surviving nodes
  WC002 a full-fleet reconnect (deploy, LB restart) exceeds handshake capacity: drain gradually with jitter
  WC003 outbound bandwidth per node above 70% of --node-gbps
  WC004 fan-out above 1,000 per message: use topic sharding / hierarchical fan-out, not per-connection loops
  WC005 heartbeat interval under 10 s at large scale (ping traffic dominates)

Usage:
    python ws_capacity.py --connections 2000000 --msgs-per-conn-min 2 --fanout 50 --msg-bytes 300
    python ws_capacity.py --connections 500000 --msgs-per-conn-min 1 --fanout 5000 --json

Exit codes: 0 plan, 1 plan with warnings, 2 bad arguments.
"""

import argparse
import json
import math
import sys


def positive(v):
    f = float(v)
    if f <= 0:
        raise argparse.ArgumentTypeError("must be > 0")
    return f


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--connections", type=positive, required=True, help="peak concurrent connections")
    ap.add_argument("--msgs-per-conn-min", type=float, default=1, help="client messages per connection per minute (default 1)")
    ap.add_argument("--fanout", type=positive, default=1, help="average recipients per client message (default 1)")
    ap.add_argument("--server-pushes", type=float, default=0, help="extra server-originated deliveries per second")
    ap.add_argument("--msg-bytes", type=positive, default=200, help="average message size on the wire (default 200)")
    ap.add_argument("--mem-per-conn-kb", type=positive, default=30, help="memory per connection incl. buffers (default 30 KB)")
    ap.add_argument("--node-mem-gb", type=positive, default=16, help="usable memory per node for connections (default 16)")
    ap.add_argument("--node-conns", type=positive, default=200000, help="max connections per node (fds, tuning) (default 200k)")
    ap.add_argument("--node-deliveries", type=positive, default=300000, help="outbound messages/s per node (default 300k)")
    ap.add_argument("--node-gbps", type=positive, default=10, help="NIC bandwidth per node in Gbit/s (default 10)")
    ap.add_argument("--heartbeat-s", type=positive, default=30, help="ping interval in seconds (default 30)")
    ap.add_argument("--reconnect-window-s", type=positive, default=30, help="window over which clients reconnect (default 30)")
    ap.add_argument("--max-handshakes-per-node", type=positive, default=2000, help="TLS+WS handshakes/s per node (default 2000)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.msgs_per_conn_min < 0 or a.server_pushes < 0:
        print("error: rates must be >= 0", file=sys.stderr)
        return 2

    inbound = a.connections * a.msgs_per_conn_min / 60
    deliveries = inbound * a.fanout + a.server_pushes
    out_gbps = deliveries * a.msg_bytes * 8 / 1e9
    by_conns = a.connections / a.node_conns
    by_mem = a.connections * a.mem_per_conn_kb / 1e6 / a.node_mem_gb
    by_deliv = deliveries / a.node_deliveries
    by_net = out_gbps / (a.node_gbps * 0.7)
    nodes = math.ceil(max(by_conns, by_mem, by_deliv, by_net, 1)) + 1
    per_node_conns = a.connections / nodes
    backplane = inbound * min(a.fanout, nodes)
    pings = a.connections / a.heartbeat_s
    failover_rate = per_node_conns / a.reconnect_window_s / max(nodes - 1, 1)
    full_rate = a.connections / a.reconnect_window_s / nodes
    limiting = max((by_conns, "connections per node"), (by_mem, "memory"), (by_deliv, "delivery rate"), (by_net, "bandwidth"))[1]
    warn = []
    if failover_rate > a.max_handshakes_per_node:
        warn.append(("WC001", f"{failover_rate:,.0f} handshakes/s per surviving node when one node fails: widen the reconnect jitter or add nodes"))
    if full_rate > a.max_handshakes_per_node:
        warn.append(("WC002", f"full reconnect needs {full_rate:,.0f} handshakes/s per node: drain nodes gradually, jittered client backoff, "
                              f"reconnect window >= {math.ceil(a.connections / nodes / a.max_handshakes_per_node)} s"))
    if out_gbps / nodes > a.node_gbps * 0.7:
        warn.append(("WC003", f"{out_gbps / nodes:,.1f} Gbit/s per node exceeds 70% of {a.node_gbps:g} Gbit/s"))
    if a.fanout > 1000:
        warn.append(("WC004", f"fan-out {a.fanout:,.0f} per message: publish once per node via topics; shard large rooms"))
    if a.heartbeat_s < 10 and a.connections > 100000:
        warn.append(("WC005", f"{pings:,.0f} pings/s from a {a.heartbeat_s:g} s heartbeat"))
    rows = [
        ("Inbound messages", f"{inbound:,.0f}/s"),
        ("Outbound deliveries", f"{deliveries:,.0f}/s ({out_gbps:,.2f} Gbit/s)"),
        ("Nodes", f"{nodes} incl. 1 spare (limited by {limiting}); {per_node_conns:,.0f} connections each"),
        ("Memory per node", f"{per_node_conns * a.mem_per_conn_kb / 1e6:,.1f} GB for connections"),
        ("Backplane (pub/sub)", f"{backplane:,.0f} node deliveries/s"),
        ("Heartbeats", f"{pings:,.0f} pings/s"),
        ("Node failure", f"{per_node_conns:,.0f} reconnects -> {failover_rate:,.0f} handshakes/s per surviving node"),
        ("Full redeploy", f"{full_rate:,.0f} handshakes/s per node over {a.reconnect_window_s:g} s"),
    ]
    if a.json:
        print(json.dumps({"inbound": inbound, "deliveries": deliveries, "out_gbps": out_gbps, "nodes": nodes,
                          "per_node_connections": per_node_conns, "backplane": backplane, "pings": pings,
                          "failover_handshakes_per_node": failover_rate, "full_reconnect_handshakes_per_node": full_rate,
                          "warnings": [{"code": c, "message": m} for c, m in warn]}, indent=2))
    else:
        w = max(len(k) for k, _ in rows)
        for k, v in rows:
            print(f"{k:<{w}}  {v}")
        if warn:
            print()
        for c, m in warn:
            print(f"{c} [warn] {m}")
    return 1 if warn else 0


if __name__ == "__main__":
    sys.exit(main())

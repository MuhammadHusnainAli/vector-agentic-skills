#!/usr/bin/env python3
"""Size a Kafka topic and cluster from message rate, size, consumer speed and retention.

Model:
  write MB/s      = msgs/s x msg bytes x compression ratio
  partitions      = max(consumer parallelism, write throughput / per-partition target) x growth, rounded up
                    consumer parallelism = msgs/s / one consumer's msgs/s (a partition is consumed by one member per group)
  storage         = write MB/s x retention x replication factor
  brokers         = max(storage / disk per broker, network / NIC budget, replication factor)
                    network per broker accounts for replication traffic and every consumer group reading the data
  catch-up time   = backlog / (consumer capacity - incoming rate) for a consumer group that fell behind

Warnings:
  KS001 consumer group can't keep up (capacity <= incoming rate)
  KS002 messages larger than 1 MB (default max.message.bytes): use claim checks (store payload, send a reference)
  KS003 more than --max-partitions-per-broker partitions per broker
  KS004 replication factor below 3 or min.insync.replicas guidance violated
  KS005 catch-up after an outage longer than --max-catchup-min

Usage:
    python kafka_sizing.py --msgs-per-sec 200000 --msg-bytes 800 --consumer-rate 5000 --retention-hours 72
    python kafka_sizing.py --msgs-per-sec 1000000 --msg-bytes 500 --consumer-rate 20000 --consumer-groups 4 --json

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
    ap.add_argument("--msgs-per-sec", type=positive, required=True, help="peak messages per second into the topic")
    ap.add_argument("--msg-bytes", type=positive, required=True, help="average message size (key + value + headers)")
    ap.add_argument("--consumer-rate", type=positive, required=True, help="messages/s one consumer instance processes")
    ap.add_argument("--consumer-groups", type=int, default=1, help="consumer groups reading the topic (default 1)")
    ap.add_argument("--retention-hours", type=positive, default=168, help="retention (default 168 = 7 days)")
    ap.add_argument("--replication", type=int, default=3, help="replication factor (default 3)")
    ap.add_argument("--compression", type=positive, default=0.5, help="compressed/raw size ratio (default 0.5; zstd/lz4 on JSON)")
    ap.add_argument("--partition-mbps", type=positive, default=10, help="target write MB/s per partition (default 10)")
    ap.add_argument("--growth", type=positive, default=2, help="headroom factor for growth (default 2)")
    ap.add_argument("--broker-disk-tb", type=positive, default=8, help="usable disk per broker in TB at 70%% fill (default 8)")
    ap.add_argument("--broker-net-mbps", type=positive, default=500, help="network budget per broker in MB/s (default 500)")
    ap.add_argument("--max-partitions-per-broker", type=int, default=4000)
    ap.add_argument("--outage-min", type=positive, default=30, help="consumer outage to recover from in minutes (default 30)")
    ap.add_argument("--max-catchup-min", type=positive, default=60, help="acceptable catch-up time (default 60)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.replication < 1 or a.consumer_groups < 1:
        print("error: --replication and --consumer-groups must be >= 1", file=sys.stderr)
        return 2

    warn = []
    write_mbps = a.msgs_per_sec * a.msg_bytes * a.compression / 1e6
    by_consumers = math.ceil(a.msgs_per_sec / a.consumer_rate)
    by_throughput = math.ceil(write_mbps / a.partition_mbps)
    partitions = math.ceil(max(by_consumers, by_throughput) * a.growth)
    # round up to a multiple of 6 so it divides evenly over 1/2/3/6 consumers or brokers
    partitions = int(math.ceil(partitions / 6) * 6)
    storage_tb = write_mbps * 3600 * a.retention_hours * a.replication / 1e6
    net_total = write_mbps * a.replication + write_mbps * a.consumer_groups      # inbound + replication + consumer reads
    brokers = max(math.ceil(storage_tb / a.broker_disk_tb), math.ceil(net_total / a.broker_net_mbps), a.replication)
    per_broker_parts = partitions * a.replication / brokers
    consumers = min(partitions, by_consumers)
    capacity = partitions * a.consumer_rate                                       # max with one consumer per partition
    backlog = a.msgs_per_sec * a.outage_min * 60
    spare = capacity - a.msgs_per_sec
    catchup_min = backlog / spare / 60 if spare > 0 else float("inf")

    if spare <= 0:
        warn.append(("KS001", "consumer capacity at full parallelism doesn't exceed the incoming rate: more partitions or faster consumers"))
    if a.msg_bytes > 1_000_000:
        warn.append(("KS002", f"{a.msg_bytes:,.0f}-byte messages exceed the 1 MB default; store payloads elsewhere and send references"))
    if per_broker_parts > a.max_partitions_per_broker:
        warn.append(("KS003", f"{per_broker_parts:,.0f} partition replicas per broker; add brokers or fewer partitions"))
    if a.replication < 3:
        warn.append(("KS004", f"replication factor {a.replication}: use 3 with min.insync.replicas=2 and acks=all for durability"))
    if catchup_min > a.max_catchup_min:
        warn.append(("KS005", f"catching up after a {a.outage_min:g} min outage takes {catchup_min:,.0f} min; add consumer capacity"))

    rows = [
        ("Write throughput", f"{write_mbps:,.1f} MB/s compressed ({a.msgs_per_sec:,.0f} msg/s x {a.msg_bytes:,.0f} B x {a.compression:g})"),
        ("Partitions", f"{partitions} (consumers need {by_consumers}, throughput needs {by_throughput}, x{a.growth:g} growth, rounded to a multiple of 6)"),
        ("Consumers per group", f"{consumers} at peak (up to {partitions})"),
        ("Storage", f"{storage_tb:,.1f} TB ({a.retention_hours:g} h retention x RF {a.replication})"),
        ("Cluster network", f"{net_total:,.0f} MB/s (writes x RF + {a.consumer_groups} consumer group(s))"),
        ("Brokers", f"{brokers} ({per_broker_parts:,.0f} partition replicas each)"),
        ("Catch-up after outage", f"{backlog:,.0f} messages backlog after {a.outage_min:g} min; {catchup_min:,.1f} min to catch up"),
        ("Producer settings", "acks=all, enable.idempotence=true, compression.type=zstd, linger.ms=5-20, batch.size=64-256 KB"),
        ("Topic settings", f"replication.factor={a.replication}, min.insync.replicas={max(1, a.replication - 1)}, retention.ms={int(a.retention_hours * 3600000)}"),
    ]
    if a.json:
        print(json.dumps({"write_mbps": write_mbps, "partitions": partitions, "consumers": consumers, "storage_tb": storage_tb,
                          "network_mbps": net_total, "brokers": brokers, "catchup_min": catchup_min,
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

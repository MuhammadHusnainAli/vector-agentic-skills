# Software Architecture & Design script cases (see tests/run_tests.sh for syntax)

# ---- Architecture styles
MC="$AR/modular-monolith-designer/scripts/module_coupling.py"
t 'module_coupling: cycle detected' 1 'MC001 [error] cycle: billing -> orders -> billing' "$MC" --root "$FX/ar/modmono_bad"
t 'module_coupling: deep import into internals' 1 "MC002 [warning] orders imports billing internals: 'billing.domain.invoice' in orders/model.py" "$MC" --root "$FX/ar/modmono_bad"
t 'module_coupling: zone of pain' 1 'MC004 [info] shared: zone of pain' "$MC" --root "$FX/ar/modmono_bad"
t 'module_coupling: metrics row' 1 'orders       2   1   3  0.75  0.00  0.25' "$MC" --root "$FX/ar/modmono_bad"
t 'module_coupling: public sub-package allowed' 1 '4 modules, 1 errors, 1 warnings' "$MC" --root "$FX/ar/modmono_bad" --public api,money
t 'module_coupling: clean TS modules with alias' 0 '3 modules, 0 errors, 0 warnings' "$MC" --root "$FX/ar/modmono_good" --prefix @/
t 'module_coupling: dot output' 0 '"orders" -> "catalog" [label="1"];' "$MC" --root "$FX/ar/modmono_good" --prefix @/ --dot
t 'module_coupling: missing root exits 2' 2 'is not a directory' "$MC" --root "$FX/ar/nope"
LR="$AR/clean-architecture-layer-reviewer/scripts/layer_rules.py"
t 'layer_rules: outward import from domain' 1 "LR001 [error] domain/order.py:3: domain imports outer layer adapters ('..adapters.persistence')" "$LR" --root "$FX/ar/layers_bad"
t 'layer_rules: application imports adapters' 1 "LR001 [error] application/place_order.py:2: application imports outer layer adapters ('adapters.web')" "$LR" --root "$FX/ar/layers_bad"
t 'layer_rules: forbidden framework in domain' 1 "LR002 [error] domain/order.py:2: domain imports forbidden package 'sqlalchemy.orm'" "$LR" --root "$FX/ar/layers_bad" --forbid domain=sqlalchemy,fastapi
t 'layer_rules: unlayered files' 1 'LR004 [info] ' "$LR" --root "$FX/ar/layers_bad"
t 'layer_rules: clean TS layers' 0 '0 errors, 0 warnings' "$LR" --root "$FX/ar/layers_good" --prefix @/ --forbid domain=@prisma,express
t 'layer_rules: strict mode skip' 1 "LR003 [warning] infrastructure/prisma-order-repository.ts:2: adapters skips application to import domain" "$LR" --root "$FX/ar/layers_good" --prefix @/ --strict
t 'layer_rules: custom layers' 0 'Layers (inner -> outer): domain (1 files) -> application (1 files) -> adapters (1 files)' "$LR" --root "$FX/ar/layers_good" --prefix @/ --layer domain --layer application --layer adapters=infrastructure
t 'layer_rules: unknown forbid layer exits 2' 2 'unknown layer' "$LR" --root "$FX/ar/layers_good" --forbid nope=x

# ---- System design
QM="$AR/scalability-bottleneck-analyzer/scripts/queue_model.py"
t 'queue_model: M/M/1 matches 1/(mu-lambda)' 0 'End to end at 8 req/s: mean 500.0 ms' "$QM" --rate 8 --stage single:100:1 --max-util 0.85
t 'queue_model: Erlang C(2,1) = 1/3' 0 'pair        1    100 ms        2   0.50    0.333   33.33 ms' "$QM" --rate 10 --stage pair:100:2
t 'queue_model: saturated db stage' 1 'QM001 [error] db saturated: utilisation 1.20; needs >= 10 servers to be stable, 12 for 80% utilisation' "$QM" --rate 800 --stage api:20:32 --stage db:4:8:3 --stage cache:0.5:4:2 --target-ms 100
t 'queue_model: bottleneck and rate at target' 1 'QM004 [info] bottleneck db: max 667 req/s (0.83x current); p99 <= 100 ms up to 603 req/s' "$QM" --rate 800 --stage api:20:32 --stage db:4:8:3 --stage cache:0.5:4:2 --target-ms 100
t 'queue_model: healthy path' 0 'End to end at 500 req/s: mean 34.1 ms, p99 <= 53.5 ms' "$QM" --rate 500 --stage api:20:32 --stage db:4:8:3 --target-ms 100
t 'queue_model: high utilisation warning' 1 'QM002 [warning] db at 90% utilisation' "$QM" --rate 600 --stage api:20:32 --stage db:4:8:3
t 'queue_model: bad stage exits 2' 2 'expected NAME:SERVICE_MS:SERVERS' "$QM" --rate 10 --stage api:20
ES="$AR/capacity-estimation-calculator/scripts/estimate.py"
t 'estimate: rates from DAU' 0 'Reads        10,000,000,000/day = 115,741/s avg, 347,222/s peak  (write:read 1:50)' "$ES" --dau 100M --writes-per-user 2 --reads-per-user 100 --object-size 1KB --response-size 2KB
t 'estimate: storage with replication' 0 'Retained     365.0 TB over 5 years; 1.1 PB with 3x replication' "$ES" --dau 100M --writes-per-user 2 --reads-per-user 100 --object-size 1KB --response-size 2KB
t 'estimate: servers' 0 'App servers  102 = 354,167 peak req/s / (5,000 req/s x 0.7 utilisation)' "$ES" --dau 100M --writes-per-user 2 --reads-per-user 100 --object-size 1KB --response-size 2KB
t 'estimate: write-heavy note' 0 'CE001 [info] peak writes 6,944/s' "$ES" --dau 100M --writes-per-user 2 --reads-per-user 100 --object-size 1KB --response-size 2KB
t 'estimate: url shortener totals' 0 'Cache        33.0 GB = 0.2 x one day of reads (165.0 GB)' "$ES" --writes-per-day 3.3M --reads-per-day 330M --object-size 500B --retention-years 10
t 'estimate: no traffic exits 2' 2 'no traffic' "$ES" --dau 1M
t 'estimate: bad size exits 2' 2 'expected a size' "$ES" --dau 1M --reads-per-user 5 --object-size 2XB
LS="$AR/rate-limiter-system-designer/scripts/limiter_sim.py"
t 'limiter_sim: fixed window boundary burst' 0 'LS001 [warning] fixed-window admitted 20 requests in one 10 s sliding window (limit 10, 2.0x)' "$LS" --limit 10 --window 10 --trace "$FX/ar/limiter_boundary.txt"
t 'limiter_sim: sliding log is exact' 0 'sliding-log             14        10    41.7%                 10' "$LS" --limit 10 --window 10 --trace "$FX/ar/limiter_boundary.txt"
t 'limiter_sim: per-key state' 0 'Traffic: 24 requests, 2 key(s)' "$LS" --limit 10 --window 10 --trace "$FX/ar/limiter_boundary.txt"
t 'limiter_sim: token bucket burst allowance' 0 'LS001 [warning] token-bucket admitted 19 requests in one 1 s sliding window' "$LS" --limit 10 --window 1 --poisson 8 --seconds 30 --burst 25@10.95 --seed 7
t 'limiter_sim: no traffic exits 2' 2 'give --trace FILE' "$LS" --limit 10 --window 1
t 'limiter_sim: bad burst exits 2' 2 'expected COUNT@TIME' "$LS" --limit 10 --window 1 --burst 25
IDS="$AR/url-shortener-system-designer/scripts/id_space.py"
t 'id_space: recommended counter length' 0 'counter / sequence (encode an integer)      6' "$IDS" --ids 36.5B
t 'id_space: random with check' 0 'random + uniqueness check and retry         8' "$IDS" --ids 36.5B
t 'id_space: exhaustion time' 1 '  7     3.5e+12     0.0104                 1        0.0104     0.0104             964.8' "$IDS" --ids 36.5B --per-day 10M --length 7
t 'id_space: guessable links' 1 'ID003 [warning] a random guess hits a live ID with probability 0.0104' "$IDS" --ids 36.5B --length 7
t 'id_space: too short' 1 'ID001 [warning] length 5 holds' "$IDS" --ids 36.5B --length 5
t 'id_space: hex counter length' 0 'counter / sequence (encode an integer)      5' "$IDS" --ids 1M --alphabet hex
t 'id_space: bad alphabet exits 2' 2 'at least 2 distinct characters' "$IDS" --ids 1M --alphabet aa

# ---- Architecture documentation
AI="$AR/architecture-decision-record-writer/scripts/adr_index.py"
t 'adr_index: good folder with up-to-date index' 0 '0 errors, 0 warnings' "$AI" "$FX/ar/adr_good" --check "$FX/ar/adr_good/README.md"
t 'adr_index: index table' 0 '| 0002 | [Use Redis for sessions](0002-use-redis-for-sessions.md) | Superseded | 2026-02-03 |' "$AI" "$FX/ar/adr_good" --index
t 'adr_index: duplicate numbers' 1 'AD001 [error] 0001: duplicate number: 0001-use-graphql.md, 0001-use-kafka.md' "$AI" "$FX/ar/adr_bad" --today 2026-11-27
t 'adr_index: superseded without link' 1 'AD004 [error] 0001-use-kafka.md: superseded but no link' "$AI" "$FX/ar/adr_bad" --today 2026-11-27
t 'adr_index: one-way supersession' 1 "AD005 [warning] 0005-replace-rest-with-grpc.md: superseded by 0006-keep-rest.md, but 0006-keep-rest.md doesn't say" "$AI" "$FX/ar/adr_bad" --today 2026-11-27
t 'adr_index: broken link' 1 'AD003 [error] 0001-use-kafka.md: broken link to benchmarks/kafka.md' "$AI" "$FX/ar/adr_bad" --today 2026-11-27
t 'adr_index: stale proposal' 1 'AD008 [info] 0004-adopt-kubernetes.md: proposed 271 days ago' "$AI" "$FX/ar/adr_bad" --today 2026-11-27
t 'adr_index: stale index' 1 'AD009 [error]' "$AI" "$FX/ar/adr_bad" --check "$FX/ar/adr_bad/README.md" --today 2026-11-27
t 'adr_index: not a folder exits 2' 2 'is not a directory' "$AI" "$FX/ar/nope"

# ---- Quality attributes and trade-offs
SBU="$AR/non-functional-requirements-definer/scripts/slo_budget.py"
t 'slo_budget: downtime for 99.95' 0 'Downtime allowed   21.6 min per period, 43.2 s/day, 5.0 min/week, 4.38 h/year' "$SBU" --slo 99.95
t 'slo_budget: burn-rate page threshold' 0 'page   burn >=  14.4 (error rate >= 0.720%)' "$SBU" --slo 99.95
t 'slo_budget: request budget' 0 'Bad requests       120,000 of 120,000,000 per period' "$SBU" --slo 99.9 --period 28d --requests 120M
t 'slo_budget: composite below SLO' 1 'SB001 [warning] dependencies allow at most 99.8401% < SLO 99.95%' "$SBU" --slo 99.95 --part lb=99.99 --part api=99.95x3 --part db=99.95 --part psp=99.9
t 'slo_budget: budget exhausted' 1 'SB002 [warning] 130% of the error budget spent' "$SBU" --slo 99.9 --bad 52000 --total 40M --elapsed 12d
t 'slo_budget: burn projection' 1 'SB003 [warning] burn rate 1.25: budget runs out in 12.00 d, before the period ends in 18.00 d' "$SBU" --slo 99.9 --bad 20000 --total 40M --elapsed 12d
t 'slo_budget: four nines note' 0 'SB004 [info] 99.99% allows 4.3 min per 30 days' "$SBU" --slo 99.99
t 'slo_budget: bad part exits 2' 2 'expected NAME=AVAILABILITY' "$SBU" --slo 99.9 --part api
WMX="$AR/architecture-tradeoff-analyzer/scripts/weighted_matrix.py"
t 'weighted_matrix: ranking' 0 'Ranking: PostgreSQL (73/85) > MongoDB (63/85) > DynamoDB (51/85)' "$WMX" "$FX/ar/db_choice.csv"
t 'weighted_matrix: weight flip' 0 'Write scalability             weight 3 -> 13.00 lets MongoDB tie' "$WMX" "$FX/ar/db_choice.csv"
t 'weighted_matrix: knock-out' 0 "WM004 [info] SQS eliminated: scores 1 on knock-out 'Ordering guarantees' (needs >= 2)" "$WMX" "$FX/ar/queue_choice.csv"
t 'weighted_matrix: non-discriminating criterion' 0 "WM003 [info] 'Team experience' scores every remaining option 3" "$WMX" "$FX/ar/queue_choice.csv"
t 'weighted_matrix: close call' 1 'WM001 [warning] Option A leads Option B by 2.2% of the maximum score' "$WMX" "$FX/ar/close_call.csv"
t 'weighted_matrix: fragile ranking' 1 "WM002 [warning] Option B ties if 'Speed' weight moves from 4 to 3.00 (-25%)" "$WMX" "$FX/ar/close_call.csv"
t 'weighted_matrix: bad file exits 2' 2 'error:' "$WMX" "$FX/ar/nope.csv"
TCO="$AR/build-vs-buy-evaluator/scripts/tco_compare.py"
t 'tco_compare: yearly costs and NPV' 0 'buy         80,000      84,000      96,300     111,628     130,926     305,452       808,306       633,074' "$TCO" --years 5 --discount 8% --option "build: upfront=600k annual=180k escalator=4% delay=9" --option "buy: upfront=80k annual=60k per-unit=12 units=2000 unit-growth=25% escalator=7% exit=150k" --value-per-month 40k
t 'tco_compare: cost of delay included' 0 'build      600,000     540,000     187,200' "$TCO" --years 5 --discount 8% --option "build: upfront=600k annual=180k escalator=4% delay=9" --option "buy: upfront=80k annual=60k per-unit=12 units=2000 unit-growth=25% escalator=7% exit=150k" --value-per-month 40k
t 'tco_compare: usage growth note' 0 'TC004 [info] buy: usage cost grows 3.2x by year 5' "$TCO" --years 5 --discount 8% --option "build: upfront=600k annual=180k escalator=4% delay=9" --option "buy: upfront=80k annual=60k per-unit=12 units=2000 unit-growth=25% escalator=7% exit=150k" --value-per-month 40k
t 'tco_compare: close call' 1 'TC001 [warning] buy is only 7.3% cheaper than build' "$TCO" --option "build: upfront=300k annual=30k" --option "buy: annual=98k"
t 'tco_compare: fragile winner' 1 "TC002 [warning] build ties if buy's annual cost is 7% higher" "$TCO" --option "build: upfront=300k annual=30k" --option "buy: annual=98k"
t 'tco_compare: maintenance missing' 1 'TC003 [info] build: annual cost 30,000 is under 15% of upfront 300,000' "$TCO" --option "build: upfront=300k annual=30k" --option "buy: annual=98k"
t 'tco_compare: one option exits 2' 2 'at least two --option' "$TCO" --option "build: upfront=1k"
t 'tco_compare: unknown key exits 2' 2 'unknown key' "$TCO" --option "build: cost=1k" --option "buy: annual=1k"

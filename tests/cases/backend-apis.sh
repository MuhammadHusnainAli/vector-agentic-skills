# Backend and API skill script cases. Syntax: see tests/run_tests.sh.

# ---- REST API design
CP="$BE/rest-api-endpoint-designer/scripts/capacity_plan.py"
t 'capacity_plan: 1M rps cells and instances' 1 'Instances                    39 per cell, 117 per region, 351 total' \
  "$CP" --rps 1000000 --instance-rps 4000 --p50-ms 8 --p99-ms 45 --regions 3 --survive-region-loss
t 'capacity_plan: CDN offload' 1 'Served at the edge (CDN)     456.00k req/s (45.6%)' \
  "$CP" --rps 1000000 --instance-rps 4000 --regions 3 --survive-region-loss
t 'capacity_plan: Little law in flight' 1 '4.35k at mean latency, 24.48k at p99' \
  "$CP" --rps 1000000 --instance-rps 4000 --p50-ms 8 --p99-ms 45 --regions 3 --survive-region-loss
t 'capacity_plan: write shard warning' 1 'PLAN002 [warn] 50.00k DB writes/s exceeds one primary' \
  "$CP" --rps 1000000 --instance-rps 4000 --regions 3
t 'capacity_plan: no headroom warning' 1 'PLAN001 [warn] target utilisation 85%' \
  "$CP" --rps 100000 --instance-rps 4000 --target-util 0.85
t 'capacity_plan: small clean plan' 0 'Per-instance capacity        2.00k req/s' \
  "$CP" --rps 20000 --cpu-ms 2 --cores 4 --write-ratio 0.02
t 'capacity_plan: missing throughput source exits 2' 2 'one of the arguments --instance-rps --cpu-ms is required' "$CP" --rps 1000
OL="$BE/openapi-spec-writer/scripts/openapi_lint.py"
t 'openapi_lint: clean spec' 0 '0 error(s), 0 warning(s), 0 info' "$OL" "$FX/be/openapi_good.json"
t 'openapi_lint: yaml spec' 0 '0 error(s), 0 warning(s), 0 info' "$OL" "$FX/be/openapi_good.yaml"
t 'openapi_lint: duplicate operationId' 1 "OA003 [error] GET /users/{id}: operationId 'createUser' already used by POST /users" "$OL" "$FX/be/openapi_bad.json"
t 'openapi_lint: unresolved ref' 1 'OA004 [error] #/components/schemas/Missing: unresolved $ref' "$OL" "$FX/be/openapi_bad.json"
t 'openapi_lint: path param mismatch' 1 'OA005 [error] GET /users/{id}: path parameter(s) not declared: id' "$OL" "$FX/be/openapi_bad.json"
t 'openapi_lint: unbounded list' 1 "OA008 [warn] GET /users: unbounded list 'body'" "$OL" "$FX/be/openapi_bad.json"
t 'openapi_lint: unbounded input' 1 'OA009 [warn] POST /users: unbounded input: name, tags' "$OL" "$FX/be/openapi_bad.json"
t 'openapi_lint: idempotency key' 1 'OA011 [warn] POST /users: no Idempotency-Key header' "$OL" "$FX/be/openapi_bad.json"
t 'openapi_lint: missing file exits 2' 2 'error:' "$OL" "$FX/be/nope.json"
OD="$BE/rest-api-versioning-strategist/scripts/openapi_diff.py"
t 'openapi_diff: removed operation' 1 'BC001 [error] GET /orders/{orderId}: operation removed' "$OD" "$FX/be/openapi_good.json" "$FX/be/openapi_v2_breaking.json"
t 'openapi_diff: removed response property in list' 1 'BC003 [error] GET /orders 200.data[].status: response property removed' "$OD" "$FX/be/openapi_good.json" "$FX/be/openapi_v2_breaking.json"
t 'openapi_diff: type change' 1 'BC004 [error] POST /orders body.quantity: type changed integer -> string' "$OD" "$FX/be/openapi_good.json" "$FX/be/openapi_v2_breaking.json"
t 'openapi_diff: tightened constraint' 1 'BC008 [error] POST /orders body.sku: maxLength tightened 40 -> 20' "$OD" "$FX/be/openapi_good.json" "$FX/be/openapi_v2_breaking.json"
t 'openapi_diff: renamed operationId' 1 'BC009 [error] POST /orders: operationId createOrder -> placeOrder' "$OD" "$FX/be/openapi_good.json" "$FX/be/openapi_v2_breaking.json"
t 'openapi_diff: summary' 1 '8 breaking, 0 potentially breaking, 3 non-breaking change(s)' "$OD" "$FX/be/openapi_good.json" "$FX/be/openapi_v2_breaking.json"
t 'openapi_diff: compatible changes pass' 0 '0 breaking, 0 potentially breaking, 4 non-breaking change(s)' "$OD" "$FX/be/openapi_good.json" "$FX/be/openapi_v2_safe.json"
t 'openapi_diff: missing file exits 2' 2 'error:' "$OD" "$FX/be/openapi_good.json" "$FX/be/nope.json"
NL="$BE/rest-api-naming-reviewer/scripts/path_naming_lint.py"
t 'path_naming_lint: verb in path' 1 "NM001 [warn] /v1/createUser: verb 'create' in segment 'createUser'" "$NL" "$FX/be/routes_bad.txt"
t 'path_naming_lint: singular collection' 1 "NM004 [warn] /v1/user/{id}: singular collection 'user'" "$NL" "$FX/be/routes_bad.txt"
t 'path_naming_lint: parameter names differ' 1 "NM007 [warn] /orders/{...}: same resource uses parameter names ['id', 'orderId', 'order_id']" "$NL" "$FX/be/routes_bad.txt"
t 'path_naming_lint: deep nesting' 1 'NM006 [warn] /v1/users/{userId}/orders/{orderId}/items/{itemId}/notes: 3 nested resource levels' "$NL" "$FX/be/routes_bad.txt"
t 'path_naming_lint: mixed version prefixes' 1 "NM009 [warn] versions: version prefixes differ: ['api/vN', 'vN']" "$NL" "$FX/be/routes_bad.txt"
t 'path_naming_lint: action suffix and kebab pass' 0 '6 paths, dominant segment style kebab-case: 0 warning(s)' "$NL" "$FX/be/routes_good.txt"
t 'path_naming_lint: openapi input' 0 '2 paths' "$NL" "$FX/be/openapi_good.json"
t 'path_naming_lint: missing file exits 2' 2 'error:' "$NL" "$FX/be/nope.txt"

# ---- GraphQL and gRPC
GL="$BE/graphql-schema-designer/scripts/graphql_schema_lint.py"
t 'graphql_schema_lint: unbounded list' 1 'GQ001 [warn] Query.users: unbounded list [User]' "$GL" "$FX/be/schema_bad.graphql"
t 'graphql_schema_lint: mutation input and payload' 1 'GQ003 [warn] Mutation.createOrder: mutations should take one argument: input: XInput!' "$GL" "$FX/be/schema_bad.graphql"
t 'graphql_schema_lint: id typed string' 1 'GQ004 [warn] User.id: identifier typed String; use ID' "$GL" "$FX/be/schema_bad.graphql"
t 'graphql_schema_lint: enum value casing' 1 'GQ005 [warn] orderStatus.pending: enum values should be UPPER_SNAKE_CASE' "$GL" "$FX/be/schema_bad.graphql"
t 'graphql_schema_lint: rpc-style query' 1 'GQ006 [warn] Query.getUser: RPC-style name' "$GL" "$FX/be/schema_bad.graphql"
t 'graphql_schema_lint: relay schema passes' 0 '13 type(s): 0 warning(s), 0 info' "$GL" "$FX/be/schema_good.graphql"
t 'graphql_schema_lint: missing file exits 2' 2 'error:' "$GL" "$FX/be/nope.graphql"
PLT="$BE/grpc-protobuf-definition-writer/scripts/proto_lint.py"
t 'proto_lint: idiomatic proto passes' 0 '0 error(s), 0 warning(s), 0 info' "$PLT" "$FX/be/orders_good.proto"
t 'proto_lint: duplicate field number' 1 'PL001 [error] orders_bad.proto:14: Order.status reuses field number 2 (also totalAmount)' "$PLT" "$FX/be/orders_bad.proto"
t 'proto_lint: reserved range' 1 'Order.trace uses number 19001 in the reserved 19000-19999 range' "$PLT" "$FX/be/orders_bad.proto"
t 'proto_lint: enum zero value' 1 'PL002 [error] orders_bad.proto:20: enum Status must start with a zero value' "$PLT" "$FX/be/orders_bad.proto"
t 'proto_lint: dedicated request message' 1 'getOrder request is OrderId; use GetOrderRequest' "$PLT" "$FX/be/orders_bad.proto"
t 'proto_lint: list pagination' 1 'PL008 [warn] orders_bad.proto:4: ListOrders needs page_size + page_token' "$PLT" "$FX/be/orders_bad.proto"
t 'proto_lint: missing file exits 2' 2 'error:' "$PLT" "$FX/be/nope.proto"
PD2="$BE/protobuf-schema-evolution-checker/scripts/proto_diff.py"
t 'proto_diff: unreserved removal' 1 'PE001 [error] Order.total_minor (3): removed without' "$PD2" "$FX/be/orders_good.proto" "$FX/be/orders_v2_breaking.proto"
t 'proto_diff: incompatible type' 1 'PE003 [error] Order.currency_code (4): type string -> int64' "$PD2" "$FX/be/orders_good.proto" "$FX/be/orders_v2_breaking.proto"
t 'proto_diff: oneof move' 1 'PE005 [error] Order.card_id (7): oneof membership changed (payment -> none)' "$PD2" "$FX/be/orders_good.proto" "$FX/be/orders_v2_breaking.proto"
t 'proto_diff: rename is risky' 1 'PW001 [warn] Order.id (1): renamed to order_id' "$PD2" "$FX/be/orders_good.proto" "$FX/be/orders_v2_breaking.proto"
t 'proto_diff: rpc signature' 1 'PE008 [error] OrderService.GetOrder: request/response changed' "$PD2" "$FX/be/orders_good.proto" "$FX/be/orders_v2_breaking.proto"
t 'proto_diff: summary' 1 '6 breaking, 1 risky, 2 safe change(s)' "$PD2" "$FX/be/orders_good.proto" "$FX/be/orders_v2_breaking.proto"
t 'proto_diff: reserved removal and additions are safe' 0 'PI002 [info] Order.total_minor (3): removed and reserved' "$PD2" "$FX/be/orders_good.proto" "$FX/be/orders_v2_safe.proto"
t 'proto_diff: missing file exits 2' 2 'error:' "$PD2" "$FX/be/orders_good.proto" "$FX/be/nope.proto"

# ---- Authentication and authorization
JI="$BE/jwt-auth-flow-implementer/scripts/jwt_inspect.py"
t 'jwt_inspect: valid hmac token' 0 'size: 251 bytes; signature: verified' "$JI" "$FX/be/jwt_good.txt" --secret s3cret-key-0123456789 --audience orders-api --now 1767226000
t 'jwt_inspect: wrong secret' 1 'JW004 [error] HS256 signature does not verify' "$JI" "$FX/be/jwt_good.txt" --secret wrong --now 1767226000
t 'jwt_inspect: expired token' 1 'JW003 [error] expired at 2026-01-01 00:15:00 UTC' "$JI" "$FX/be/jwt_good.txt" --now 1767300000
t 'jwt_inspect: alg none' 1 "JW001 [error] alg is 'none'" "$JI" "$FX/be/jwt_bad.txt" --now 1767226000
t 'jwt_inspect: sensitive claim' 1 "JW009 [warn] claim 'password' looks sensitive" "$JI" "$FX/be/jwt_bad.txt" --now 1767226000
t 'jwt_inspect: long lifetime and size' 1 'JW011 [warn] token is 3035 bytes' "$JI" "$FX/be/jwt_long.txt" --now 1767226000
t 'jwt_inspect: missing kid' 1 'JW008 [warn] asymmetric alg without kid' "$JI" "$FX/be/jwt_long.txt" --now 1767226000
t 'jwt_inspect: not a jwt exits 2' 2 'not a JWT' "$JI" abc.def
CA="$BE/session-cookie-security-configurator/scripts/cookie_audit.py"
t 'cookie_audit: missing HttpOnly' 1 'CA001 [error] sessionid: session cookie without HttpOnly' "$CA" "$FX/be/cookies_bad.txt"
t 'cookie_audit: SameSite None without Secure' 1 'CA003 [error] auth_token: SameSite=None requires Secure' "$CA" "$FX/be/cookies_bad.txt"
t 'cookie_audit: host prefix rules' 1 'CA004 [error] __Host-csrf: __Host- cookies need Secure, Path=/ and no Domain' "$CA" "$FX/be/cookies_bad.txt"
t 'cookie_audit: long-lived session' 1 'CA008 [warn] sessionid: lives 365 days' "$CA" "$FX/be/cookies_bad.txt"
t 'cookie_audit: email in readable cookie' 1 'CA009 [warn] prefs: readable by scripts and holds a token or email address' "$CA" "$FX/be/cookies_bad.txt"
t 'cookie_audit: secure cookies pass' 0 '2 cookie(s): 0 error(s), 0 warning(s), 0 info' "$CA" "$FX/be/cookies_good.txt"
STDIN=$'Content-Type: text/html\n' t 'cookie_audit: no cookies exits 2' 2 'no Set-Cookie headers found' "$CA" -

# ---- Messaging and async processing
KZ="$BE/kafka-producer-consumer-writer/scripts/kafka_sizing.py"
t 'kafka_sizing: partitions from consumers and growth' 0 'Partitions             102 (consumers need 50, throughput needs 25' \
  "$KZ" --msgs-per-sec 1000000 --msg-bytes 500 --consumer-rate 20000 --consumer-groups 4 --retention-hours 72
t 'kafka_sizing: storage with replication' 0 'Storage                194.4 TB (72 h retention x RF 3)' \
  "$KZ" --msgs-per-sec 1000000 --msg-bytes 500 --consumer-rate 20000 --consumer-groups 4 --retention-hours 72
t 'kafka_sizing: brokers from disk' 0 'Brokers                25 (12 partition replicas each)' \
  "$KZ" --msgs-per-sec 1000000 --msg-bytes 500 --consumer-rate 20000 --consumer-groups 4 --retention-hours 72
t 'kafka_sizing: large messages' 1 'KS002 [warn] 2,000,000-byte messages exceed the 1 MB default' \
  "$KZ" --msgs-per-sec 50000 --msg-bytes 2000000 --consumer-rate 100 --replication 2 --partition-mbps 1000 --growth 1
t 'kafka_sizing: slow catch-up' 1 'KS005 [warn] catching up after a 30 min outage takes 3,750 min' \
  "$KZ" --msgs-per-sec 50000 --msg-bytes 2000000 --consumer-rate 100 --replication 2 --partition-mbps 1000 --growth 1
t 'kafka_sizing: bad rate exits 2' 2 'must be > 0' "$KZ" --msgs-per-sec 0 --msg-bytes 1 --consumer-rate 1
CL="$BE/celery-task-writer/scripts/celery_lint.py"
t 'celery_lint: enqueue before commit' 1 'CL001 [high] tests/fixtures/be/celery/tasks_bad.py:30: .delay() inside a transaction' "$CL" "$FX/be/celery/tasks_bad.py"
t 'celery_lint: result get inside task' 1 "CL002 [high] tests/fixtures/be/celery/tasks_bad.py:18: waiting on another task's result" "$CL" "$FX/be/celery/tasks_bad.py"
t 'celery_lint: infinite retries' 1 'CL003 [high] tests/fixtures/be/celery/tasks_bad.py:8: task charge_order: max_retries=None' "$CL" "$FX/be/celery/tasks_bad.py"
t 'celery_lint: object argument' 1 "CL007 [medium] tests/fixtures/be/celery/tasks_bad.py:8: task charge_order: parameter 'order: Order'" "$CL" "$FX/be/celery/tasks_bad.py"
t 'celery_lint: sleep in task' 1 'CL008 [medium] tests/fixtures/be/celery/tasks_bad.py:17: time.sleep()' "$CL" "$FX/be/celery/tasks_bad.py"
t 'celery_lint: reliable task passes' 0 '1 file(s): 0 high, 0 medium, 0 info' "$CL" "$FX/be/celery/tasks_good.py"
STDIN='def broken(:' t 'celery_lint: syntax error exits 2' 2 'error:' "$CL" /dev/stdin

# ---- Caching and data access
CS="$BE/redis-cache-strategy-designer/scripts/cache_sizing.py"
t 'cache_sizing: zipf hit rate' 1 'Estimated hit rate    87.4%' "$CS" --items 50000000 --cache-items 5000000 --reads 800000 --value-bytes 1200
t 'cache_sizing: hottest key load' 1 'Hottest key           43,705 reads/s' "$CS" --items 50000000 --cache-items 5000000 --reads 800000 --value-bytes 1200
t 'cache_sizing: stampede warning' 1 'RC002 [warn] 874 concurrent misses' "$CS" --items 50000000 --cache-items 5000000 --reads 800000 --value-bytes 1200
t 'cache_sizing: capacity from memory' 1 'Cached items          1,579,779 (79.0% of items)' "$CS" --items 2000000 --cache-gb 4 --reads 50000 --zipf 0.9 --value-bytes 2000
t 'cache_sizing: healthy small cache' 0 'Estimated hit rate    97.0%' "$CS" --items 2000000 --cache-gb 4 --reads 50000 --zipf 0.9 --value-bytes 2000 --stampede-limit 50
t 'cache_sizing: missing size exits 2' 2 'one of the arguments --cache-items --cache-gb is required' "$CS" --items 10 --reads 10
PZ="$BE/database-connection-pool-tuner/scripts/pool_size.py"
t 'pool_size: recommended pool via Erlang C' 1 'Pool per instance              19 (smallest with wait probability <= 5%)' \
  "$PZ" --rps 2000 --instances 20 --max-instances 40 --queries-per-request 3 --query-ms 2 --db-max-connections 500 --db-cores 32
t 'pool_size: total over database limit' 1 'PS001 [warn] 760 connections at 40 instances exceed 480 allowed' \
  "$PZ" --rps 2000 --instances 20 --max-instances 40 --queries-per-request 3 --query-ms 2 --db-max-connections 500 --db-cores 32
t 'pool_size: database parallelism' 1 'PS002 [warn] 240 busy connections fleet-wide vs ~64' \
  "$PZ" --rps 2000 --instances 20 --max-instances 40 --queries-per-request 3 --query-ms 2 --db-max-connections 500 --db-cores 32
t 'pool_size: undersized pool waits' 1 'PS005 [warn] pool 3: 70% of requests wait for a connection (mean 7.0 ms)' "$PZ" --rps 500 --instances 10 --query-ms 5 --pool 3
t 'pool_size: small healthy service' 0 'Pool per instance              3 (smallest with wait probability <= 5%)' "$PZ" --rps 100 --instances 4 --query-ms 2 --queries-per-request 2
t 'pool_size: bad instances exits 2' 2 'error:' "$PZ" --rps 100 --instances 4 --max-instances 2 --query-ms 2

# ---- API integration
RS2="$BE/retry-backoff-policy-designer/scripts/retry_sim.py"
t 'retry_sim: full jitter within deadline' 0 'Time to give up                    p50 4,347 ms, p99 4,620 ms' "$RS2" --strategy full --base-ms 100 --cap-ms 5000 --attempts 4 --deadline-ms 10000
t 'retry_sim: layer amplification' 1 'RB001 [warn] 45.0x requests reach the bottom layer' "$RS2" --strategy exponential --attempts 5 --layers 3,3 --failure-rate 1 --deadline-ms 3000
t 'retry_sim: deadline overrun' 1 'RB002 [warn] p99 time to exhaust retries 6,500 ms exceeds the 3,000 ms deadline' "$RS2" --strategy exponential --attempts 5 --layers 3,3 --deadline-ms 3000
t 'retry_sim: no jitter' 1 "RB003 [warn] 'exponential' has no jitter" "$RS2" --strategy exponential --attempts 3
t 'retry_sim: retry budget caps load' 0 'With retry budget                  at most 1.33x across 3 layer(s)' "$RS2" --strategy full --attempts 3 --layers 3,3 --budget 0.1
t 'retry_sim: partial failure rate' 0 'Requests per call during failures  1.11 at this layer' "$RS2" --strategy full --attempts 3 --failure-rate 0.1
t 'retry_sim: bad layers exits 2' 2 '--layers must be comma-separated integers' "$RS2" --layers a
VS="$BE/webhook-signature-verifier-writer/scripts/verify_signature.py"
t 'verify_signature: github documented example' 0 'VALID: github signature matches (13 body bytes)' "$VS" --provider github --secret "It's a Secret to Everybody" --body "$FX/be/github_body.txt" --signature sha256=757107ea0eb2509fc211221cce984b8a37570b6d7586c22c46f4379c8b043e17
t 'verify_signature: standard webhooks test vector' 0 'v1,g0hM9SsE+OTPJTGt/tmIKtSyZlE3uFJELVlNIOLJ1OE=' "$VS" --provider standard --secret whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw --body "$FX/be/standard_body.json" --id msg_p5jXN8AQM9LWM0D4loKWxJek --timestamp 1614265330 --sign
t 'verify_signature: standard multiple signatures' 0 'VALID: standard signature matches' "$VS" --provider standard --secret whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw --body "$FX/be/standard_body.json" --id msg_p5jXN8AQM9LWM0D4loKWxJek --timestamp 1614265330 --signature "v1,bogus v1,g0hM9SsE+OTPJTGt/tmIKtSyZlE3uFJELVlNIOLJ1OE=" --now 1614265400
t 'verify_signature: stripe valid' 0 'VALID: stripe signature matches (48 body bytes)' "$VS" --provider stripe --secret whsec_test --body "$FX/be/webhook_body.json" --signature "t=1767225600,v1=028d1818a78fedd06f1cf54d58ac42470586bc50e288dfb711f267044630ac00" --now 1767225630
t 'verify_signature: re-serialised body fails' 1 'INVALID: no stripe signature matches' "$VS" --provider stripe --secret whsec_test --body "$FX/be/webhook_body_reserialised.json" --signature "t=1767225600,v1=028d1818a78fedd06f1cf54d58ac42470586bc50e288dfb711f267044630ac00" --now 1767225630
t 'verify_signature: replay window' 1 'INVALID: timestamp is 4400 s old' "$VS" --provider stripe --secret whsec_test --body "$FX/be/webhook_body.json" --signature "t=1767225600,v1=028d1818a78fedd06f1cf54d58ac42470586bc50e288dfb711f267044630ac00" --now 1767230000
t 'verify_signature: standard needs id' 2 '--id is required' "$VS" --provider standard --secret whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw --body "$FX/be/standard_body.json" --sign

# ---- Realtime and streaming
WC="$BE/websocket-server-builder/scripts/ws_capacity.py"
t 'ws_capacity: nodes limited by delivery rate' 1 'Nodes                13 incl. 1 spare (limited by delivery rate); 153,846 connections each' "$WC" --connections 2000000 --msgs-per-conn-min 2 --fanout 50 --msg-bytes 300
t 'ws_capacity: deliveries and bandwidth' 1 'Outbound deliveries  3,333,333/s (8.00 Gbit/s)' "$WC" --connections 2000000 --msgs-per-conn-min 2 --fanout 50 --msg-bytes 300
t 'ws_capacity: redeploy storm' 1 'WC002 [warn] full reconnect needs 5,128 handshakes/s per node' "$WC" --connections 2000000 --msgs-per-conn-min 2 --fanout 50 --msg-bytes 300
t 'ws_capacity: huge fan-out' 1 'WC004 [warn] fan-out 5,000 per message' "$WC" --connections 500000 --msgs-per-conn-min 1 --fanout 5000
t 'ws_capacity: small fleet' 0 'Nodes                2 incl. 1 spare (limited by connections per node)' "$WC" --connections 10000 --msgs-per-conn-min 6 --fanout 3
t 'ws_capacity: bad connections exits 2' 2 'must be > 0' "$WC" --connections 0

# ---- Serverless backends
AL="$BE/step-functions-workflow-designer/scripts/asl_lint.py"
t 'asl_lint: good workflow is clean' 0 '0 errors, 0 warnings, 0 info' "$AL" "$FX/be/sfn_good.json"
t 'asl_lint: broken transition in Map processor' 1 "AS002 [error] Fanout > ItemProcessor > Notify: Next -> 'Missing' does not exist" "$AL" "$FX/be/sfn_bad.json"
t 'asl_lint: missing Next/End' 1 'AS003 [error] Approve: Task state needs exactly one of Next or End' "$AL" "$FX/be/sfn_bad.json"
t 'asl_lint: States.ALL placement' 1 'AS004 [error] Charge: Retry[0]: States.ALL must be the only error' "$AL" "$FX/be/sfn_bad.json"
t 'asl_lint: unreachable state' 1 'AS005 [warning] Orphan: unreachable from StartAt' "$AL" "$FX/be/sfn_bad.json"
t 'asl_lint: callback without timeout' 1 'AS008 [warning] Approve: waits for a callback' "$AL" "$FX/be/sfn_bad.json"
t 'asl_lint: unbounded map' 1 'AS009 [warning] Fanout: Map without MaxConcurrency' "$AL" "$FX/be/sfn_bad.json"
t 'asl_lint: choice without default' 1 'AS010 [warning] Route: Choice has no Default' "$AL" "$FX/be/sfn_bad.json"
t 'asl_lint: totals' 1 '3 errors, 7 warnings, 1 info' "$AL" "$FX/be/sfn_bad.json"
t 'asl_lint: non-object exits 2' 2 'definition must be an object' "$AL" "$FX/be/sfn_not_object.json"

# ---- File uploads, multi-tenancy, health checks, OpenTelemetry
UP="$BE/file-upload-api-designer/scripts/upload_part_plan.py"
t 'upload_part_plan: s3 default plan' 0 'Parts               1,536 of max 10,000 (last 8 MiB)' "$UP" --size 12GiB --provider s3
t 'upload_part_plan: azure block plan' 0 'Blocks              32,768 of max 50,000 (last 64 MiB)' "$UP" --size 2TiB --provider azure-blob --bandwidth-mbps 1000 --parallel 8
t 'upload_part_plan: too many parts' 1 'UPL003 [high] 19,200 parts needed but s3 allows 10,000; use parts of at least 61.44 MiB' "$UP" --size 600GiB --provider s3 --part-size 32MiB
t 'upload_part_plan: object over s3 maximum' 1 'UPL001 [high] 60 TiB exceeds the s3 maximum object size 48.83 TiB' "$UP" --size 60TiB --provider s3
t 'upload_part_plan: part below minimum' 1 'UPL002 [high] part size 1 MiB below the s3 minimum 5 MiB' "$UP" --size 20MiB --provider s3 --part-size 1MiB
t 'upload_part_plan: gcs chunk alignment' 1 'UPL005 [medium] GCS resumable chunks must be multiples of 256 KiB' "$UP" --size 1GiB --provider gcs --part-size 10000KiB
t 'upload_part_plan: small file single put' 0 'UPL006 [low] 50 MiB fits a single PUT/Put Blob' "$UP" --size 50MiB --provider s3
t 'upload_part_plan: json output' 0 '"part_size": "8 MiB"' "$UP" --size 12GiB --provider s3 --json
t 'upload_part_plan: bad size exits 2' 2 "invalid size '12XB'" "$UP" --size 12XB --provider s3
TA="$BE/multi-tenant-api-designer/scripts/tenant_query_audit.py"
TB="$FX/be/ops/tenant_bad"
t 'tenant_query_audit: missing tenant predicate' 1 'MTA001 [high] tests/fixtures/be/ops/tenant_bad/repo.py:5: query on orders has no tenant_id predicate' "$TA" "$TB" --config "$FX/be/ops/tenant_tables.txt"
t 'tenant_query_audit: delete without where' 1 'MTA002 [high] tests/fixtures/be/ops/tenant_bad/repo.py:13: DELETE on invoices with no WHERE clause' "$TA" "$TB" --config "$FX/be/ops/tenant_tables.txt"
t 'tenant_query_audit: insert without tenant column' 1 'MTA003 [medium] tests/fixtures/be/ops/tenant_bad/repo.py:17: INSERT into orders without tenant_id' "$TA" "$TB" --config "$FX/be/ops/tenant_tables.txt"
t 'tenant_query_audit: f-string tenant id' 1 'MTA004 [high] tests/fixtures/be/ops/tenant_bad/repo.py:9: tenant value interpolated into SQL text (tenant_id)' "$TA" "$TB" --config "$FX/be/ops/tenant_tables.txt"
t 'tenant_query_audit: template literal tenant id' 1 'MTA004 [high] tests/fixtures/be/ops/tenant_bad/orders.ts:2: tenant value interpolated into SQL text (tenantId)' "$TA" "$TB" --config "$FX/be/ops/tenant_tables.txt"
t 'tenant_query_audit: rls backstop downgrades' 1 'MTA001 [low] tests/fixtures/be/ops/tenant_bad/repo.py:21: query on customers has no tenant_id predicate; relies on row-level security' "$TA" "$TB" --config "$FX/be/ops/tenant_tables.txt"
t 'tenant_query_audit: no rls' 1 'MTA005 [medium] tests/fixtures/be/ops/tenant_bad/schema.sql:1: tenant table orders has no ENABLE ROW LEVEL SECURITY' "$TA" "$TB" --config "$FX/be/ops/tenant_tables.txt"
t 'tenant_query_audit: rls without policy' 1 'MTA006 [medium] tests/fixtures/be/ops/tenant_bad/schema.sql:15: RLS enabled on customers but no CREATE POLICY' "$TA" "$TB" --config "$FX/be/ops/tenant_tables.txt"
t 'tenant_query_audit: table without tenant column' 1 'MTA008 [high] tests/fixtures/be/ops/tenant_bad/schema.sql:9: CREATE TABLE invoices has no tenant_id column' "$TA" "$TB" --config "$FX/be/ops/tenant_tables.txt"
t 'tenant_query_audit: unique without tenant' 1 'MTA009 [low] tests/fixtures/be/ops/tenant_bad/schema.sql:1: UNIQUE (number) on orders does not include tenant_id' "$TA" "$TB" --config "$FX/be/ops/tenant_tables.txt"
t 'tenant_query_audit: totals' 1 '14 finding(s): 6 high, 4 medium, 4 low' "$TA" "$TB" --config "$FX/be/ops/tenant_tables.txt"
t 'tenant_query_audit: clean code' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$TA" "$FX/be/ops/tenant_good" --tenant-tables orders
t 'tenant_query_audit: no tables exits 2' 2 'give --tenant-tables or --config' "$TA" "$FX/be/ops/tenant_good"
t 'tenant_query_audit: missing path exits 2' 2 'no such file or directory' "$TA" "$FX/be/ops/nope" --tenant-tables orders
PL="$BE/health-check-endpoint-designer/scripts/probe_config_lint.py"
t 'probe_config_lint: no readiness probe' 1 'HCK001 [high] tests/fixtures/be/ops/k8s_probes_bad.yaml:21: container api: no readiness probe' "$PL" "$FX/be/ops/k8s_probes_bad.yaml"
t 'probe_config_lint: dependency in liveness' 1 'HCK002 [high] tests/fixtures/be/ops/k8s_probes_bad.yaml:25: container api: liveness probe /health/db looks like a dependency check' "$PL" "$FX/be/ops/k8s_probes_bad.yaml"
t 'probe_config_lint: shared endpoint' 1 'HCK003 [medium] tests/fixtures/be/ops/k8s_probes_bad.yaml:40: container worker: liveness and readiness both use /healthz' "$PL" "$FX/be/ops/k8s_probes_bad.yaml"
t 'probe_config_lint: timeout over period' 1 'HCK004 [medium] tests/fixtures/be/ops/k8s_probes_bad.yaml:25: container api: liveness timeoutSeconds 5 >= periodSeconds 3' "$PL" "$FX/be/ops/k8s_probes_bad.yaml"
t 'probe_config_lint: hair-trigger liveness' 1 'HCK005 [medium] tests/fixtures/be/ops/k8s_probes_bad.yaml:25: container api: liveness restarts after 6s (2 x 3s)' "$PL" "$FX/be/ops/k8s_probes_bad.yaml"
t 'probe_config_lint: long delay without startup probe' 1 'HCK006 [medium] tests/fixtures/be/ops/k8s_probes_bad.yaml:25: container api: liveness initialDelaySeconds 60 without a startupProbe' "$PL" "$FX/be/ops/k8s_probes_bad.yaml"
t 'probe_config_lint: no preStop' 1 'HCK008 [low] tests/fixtures/be/ops/k8s_probes_bad.yaml:21: container api: no preStop hook' "$PL" "$FX/be/ops/k8s_probes_bad.yaml"
t 'probe_config_lint: container apps probes' 1 'HCK002 [high] tests/fixtures/be/ops/containerapp_probes.yaml:15: container api: liveness probe /health/dependencies' "$PL" "$FX/be/ops/containerapp_probes.yaml"
t 'probe_config_lint: clean deployment' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$PL" "$FX/be/ops/k8s_probes_good.yaml"
t 'probe_config_lint: unparsable yaml exits 2' 2 "cannot parse 'bad line without colon'" "$PL" "$FX/be/ops/probes_broken.yaml"
OC="$BE/opentelemetry-tracing-instrumenter/scripts/otel_collector_lint.py"
t 'otel_collector_lint: undefined receiver' 1 'OTL001 [high] tests/fixtures/be/ops/otel_bad.yaml:36: pipeline logs references undefined receiver filelog' "$OC" "$FX/be/ops/otel_bad.yaml"
t 'otel_collector_lint: undefined extension' 1 'OTL001 [high] tests/fixtures/be/ops/otel_bad.yaml:29: service.extensions references undefined extension health_check' "$OC" "$FX/be/ops/otel_bad.yaml"
t 'otel_collector_lint: no batching' 1 'OTL002 [medium] tests/fixtures/be/ops/otel_bad.yaml:36: pipeline logs has no batch processor' "$OC" "$FX/be/ops/otel_bad.yaml"
t 'otel_collector_lint: memory_limiter order' 1 'OTL003 [medium] tests/fixtures/be/ops/otel_bad.yaml:32: pipeline traces: memory_limiter is not the first processor' "$OC" "$FX/be/ops/otel_bad.yaml"
t 'otel_collector_lint: unused receiver' 1 'OTL004 [low] tests/fixtures/be/ops/otel_bad.yaml:6: receiver prometheus is defined but not used' "$OC" "$FX/be/ops/otel_bad.yaml"
t 'otel_collector_lint: removed logging exporter' 1 'OTL005 [medium] tests/fixtures/be/ops/otel_bad.yaml:36: pipeline logs uses the removed logging exporter' "$OC" "$FX/be/ops/otel_bad.yaml"
t 'otel_collector_lint: insecure tls' 1 'OTL006 [medium] tests/fixtures/be/ops/otel_bad.yaml:21: exporter otlp/tempo sends to tempo.observability.example.com:4317 with tls insecure: true' "$OC" "$FX/be/ops/otel_bad.yaml"
t 'otel_collector_lint: no sampling' 1 'OTL007 [low] tests/fixtures/be/ops/otel_bad.yaml:32: pipeline traces keeps every trace' "$OC" "$FX/be/ops/otel_bad.yaml"
t 'otel_collector_lint: unredacted pii' 1 'OTL008 [medium] tests/fixtures/be/ops/otel_bad.yaml:32: pipeline traces does not delete/hash/redact http.request.header.authorization, http.request.header.cookie' "$OC" "$FX/be/ops/otel_bad.yaml"
t 'otel_collector_lint: totals' 1 '12 finding(s): 2 high, 8 medium, 2 low' "$OC" "$FX/be/ops/otel_bad.yaml"
t 'otel_collector_lint: allow debug' 1 '11 finding(s): 2 high, 7 medium, 2 low' "$OC" "$FX/be/ops/otel_bad.yaml" --allow-debug
t 'otel_collector_lint: clean config' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$OC" "$FX/be/ops/otel_good.yaml"
t 'otel_collector_lint: non-mapping exits 2' 2 'expected a YAML mapping at the top level' "$OC" "$FX/be/ops/otel_not_map.yaml"

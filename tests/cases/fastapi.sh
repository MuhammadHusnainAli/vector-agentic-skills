# FastAPI skill script cases. Syntax: see tests/run_tests.sh.

# ---- fastapi-project-scaffolder
SP="$FA/fastapi-project-scaffolder/scripts/scaffold_project.py"
t 'scaffold_project: dry run lists layout' 0 'src/app/api/routers/items.py' "$SP" "$FX/fa/new-service" --dry-run
t 'scaffold_project: sqlmodel adds db.py' 0 'src/app/db.py' "$SP" "$FX/fa/new-service" --dry-run
t 'scaffold_project: mcp adds mcp_server.py' 0 'src/billing/mcp_server.py' "$SP" "$FX/fa/new-service" --package billing --db none --mcp --dry-run
t 'scaffold_project: json file list' 0 '"package": "app"' "$SP" "$FX/fa/new-service" --dry-run --json
t 'scaffold_project: summary line' 0 'Would write 26 files to tests/fixtures/fa/new-service (package app, db sqlmodel, mcp off)' "$SP" "$FX/fa/new-service" --dry-run
t 'scaffold_project: refuses non-empty dir' 2 'exists and is not an empty directory; refusing to overwrite' "$SP" "$FX/fa"
t 'scaffold_project: invalid package exits 2' 2 "--package 'class' is not a valid Python identifier" "$SP" "$FX/fa/new-service" --package class --dry-run

# ---- fastapi-api-designer
RA="$FA/fastapi-api-designer/scripts/route_audit.py"
t 'route_audit: clean routers' 0 '4 route(s) checked; 0 finding(s)' "$RA" "$FX/fa/routes_good.py"
t 'route_audit: missing response type' 1 'FAD001 [medium] tests/fixtures/fa/routes_bad.py:29: GET/PUT /v1/users/{userId}: no return annotation or response_model' "$RA" "$FX/fa/routes_bad.py"
t 'route_audit: multi-method handler' 1 'FAD002 [medium] tests/fixtures/fa/routes_bad.py:29: GET/PUT /v1/users/{userId}: user_endpoint() handles 2 methods' "$RA" "$FX/fa/routes_bad.py"
t 'route_audit: verb in path' 1 "FAD003 [medium] tests/fixtures/fa/routes_bad.py:24: POST /v1/createUser: verb 'create' in segment 'createUser'" "$RA" "$FX/fa/routes_bad.py"
t 'route_audit: dict body' 1 "FAD004 [medium] tests/fixtures/fa/routes_bad.py:24: POST /v1/createUser: body parameter 'payload: dict'" "$RA" "$FX/fa/routes_bad.py"
t 'route_audit: model on GET becomes body' 1 "FAD005 [medium] tests/fixtures/fa/routes_bad.py:34: GET /v1/users: parameter 'filters: Filters' becomes a request body" "$RA" "$FX/fa/routes_bad.py"
t 'route_audit: unpaginated list' 1 'FAD006 [medium] tests/fixtures/fa/routes_bad.py:34: GET /v1/users: returns list[User] without pagination parameters' "$RA" "$FX/fa/routes_bad.py"
t 'route_audit: old-style default' 1 "FAD007 [medium] tests/fixtures/fa/routes_bad.py:39: GET /v1/search: parameter 'q' uses Query() as default" "$RA" "$FX/fa/routes_bad.py"
t 'route_audit: regex keyword' 1 "FAD008 [medium] tests/fixtures/fa/routes_bad.py:39: GET /v1/search: parameter 'q' uses regex=" "$RA" "$FX/fa/routes_bad.py"
t 'route_audit: create without 201' 1 'FAD009 [low] tests/fixtures/fa/routes_bad.py:24: POST /v1/createUser: create-style POST without status_code=201' "$RA" "$FX/fa/routes_bad.py"
t 'route_audit: router without tags' 1 'FAD010 [low] tests/fixtures/fa/routes_bad.py:7: APIRouter router has no tags=' "$RA" "$FX/fa/routes_bad.py"
t 'route_audit: camelCase path param' 1 "FAD011 [low] tests/fixtures/fa/routes_bad.py:29: GET/PUT /v1/users/{userId}: path parameter 'userId' is not snake_case" "$RA" "$FX/fa/routes_bad.py"
t 'route_audit: missing operation_id' 1 'FAD012 [low] tests/fixtures/fa/routes_bad.py:39: GET /v1/search: no operation_id' "$RA" "$FX/fa/routes_bad.py"
t 'route_audit: summary' 1 '4 route(s) checked; 16 finding(s): 0 high, 9 medium, 7 low' "$RA" "$FX/fa/routes_bad.py"
t 'route_audit: min-severity filters low' 1 '9 finding(s): 0 high, 9 medium, 0 low' "$RA" "$FX/fa/routes_bad.py" --min-severity medium
t 'route_audit: json output' 1 '"code": "FAD004"' "$RA" "$FX/fa/routes_bad.py" --json
t 'route_audit: missing file exits 2' 2 'error: no such file or directory' "$RA" "$FX/fa/nope.py"
t 'route_audit: syntax error exits 2' 2 'error: cannot parse' "$RA" "$FX/fa/legacy/Dockerfile"

# ---- fastapi-dependency-injection-designer
DG="$FA/fastapi-dependency-injection-designer/scripts/dep_graph.py"
t 'dep_graph: clean graph' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$DG" "$FX/fa/deps_good.py"
t 'dep_graph: tree shows lifespan alias' 0 '- engine: get_engine() [lifespan, yield, def, via EngineDep]' "$DG" "$FX/fa/deps_good.py"
t 'dep_graph: shared limit shown once' 0 '- session: get_session() [max_concurrency=5, yield, def, via SessionDep]' "$DG" "$FX/fa/deps_good.py"
t 'dep_graph: lifespan depends on request dep' 1 "FDI001 [high] tests/fixtures/fa/deps_bad.py:14: lifespan dependency get_engine() depends on get_settings() (parameter 'settings')" "$DG" "$FX/fa/deps_bad.py"
t 'dep_graph: swallowed exception' 1 'FDI002 [high] tests/fixtures/fa/deps_bad.py:25: yield dependency get_session() swallows exceptions' "$DG" "$FX/fa/deps_bad.py"
t 'dep_graph: blocking sleep in async' 1 'FDI003 [high] tests/fixtures/fa/deps_bad.py:49: blocking time.sleep() inside async def list_orders()' "$DG" "$FX/fa/deps_bad.py"
t 'dep_graph: blocking requests in async' 1 'FDI003 [high] tests/fixtures/fa/deps_bad.py:62: blocking requests.get() inside async def rates()' "$DG" "$FX/fa/deps_bad.py"
t 'dep_graph: split concurrency limit' 1 'FDI004 [medium] tests/fixtures/fa/deps_bad.py:55: get_session() has max_concurrency in 2 separate Depends() calls (lines 46, 55)' "$DG" "$FX/fa/deps_bad.py"
t 'dep_graph: session to background task' 1 "FDI005 [medium] tests/fixtures/fa/deps_bad.py:56: create_order() passes 'session' (from a yield dependency) to a background task" "$DG" "$FX/fa/deps_bad.py"
t 'dep_graph: app.state' 1 'FDI006 [medium] tests/fixtures/fa/deps_bad.py:50: list_orders() reads request.app.state' "$DG" "$FX/fa/deps_bad.py"
t 'dep_graph: on_event' 1 'FDI007 [medium] tests/fixtures/fa/deps_bad.py:35: @on_event on startup() is deprecated' "$DG" "$FX/fa/deps_bad.py"
t 'dep_graph: Depends default' 1 'FDI008 [low] tests/fixtures/fa/deps_bad.py:47: list_orders(): Depends() as default' "$DG" "$FX/fa/deps_bad.py"
t 'dep_graph: class dependency' 1 'FDI009 [low] tests/fixtures/fa/deps_bad.py:47: Depends(Repo) builds the class from request parameters' "$DG" "$FX/fa/deps_bad.py" --no-graph
t 'dep_graph: summary' 1 '10 finding(s): 4 high, 4 medium, 2 low' "$DG" "$FX/fa/deps_bad.py" --no-graph
t 'dep_graph: json graph' 1 '"dependency": "get_engine"' "$DG" "$FX/fa/deps_bad.py" --json
t 'dep_graph: missing file exits 2' 2 'error: no such file or directory' "$DG" "$FX/fa/nope.py"

# ---- fastapi-database-integrator
PB="$FA/fastapi-database-integrator/scripts/pool_budget.py"
t 'pool_budget: over budget' 1 'POOL001 [high] peak 120 connections exceed the budget of 95 by 25' "$PB" --instances 4 --workers-per-instance 2 --pool-size 10 --max-overflow 5 --db-max-connections 100
t 'pool_budget: max safe pool' 1 'Max safe per worker          9 connections, e.g. pool_size=6, max_overflow=3' "$PB" --instances 4 --workers-per-instance 2 --pool-size 10 --max-overflow 5 --db-max-connections 100
t 'pool_budget: autoscale peak within budget' 0 'Within budget: 42/95 connections at peak' "$PB" --instances 3 --max-instances 6 --pool-size 5 --max-overflow 2 --db-max-connections 100
t 'pool_budget: max_concurrency above pool' 0 'POOL004 [low] max_concurrency=10 exceeds the pool capacity available to requests (7) per worker' "$PB" --instances 3 --max-instances 6 --pool-size 5 --max-overflow 2 --db-max-connections 100 --max-concurrency 10
t 'pool_budget: max_concurrency from current pool' 0 'max_concurrency              4 per worker (current pool capacity - 1 background)' "$PB" --instances 2 --pool-size 5 --max-overflow 0 --db-max-connections 100 --background 1
t 'pool_budget: low headroom' 0 'POOL002 [low] headroom 5 is below 20% of the budget' "$PB" --instances 3 --pool-size 20 --max-overflow 10 --db-max-connections 100 --reserved 5
t 'pool_budget: needs pooler' 1 'POOL003 [low] only 1.6 connections per worker' "$PB" --instances 30 --workers-per-instance 2 --pool-size 5 --max-overflow 0 --db-max-connections 100
t 'pool_budget: json' 1 '"peak_connections": 120' "$PB" --instances 4 --workers-per-instance 2 --pool-size 10 --max-overflow 5 --db-max-connections 100 --json
t 'pool_budget: missing required arg exits 2' 2 'the following arguments are required: --pool-size' "$PB" --instances 2 --db-max-connections 100
t 'pool_budget: reserved exceeds max exits 2' 2 'reserved + other clients already use all of max_connections' "$PB" --instances 1 --pool-size 5 --db-max-connections 10 --reserved 10
SA="$FA/fastapi-database-integrator/scripts/session_audit.py"
t 'session_audit: clean async code' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$SA" "$FX/fa/db_good.py"
t 'session_audit: module-level session' 1 'FDB001 [high] tests/fixtures/fa/db_bad.py:10: Session(engine) at module level' "$SA" "$FX/fa/db_bad.py"
t 'session_audit: sync session in async def' 1 'FDB002 [high] tests/fixtures/fa/db_bad.py:29: sync session call session.exec() inside async def list_items()' "$SA" "$FX/fa/db_bad.py"
t 'session_audit: async driver on sync engine' 1 "FDB003 [high] tests/fixtures/fa/db_bad.py:7: create_engine with async driver URL 'postgresql+asyncpg://app@db/app'" "$SA" "$FX/fa/db_bad.py"
t 'session_audit: sync url on async engine' 1 "FDB003 [high] tests/fixtures/fa/db_bad.py:8: create_async_engine with sync URL 'postgresql://app@db/app'" "$SA" "$FX/fa/db_bad.py"
t 'session_audit: engine at import time' 1 'FDB004 [medium] tests/fixtures/fa/db_bad.py:7: create_engine() at import time' "$SA" "$FX/fa/db_bad.py"
t 'session_audit: session to background task' 1 "FDB005 [medium] tests/fixtures/fa/db_bad.py:35: create_item() passes session 'session' to a background task" "$SA" "$FX/fa/db_bad.py"
t 'session_audit: expire_on_commit' 1 'FDB006 [medium] tests/fixtures/fa/db_bad.py:9: async_sessionmaker() without expire_on_commit=False' "$SA" "$FX/fa/db_bad.py"
t 'session_audit: create_all at import' 1 'FDB007 [low] tests/fixtures/fa/db_bad.py:11: metadata.create_all() at import time' "$SA" "$FX/fa/db_bad.py"
t 'session_audit: legacy query api' 1 'FDB008 [low] tests/fixtures/fa/db_bad.py:34: legacy session.query()' "$SA" "$FX/fa/db_bad.py"
t 'session_audit: summary' 1 '10 finding(s): 4 high, 4 medium, 2 low' "$SA" "$FX/fa/db_bad.py"
t 'session_audit: missing file exits 2' 2 'error: no such file or directory' "$SA" "$FX/fa/nope.py"

# ---- fastapi-code-enhancer
MZ="$FA/fastapi-code-enhancer/scripts/fastapi_modernize.py"
t 'fastapi_modernize: modern code is clean' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$MZ" "$FX/fa/routes_good.py" "$FX/fa/deps_good.py" "$FX/fa/db_good.py"
t 'fastapi_modernize: Annotated rewrite' 1 "q: Annotated[str | None, Query(min_length=2, pattern='^[a-z]+\$')] = None" "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: extra keyword rewrite' 1 "limit: Annotated[int, Query(ge=1, json_schema_extra={'custom': 'x'})] = 20" "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: regex' 1 'FCE002 [medium] tests/fixtures/fa/legacy/main.py:46: Query(regex=...)' "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: unknown keyword' 1 'FCE003 [high] tests/fixtures/fa/legacy/main.py:46: Query() unknown keyword(s): custom' "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: BaseSettings import' 1 'FCE004 [high] tests/fixtures/fa/legacy/main.py:10: from pydantic import BaseSettings' "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: orm_mode' 1 'model_config = ConfigDict(from_attributes=True)' "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: dict to model_dump' 1 'item.model_dump(exclude_unset=True)' "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: on_event' 1 'FCE006 [medium] tests/fixtures/fa/legacy/main.py:36: @on_event on startup()' "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: app.state' 1 'FCE007 [low] tests/fixtures/fa/legacy/main.py:38: app.state.client = ...' "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: python-jose' 1 'FCE008 [medium] tests/fixtures/fa/legacy/main.py:8: from jose import ...' "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: passlib' 1 'FCE009 [medium] tests/fixtures/fa/legacy/main.py:12: CryptContext(...)' "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: ORJSONResponse' 1 'FCE011 [medium] tests/fixtures/fa/legacy/main.py:33: default_response_class=ORJSONResponse' "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: jsonable_encoder response' 1 'FCE012 [low] tests/fixtures/fa/legacy/main.py:48: JSONResponse(jsonable_encoder(...))' "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: hand-framed SSE' 1 "FCE013 [medium] tests/fixtures/fa/legacy/main.py:61: StreamingResponse(media_type='text/event-stream')" "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: root_path' 1 'FCE014 [medium] tests/fixtures/fa/legacy/main.py:33: FastAPI(root_path=...) is deprecated' "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: SPA mount' 1 'FCE015 [low] tests/fixtures/fa/legacy/main.py:67: StaticFiles(html=True) mount for a frontend' "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: routes iteration' 1 'FCE017 [medium] tests/fixtures/fa/legacy/main.py:64: for ... in app.routes' "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: blocking in async' 1 'FCE018 [high] tests/fixtures/fa/legacy/main.py:53: blocking time.sleep() in async def' "$MZ" "$FX/fa/legacy/main.py"
t 'fastapi_modernize: uvicorn start command' 1 'FCE019 [medium] tests/fixtures/fa/legacy/Dockerfile:3: start command uses uvicorn main:app' "$MZ" "$FX/fa/legacy"
t 'fastapi_modernize: legacy image' 1 'FCE020 [medium] tests/fixtures/fa/legacy/Dockerfile:1: legacy base image tiangolo/uvicorn-gunicorn-fastapi:python3.10' "$MZ" "$FX/fa/legacy"
t 'fastapi_modernize: old requires-python' 1 'FCE020 [medium] tests/fixtures/fa/legacy/pyproject.toml:3: requires-python allows 3.9' "$MZ" "$FX/fa/legacy/pyproject.toml"
t 'fastapi_modernize: fastapi-slim (json)' 1 '"message": "fastapi-slim dependency"' "$MZ" "$FX/fa/legacy/pyproject.toml" --json
t 'fastapi_modernize: project summary' 1 '30 finding(s): 4 high, 21 medium, 5 low' "$MZ" "$FX/fa/legacy"
t 'fastapi_modernize: missing path exits 2' 2 'error: no such file or directory' "$MZ" "$FX/fa/nope"
OC="$FA/fastapi-code-enhancer/scripts/openapi_compare.py"
t 'openapi_compare: compatible change passes' 0 '0 breaking, 0 potentially breaking, 0 minor, 4 additive change(s)' "$OC" "$FX/fa/openapi_before.json" "$FX/fa/openapi_after_safe.json"
t 'openapi_compare: operation removed' 1 'OC001 [high] GET /orders/{order_id}: operation removed' "$OC" "$FX/fa/openapi_before.json" "$FX/fa/openapi_after_breaking.json"
t 'openapi_compare: operationId changed' 1 'OC002 [medium] POST /orders: operationId create_order -> place_order' "$OC" "$FX/fa/openapi_before.json" "$FX/fa/openapi_after_breaking.json"
t 'openapi_compare: new required header' 1 "OC003 [high] GET /orders: new required header parameter 'tenant'" "$OC" "$FX/fa/openapi_before.json" "$FX/fa/openapi_after_breaking.json"
t 'openapi_compare: parameter became required' 1 "OC003 [high] GET /orders: parameter 'limit' became required" "$OC" "$FX/fa/openapi_before.json" "$FX/fa/openapi_after_breaking.json"
t 'openapi_compare: new required body property' 1 "OC005 [high] POST /orders: request property 'warehouse' is now required" "$OC" "$FX/fa/openapi_before.json" "$FX/fa/openapi_after_breaking.json"
t 'openapi_compare: response property removed' 1 "OC006 [high] GET /orders: 200 response property 'status' removed" "$OC" "$FX/fa/openapi_before.json" "$FX/fa/openapi_after_breaking.json"
t 'openapi_compare: response type changed' 1 "OC006 [high] POST /orders: 201 response property 'quantity' type integer -> string" "$OC" "$FX/fa/openapi_before.json" "$FX/fa/openapi_after_breaking.json"
t 'openapi_compare: removed optional parameter' 1 "OC008 [low] GET /orders: query parameter 'cursor' removed" "$OC" "$FX/fa/openapi_before.json" "$FX/fa/openapi_after_breaking.json"
t 'openapi_compare: summary' 1 '8 breaking, 1 potentially breaking, 1 minor, 0 additive change(s)' "$OC" "$FX/fa/openapi_before.json" "$FX/fa/openapi_after_breaking.json"
t 'openapi_compare: additive changes pass fail-on low' 0 'OC009 [info] DELETE /orders/{order_id}: operation added' "$OC" "$FX/fa/openapi_before.json" "$FX/fa/openapi_after_safe.json" --fail-on low
t 'openapi_compare: json' 1 '"code": "OC001"' "$OC" "$FX/fa/openapi_before.json" "$FX/fa/openapi_after_breaking.json" --json
t 'openapi_compare: not json exits 2' 2 'not valid JSON' "$OC" "$FX/fa/openapi_before.json" "$FX/fa/routes_good.py"

# ---- fastapi-security-hardener
SA="$FA/fastapi-security-hardener/scripts/security_audit.py"
t 'security_audit: jwt decode without algorithms' 1 'FSH001 [high] tests/fixtures/fa/sec/app_bad.py:18: jwt.decode() without algorithms=[...]' "$SA" "$FX/fa/sec/app_bad.py"
t 'security_audit: python-jose' 1 'FSH002 [medium] tests/fixtures/fa/sec/app_bad.py:6: python-jose is unmaintained' "$SA" "$FX/fa/sec/app_bad.py"
t 'security_audit: cors star with credentials' 1 'FSH003 [high] tests/fixtures/fa/sec/app_bad.py:13: CORS allows any origin with credentials' "$SA" "$FX/fa/sec/app_bad.py"
t 'security_audit: hardcoded secret' 1 "FSH004 [high] tests/fixtures/fa/sec/app_bad.py:9: hardcoded secret in 'SECRET_KEY'" "$SA" "$FX/fa/sec/app_bad.py"
t 'security_audit: sha256 password' 1 'FSH005 [medium] tests/fixtures/fa/sec/app_bad.py:27: hashlib.sha256() on a password' "$SA" "$FX/fa/sec/app_bad.py"
t 'security_audit: timing-unsafe compare' 1 "FSH006 [high] tests/fixtures/fa/sec/app_bad.py:22: 'x_api_key' compared with ==" "$SA" "$FX/fa/sec/app_bad.py"
t 'security_audit: sql injection' 1 'FSH007 [high] tests/fixtures/fa/sec/app_bad.py:33: SQL built dynamically and passed to text()' "$SA" "$FX/fa/sec/app_bad.py"
t 'security_audit: verify false' 1 'FSH008 [medium] tests/fixtures/fa/sec/app_bad.py:39: TLS verification disabled' "$SA" "$FX/fa/sec/app_bad.py"
t 'security_audit: exception detail leak' 1 'FSH009 [medium] tests/fixtures/fa/sec/app_bad.py:35: exception text sent to the client' "$SA" "$FX/fa/sec/app_bad.py"
t 'security_audit: no body limit' 1 'FSH010 [medium] tests/fixtures/fa/sec/app_bad.py:12: FastAPI() without max_body_size' "$SA" "$FX/fa/sec/app_bad.py"
t 'security_audit: unused scheme' 1 "FSH012 [medium] tests/fixtures/fa/sec/app_bad.py:10: security scheme 'oauth2_scheme' is never used" "$SA" "$FX/fa/sec/app_bad.py"
t 'security_audit: mcp without auth' 1 'FSH013 [medium] tests/fixtures/fa/sec/app_bad.py:14: app.mcp() without auth=' "$SA" "$FX/fa/sec/app_bad.py"
t 'security_audit: clean app' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$SA" "$FX/fa/sec/app_good.py"
t 'security_audit: json output' 1 '"code": "FSH003"' "$SA" "$FX/fa/sec/app_bad.py" --json
t 'security_audit: missing file exits 2' 2 'no such file or directory' "$SA" "$FX/fa/sec/nope.py"

# ---- fastapi-performance-tuner
WP="$FA/fastapi-performance-tuner/scripts/worker_plan.py"
t 'worker_plan: sized plan fits' 0 'Command                     fastapi run --workers 4 --proxy-headers' "$WP" --rps 600 --p95-ms 120 --cpu-ms 4 --cores 4
t 'worker_plan: computed instances' 0 'Instances                   2 (CPU needs 1)' "$WP" --rps 600 --p95-ms 120 --cpu-ms 4 --cores 4
t 'worker_plan: too few instances' 1 'WRK001 [high] 2000 req/s needs 6 instance(s) at 60% CPU; 2 given' "$WP" --rps 2000 --p95-ms 100 --cpu-ms 7 --cores 4 --instances 2
t 'worker_plan: threadpool exhausted' 1 'WRK002 [high] sync handlers hold ~188 threads per worker' "$WP" --rps 3000 --p95-ms 500 --cpu-ms 1 --cores 4 --instances 2 --sync-share 1
t 'worker_plan: more workers than cores' 1 'WRK004 [medium] 8 workers on 2 core(s)' "$WP" --rps 100 --p95-ms 50 --cpu-ms 2 --cores 2 --workers 8
t 'worker_plan: memory does not fit' 1 'WRK006 [medium] 4 workers x 300 MB = 1200 MB exceeds 1024 MB per instance' "$WP" --rps 100 --p95-ms 50 --cpu-ms 2 --cores 4 --worker-mem-mb 300 --instance-mem-mb 1024
t 'worker_plan: single instance warning' 0 'WRK005 [low] one instance' "$WP" --rps 50 --p95-ms 50 --cpu-ms 2 --cores 2 --instances 1
t 'worker_plan: json' 0 '"workers_per_instance": 4' "$WP" --rps 600 --p95-ms 120 --cpu-ms 4 --cores 4 --json
t 'worker_plan: bad ratio exits 2' 2 'must be between 0 and 1' "$WP" --rps 600 --p95-ms 120 --cpu-ms 4 --cores 4 --target-util 1.5
BS="$FA/fastapi-performance-tuner/scripts/blocking_scan.py"
t 'blocking_scan: time.sleep' 1 'FPT001 [high] tests/fixtures/fa/perf/routes_bad.py:13: time.sleep() blocks the event loop in async def report()' "$BS" "$FX/fa/perf/routes_bad.py"
t 'blocking_scan: sync db call' 1 'FPT003 [high] tests/fixtures/fa/perf/routes_bad.py:14: synchronous database call db.execute()' "$BS" "$FX/fa/perf/routes_bad.py"
t 'blocking_scan: requests' 1 'FPT002 [high] tests/fixtures/fa/perf/routes_bad.py:15: synchronous HTTP call requests.get()' "$BS" "$FX/fa/perf/routes_bad.py"
t 'blocking_scan: subprocess' 1 'FPT004 [medium] tests/fixtures/fa/perf/routes_bad.py:16: subprocess.run() blocks' "$BS" "$FX/fa/perf/routes_bad.py"
t 'blocking_scan: file io' 1 'FPT005 [medium] tests/fixtures/fa/perf/routes_bad.py:17: blocking file I/O open()' "$BS" "$FX/fa/perf/routes_bad.py"
t 'blocking_scan: manual encoder' 1 'FPT007 [low] tests/fixtures/fa/perf/routes_bad.py:19: manual jsonable_encoder()' "$BS" "$FX/fa/perf/routes_bad.py"
t 'blocking_scan: password hashing' 1 'FPT006 [medium] tests/fixtures/fa/perf/routes_bad.py:24: CPU-heavy password_hash.verify()' "$BS" "$FX/fa/perf/routes_bad.py"
t 'blocking_scan: async without await' 1 'FPT008 [low] tests/fixtures/fa/perf/routes_bad.py:28: async def ping() never awaits' "$BS" "$FX/fa/perf/routes_bad.py"
t 'blocking_scan: clean async code' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$BS" "$FX/fa/perf/routes_good.py"
t 'blocking_scan: missing file exits 2' 2 'no such file or directory' "$BS" "$FX/fa/perf/nope.py"

# ---- fastapi-deployment-observability
DL="$FA/fastapi-deployment-observability/scripts/dockerfile_lint.py"
t 'dockerfile_lint: root user' 1 'FDO001 [high] tests/fixtures/fa/docker/Dockerfile.bad:1: no USER in the final stage' "$DL" "$FX/fa/docker/Dockerfile.bad"
t 'dockerfile_lint: reload in cmd' 1 'FDO002 [high] tests/fixtures/fa/docker/Dockerfile.bad:9: development server settings' "$DL" "$FX/fa/docker/Dockerfile.bad"
t 'dockerfile_lint: secret env' 1 'FDO003 [high] tests/fixtures/fa/docker/Dockerfile.bad:2: secret value baked into the image' "$DL" "$FX/fa/docker/Dockerfile.bad"
t 'dockerfile_lint: env file copied' 1 'FDO003 [high] tests/fixtures/fa/docker/Dockerfile.bad:6: secret file copied into the image (.env)' "$DL" "$FX/fa/docker/Dockerfile.bad"
t 'dockerfile_lint: latest tag' 1 "FDO004 [medium] tests/fixtures/fa/docker/Dockerfile.bad:1: base image 'python:latest' is not pinned" "$DL" "$FX/fa/docker/Dockerfile.bad"
t 'dockerfile_lint: shell form cmd' 1 'FDO005 [medium] tests/fixtures/fa/docker/Dockerfile.bad:9: shell-form CMD' "$DL" "$FX/fa/docker/Dockerfile.bad"
t 'dockerfile_lint: copy before install' 1 'FDO006 [medium] tests/fixtures/fa/docker/Dockerfile.bad:5: COPY . before installing dependencies' "$DL" "$FX/fa/docker/Dockerfile.bad"
t 'dockerfile_lint: pip cache' 1 'FDO007 [medium] tests/fixtures/fa/docker/Dockerfile.bad:7: pip install without --no-cache-dir' "$DL" "$FX/fa/docker/Dockerfile.bad"
t 'dockerfile_lint: proxy headers' 1 'FDO008 [medium] tests/fixtures/fa/docker/Dockerfile.bad:9: no --proxy-headers' "$DL" "$FX/fa/docker/Dockerfile.bad"
t 'dockerfile_lint: build tools single stage' 1 'FDO009 [low] tests/fixtures/fa/docker/Dockerfile.bad:4: build tools in a single-stage image' "$DL" "$FX/fa/docker/Dockerfile.bad"
t 'dockerfile_lint: expose mismatch' 1 'FDO010 [low] tests/fixtures/fa/docker/Dockerfile.bad:8: EXPOSE 80 but the server listens on 8000' "$DL" "$FX/fa/docker/Dockerfile.bad"
t 'dockerfile_lint: apt hygiene' 1 'FDO012 [medium] tests/fixtures/fa/docker/Dockerfile.bad:4: apt-get install without --no-install-recommends' "$DL" "$FX/fa/docker/Dockerfile.bad"
t 'dockerfile_lint: clean multi-stage image' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$DL" "$FX/fa/docker/Dockerfile.good"
t 'dockerfile_lint: json' 1 '"code": "FDO005"' "$DL" "$FX/fa/docker/Dockerfile.bad" --json
t 'dockerfile_lint: not a dockerfile exits 2' 2 'no FROM instruction' "$DL" "$FX/fa/docker/not-a-dockerfile.txt"
t 'dockerfile_lint: missing file exits 2' 2 'no such file or directory' "$DL" "$FX/fa/docker/nope"


# ---- MCP servers
MA="$FA/fastapi-mcp-server-builder/scripts/mcp_audit.py"
t 'mcp_audit: clean native server' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$MA" "$FX/fa2/mcp/native_good.py"
t 'mcp_audit: FastAPI-only Depends in tool' 1 "FMC001 [high] tests/fixtures/fa2/mcp/native_bad.py:19: tool delete_order() parameter 'user' uses only FastAPI Depends()" "$MA" "$FX/fa2/mcp/native_bad.py"
t 'mcp_audit: app.mcp without auth' 1 'FMC002 [medium] tests/fixtures/fa2/mcp/native_bad.py:8: app.mcp() without auth=' "$MA" "$FX/fa2/mcp/native_bad.py"
t 'mcp_audit: static token verifier' 1 'FMC003 [high] tests/fixtures/fa2/mcp/native_bad.py:34: StaticTokenVerifier' "$MA" "$FX/fa2/mcp/native_bad.py"
t 'mcp_audit: tool without docstring' 1 'FMC006 [medium] tests/fixtures/fa2/mcp/native_bad.py:24: tool list_orders() has no docstring' "$MA" "$FX/fa2/mcp/native_bad.py"
t 'mcp_audit: tool without type hints' 1 'FMC007 [medium] tests/fixtures/fa2/mcp/native_bad.py:24: tool list_orders() parameter(s) without type hints: customer' "$MA" "$FX/fa2/mcp/native_bad.py"
t 'mcp_audit: from_fastapi without route maps' 1 'FMC008 [medium] tests/fixtures/fa2/mcp/native_bad.py:33: FastMCP.from_fastapi() without route_maps' "$MA" "$FX/fa2/mcp/native_bad.py"
t 'mcp_audit: custom_route after app.mcp' 1 'FMC010 [high] tests/fixtures/fa2/mcp/native_bad.py:28: @mcp.custom_route()' "$MA" "$FX/fa2/mcp/native_bad.py"
t 'mcp_audit: http_app mounted without lifespan' 1 'FMC004 [high] tests/fixtures/fa2/mcp/mount_bad.py:14: FastMCP http_app() mounted without passing its lifespan' "$MA" "$FX/fa2/mcp/mount_bad.py"
t 'mcp_audit: sdk app without session manager' 1 'FMC004 [high] tests/fixtures/fa2/mcp/mount_bad.py:15: streamable_http_app() mounted but session_manager.run() is never entered' "$MA" "$FX/fa2/mcp/mount_bad.py"
t 'mcp_audit: mount at root before routes' 1 "FMC005 [high] tests/fixtures/fa2/mcp/mount_bad.py:14: app.mount('/') at line 14 matches every path; routes declared after it (line 19)" "$MA" "$FX/fa2/mcp/mount_bad.py"
t 'mcp_audit: global CORS with FastMCP auth' 1 'FMC009 [medium] tests/fixtures/fa2/mcp/mount_bad.py:12: CORSMiddleware on the whole app' "$MA" "$FX/fa2/mcp/mount_bad.py"
t 'mcp_audit: no transport security' 1 'FMC011 [low] tests/fixtures/fa2/mcp/mount_bad.py:15: streamable_http_app() without transport_security=' "$MA" "$FX/fa2/mcp/mount_bad.py"
t 'mcp_audit: print in stdio server' 1 'FMC012 [medium] tests/fixtures/fa2/mcp/stdio_bad.py:9: print() writes to stdout' "$MA" "$FX/fa2/mcp/stdio_bad.py"
t 'mcp_audit: directory scan summary' 1 '16 finding(s): 6 high, 7 medium, 3 low' "$MA" "$FX/fa2/mcp/native_bad.py" "$FX/fa2/mcp/mount_bad.py" "$FX/fa2/mcp/stdio_bad.py" "$FX/fa2/mcp/native_good.py"
t 'mcp_audit: json output' 1 '"code": "FMC012"' "$MA" --json "$FX/fa2/mcp/stdio_bad.py"
t 'mcp_audit: syntax error exits 2' 2 'error: tests/fixtures/fa2/mcp/broken.py' "$MA" "$FX/fa2/mcp/broken.py"
t 'mcp_audit: missing file exits 2' 2 'error:' "$MA" "$FX/fa2/mcp/nope.py"
SM="$FA/fastapi-mcp-server-builder/scripts/scaffold_mcp.py"
t 'scaffold_mcp: refuses to overwrite' 2 'refusing to overwrite existing file(s)' "$SM" --mode native --out "$FX/fa2/mcp/scaffold_existing"
t 'scaffold_mcp: azure needs fastmcp' 2 '--auth azure needs FastMCP' "$SM" --mode sdk-mount --auth azure --out "$FX/fa2/mcp/unused"
t 'scaffold_mcp: bad mode exits 2' 2 'invalid choice' "$SM" --mode lambda --out "$FX/fa2/mcp/unused"
t 'scaffold_mcp: native jwt scaffold' 0 'mode=native auth=jwt' "$SM" --mode native --auth jwt --out "$WORK/scaffold_native_jwt"
t 'scaffold_mcp: sdk mount scaffold' 0 'test_main.py' "$SM" --mode sdk-mount --out "$WORK/scaffold_sdk"

# ---- Streaming and realtime
SA="$FA/fastapi-streaming-realtime-builder/scripts/stream_audit.py"
t 'stream_audit: clean SSE, JSONL and websocket' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$SA" "$FX/fa2/stream/stream_good.py"
t 'stream_audit: hand-framed SSE' 1 'FSR001 [medium] tests/fixtures/fa2/stream/stream_bad.py:25: gen() yields a hand-framed SSE string' "$SA" "$FX/fa2/stream/stream_bad.py"
t 'stream_audit: event-stream StreamingResponse' 1 "FSR002 [medium] tests/fixtures/fa2/stream/stream_bad.py:26: StreamingResponse(media_type='text/event-stream')" "$SA" "$FX/fa2/stream/stream_bad.py"
t 'stream_audit: sleep in async generator' 1 'FSR003 [high] tests/fixtures/fa2/stream/stream_bad.py:24: blocking call time.sleep() inside async stream gen()' "$SA" "$FX/fa2/stream/stream_bad.py"
t 'stream_audit: requests in async stream' 1 'FSR003 [high] tests/fixtures/fa2/stream/stream_bad.py:31: blocking call requests.get()' "$SA" "$FX/fa2/stream/stream_bad.py"
t 'stream_audit: endless loop without disconnect check' 1 'FSR004 [medium] tests/fixtures/fa2/stream/stream_bad.py:23: `while True` in streaming gen()' "$SA" "$FX/fa2/stream/stream_bad.py"
t 'stream_audit: function-scoped session in stream' 1 "FSR005 [high] tests/fixtures/fa2/stream/stream_bad.py:30: streaming rows() parameter 'session'" "$SA" "$FX/fa2/stream/stream_bad.py"
t 'stream_audit: websocket without disconnect handling' 1 'FSR006 [high] tests/fixtures/fa2/stream/stream_bad.py:37: WebSocket handler ws()' "$SA" "$FX/fa2/stream/stream_bad.py"
t 'stream_audit: session passed to background task' 1 "FSR007 [low] tests/fixtures/fa2/stream/stream_bad.py:50: add_task() receives 'session'" "$SA" "$FX/fa2/stream/stream_bad.py"
t 'stream_audit: summary' 1 '8 finding(s): 4 high, 3 medium, 1 low' "$SA" "$FX/fa2/stream/stream_bad.py" "$FX/fa2/stream/stream_good.py"
t 'stream_audit: syntax error exits 2' 2 'error: tests/fixtures/fa2/stream/broken.py' "$SA" "$FX/fa2/stream/broken.py"

# ---- Testing
RG="$FA/fastapi-testing-strategist/scripts/route_test_gap.py"
t 'route_test_gap: nested router prefixes' 1 'FTS001 [high] tests/fixtures/fa2/gap/app/routers/users.py:12: GET /api/v1/users/{user_id}/orders has no test' "$RG" "$FX/fa2/gap/app" "$FX/fa2/gap/tests"
t 'route_test_gap: api_route methods split' 1 'FTS001 [high] tests/fixtures/fa2/gap/app/routers/items.py:22: PUT /api/v1/items/{item_id} has no test' "$RG" "$FX/fa2/gap/app" "$FX/fa2/gap/tests"
t 'route_test_gap: below default minimum' 1 'Covered 6/10 routes (60.0%), minimum 80%; 1 test call(s) with non-literal URLs skipped' "$RG" "$FX/fa2/gap/app" "$FX/fa2/gap/tests"
t 'route_test_gap: passes a lower minimum' 0 'Covered 6/10 routes (60.0%), minimum 60%' "$RG" "$FX/fa2/gap/app" "$FX/fa2/gap/tests" --min 60
t 'route_test_gap: json report' 1 '"percent": 60.0' "$RG" "$FX/fa2/gap/app" "$FX/fa2/gap/tests" --json
t 'route_test_gap: no routes exits 2' 2 'no FastAPI routes found' "$RG" "$FX/fa2/gap/tests" "$FX/fa2/gap/tests"
t 'route_test_gap: missing path exits 2' 2 'no such file or directory' "$RG" "$FX/fa2/gap/nope" "$FX/fa2/gap/tests"

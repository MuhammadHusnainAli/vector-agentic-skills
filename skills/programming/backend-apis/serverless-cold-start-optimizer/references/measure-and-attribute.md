# Measure and Attribute

## Lambda: CloudWatch Logs Insights

```
filter @type = "REPORT"
| stats count(*) as invocations,
        sum(ispresent(@initDuration)) as coldStarts,
        sum(ispresent(@initDuration)) / count(*) * 100 as coldPct,
        avg(@initDuration) as avgInit, pct(@initDuration, 99) as p99Init,
        pct(@duration, 99) as p99Duration
  by bin(1h)
```
`Init Duration` covers runtime boot plus your module-level code; the first invocation's `Duration` adds lazy work done
in the handler. X-Ray/OTel traces show an `Initialization` segment.

## Azure Functions / Cloud Run

- Azure: Application Insights `requests` joined with host startup traces; look for `Host started` and first-request latency
  after scale-out.
- Cloud Run: `Startup latency` metric and container startup logs; request latency spikes after instance count increases.

## How much do cold starts matter?

```
cold-start share of requests ~ new environments created per hour / requests per hour
```
- Steady traffic of 100 rps with 20 warm environments: a handful of cold starts per hour, well under 0.1%.
- Spiky traffic (scale from 0 to 500 concurrent in a minute): hundreds of cold starts in that minute.
- p99 is affected when the cold-start share exceeds about 1%; p99.9 even at 0.1%.

## Profiling init

| Runtime | Tool |
|---------|------|
| Python | `python -X importtime -c "import handler" 2> imports.log`; sort by cumulative time |
| Node | `node --cpu-prof -e "require('./dist/handler.js')"`; bundle analyzer (esbuild `--metafile` + analyzer) |
| Java | `-Xlog:class+load`, Spring startup actuator (`ApplicationStartup`), JFR |
| .NET | `dotnet-trace` on startup, assembly load events |
| Go/Rust | Usually negligible; check init() work and TLS setup |

## Bundle budgets in CI

Fail the build when the deployment artefact grows beyond a budget (e.g. Node bundle > 5 MB, Python zip > 20 MB) or when
measured init in a staging function exceeds a threshold.

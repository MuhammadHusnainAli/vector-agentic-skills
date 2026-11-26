# Fitness Function Catalogue

| Characteristic | Metric / rule | Tool | Example threshold |
|----------------|---------------|------|-------------------|
| Layering | Inner layers never import outer | ArchUnit, NetArchTest, import-linter, dependency-cruiser, layer_rules.py | 0 violations |
| Modularity | No cycles between modules; only public APIs cross modules | module_coupling.py, Spring Modulith, dependency-cruiser | 0 cycles, 0 deep imports |
| Coupling | Efferent coupling per module | module_coupling.py --json | Ce <= 8 |
| API compatibility | No breaking changes in public APIs | openapi_diff.py, oasdiff, buf breaking | 0 breaking without major version |
| Event compatibility | Schema registry compatibility | Confluent/Apicurio checks | BACKWARD |
| Performance | p95 latency at load | k6 thresholds in CI/nightly | p95 < 300 ms at 500 rps |
| Front-end performance | LCP, bundle size | Lighthouse CI, size-limit | LCP < 2.5 s, JS < 200 KB gz |
| Availability | SLO burn | Prometheus burn-rate alerts (slo_budget.py) | No page-level burn |
| Resilience | Behaviour under dependency failure | Chaos experiments (Litmus, Gremlin, AWS FIS) | Checkout error rate < 1% with cache down |
| Security | Known vulnerabilities, secrets | Trivy/Grype, Dependabot, gitleaks | 0 critical CVEs, 0 secrets |
| Licences | Allowed licences only | ScanCode, FOSSA, license-checker | No AGPL/SSPL in distributed code |
| Infrastructure policy | Encryption, public access, tags | OPA/Conftest, Checkov, tfsec | 0 policy violations |
| Data | Freshness and quality | dbt tests, Great Expectations, Soda | Freshness < 1 h |
| Observability | Every service emits standard metrics/traces | Contract test on /metrics, OTel config check | 100% services |
| Cost | Cost per transaction | Cloud cost reports | < $0.002 per request |

## Examples

**ArchUnit (Java)**: no cycles between slices
```java
@ArchTest static final ArchRule noCycles = slices().matching("com.acme.(*)..").should().beFreeOfCycles();
```

**k6 thresholds**: the run fails when breached
```js
export const options = {
  scenarios: { steady: { executor: "constant-arrival-rate", rate: 500, timeUnit: "1s", duration: "5m", preAllocatedVUs: 200 } },
  thresholds: { http_req_duration: ["p(95)<300"], http_req_failed: ["rate<0.001"] },
};
```

**Conftest (Rego)**: S3 buckets must block public access
```rego
deny[msg] {
  r := input.resource_changes[_]
  r.type == "aws_s3_bucket_public_access_block"
  not r.change.after.block_public_acls
  msg := sprintf("%s must block public ACLs", [r.address])
}
```

**Python modules (CI step)**
```bash
python skills/.../module_coupling.py --root src --json > coupling.json   # fail on MC001/MC002
```

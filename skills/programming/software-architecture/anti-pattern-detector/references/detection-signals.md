# Detection Signals

## Hotspots: churn x complexity

```bash
# churn per file (commits in the last 12 months)
git log --since=12.months --format= --name-only | grep -v '^$' | sort | uniq -c | sort -rn | head -30
# size as a complexity proxy (or use lizard/radon/scc for cyclomatic complexity)
scc --by-file --sort complexity src | head -30
```
Rank files by `churn x complexity` (normalise both to 0-1). The top 2-5% of files usually hold most defects and change
cost (Tornhill).

## Change coupling

Files changed together across many commits but in different modules indicate shotgun surgery or wrong boundaries (see the
change-coupling one-liner in microservices-boundary-designer). Tools: code-maat, CodeScene.

## Complexity tools

| Language | Tool |
|----------|------|
| Python | radon (cc, mi), ruff (C901, PLR0913 too-many-arguments) |
| JS/TS | eslint complexity, max-lines, max-params; ts-morph scripts |
| Java | PMD (GodClass, DataClass, CyclomaticComplexity), SonarQube, ArchUnit |
| C# | Roslyn analyzers, NDepend |
| Go | gocyclo, gocognit, golangci-lint |
| Multi | lizard, scc, SonarQube, CodeScene |

## Thresholds (starting points, tune per codebase)

| Metric | Watch | Act |
|--------|-------|-----|
| Function cyclomatic complexity | > 10 | > 20 in a hotspot |
| Function length | > 50 lines | > 100 lines |
| Class/module length | > 500 lines | > 1,000 lines in a hotspot |
| Parameters | > 4 | > 6 |
| Fan-out (imports) of a module | > 15 | > 30 |
| Module cycles | any | any between top-level modules |

## Architecture evidence

Distributed tracing (call depth, calls per request), deployment logs (services released together), database access logs
(writers per table), incident reviews (blast radius).

## Report template

| # | Code | Location | Evidence | Harm | Severity | Fix | Effort |
|---|------|----------|----------|------|----------|-----|--------|
| 1 | AP001 | billing/invoice_service.py | 1,840 lines, 212 commits/yr, complexity 160 | 40% of billing bugs | high | Extract pricing, tax, numbering | 2 sprints |

## Sources

Martin Fowler, *Refactoring* (2nd ed.) code smells; William Brown et al., *AntiPatterns* (1998); Brian Foote and Joseph
Yoder, "Big Ball of Mud" (1997); Adam Tornhill, *Your Code as a Crime Scene* and *Software Design X-Rays*.

# ADR Practice

## Lifecycle

```
Proposed --(accepted in review)--> Accepted --(new decision)--> Superseded by ADR-N
    \--(rejected)--> Rejected               \--(no longer relevant)--> Deprecated
```
Rejected ADRs are kept: they stop the same proposal from returning without new information.

## Review flow

1. Author opens a PR with the ADR (status Proposed), tagging decision-makers and consulted groups.
2. Discussion in the PR; the ADR is updated with new options or consequences raised.
3. Decision recorded: status Accepted or Rejected, date, decision-makers; merge.
4. Architecture review forum (if any) reviews only ADRs above an impact threshold.

## Superseding

New ADR with `Supersedes [N. Title](000N-....md)`; old ADR's status becomes `Superseded by [M. Title](000M-....md)`.
Never rewrite the reasoning of an accepted ADR; small factual fixes (typos, broken links) are fine.

## Folder conventions

`docs/adr/NNNN-kebab-title.md` (or `docs/decisions/`), README with an index block maintained by adr_index.py. One log per
repository for component decisions; an organisation-level log for cross-cutting decisions.

## CI

```yaml
- run: python scripts/adr_index.py docs/adr --check docs/adr/README.md
```

## Tooling

| Tool | Use |
|------|-----|
| adr-tools (npryce) | CLI for Nygard ADRs: `adr new`, `adr new -s 3 ...` (supersede) |
| log4brains | ADR knowledge base site from MADR files |
| Backstage ADR plugin | ADRs per component in the developer portal |
| Structurizr | ADRs alongside C4 models |

## At scale

- Tag ADRs with components/teams (front matter) for search.
- Periodic review: ADRs with revisit triggers that fired; proposals older than 30 days (AD008).
- Link from code (comments/README) to the ADR that explains a non-obvious structure.

## Sources

Michael Nygard, "Documenting Architecture Decisions" (2011); MADR (adr.github.io/madr); Olaf Zimmermann, Y-statements;
Jeff Tyree and Art Akerman, "Architecture Decisions: Demystifying Architecture" (IEEE Software 2005); ThoughtWorks
Technology Radar (lightweight ADRs: adopt).

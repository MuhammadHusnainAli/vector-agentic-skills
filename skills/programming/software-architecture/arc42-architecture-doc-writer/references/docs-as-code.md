# Docs as Code

## Layout

```
docs/architecture/
  index.md (or arc42.adoc)        sections 1-12, short; links out
  diagrams/workspace.dsl          C4 model (Structurizr) and views
  diagrams/runtime/*.mmd          sequence diagrams
  decisions/NNNN-*.md             ADRs (section 9 links here)
  glossary.md                     section 12
```
Split into one file per section for large systems; keep a single page for lean docs.

## Rendering

- Markdown + Mermaid renders natively on GitHub/GitLab.
- AsciiDoc + Asciidoctor (arc42 offers AsciiDoc templates) with asciidoctor-diagram for PlantUML/Structurizr.
- Static sites: MkDocs Material, Docusaurus, Antora, Backstage TechDocs.
- CI renders diagrams, checks links (lychee/markdown-link-check) and publishes on merge.

## Keeping it current

- Section owners in front matter; review checklist item in PRs that change architecture ("docs updated?").
- Review the whole document each release or quarter; date and version on the first page.
- Prefer generated facts (deployment from IaC, API docs from OpenAPI) over hand-written duplicates.

## Reading paths

| Reader | Path |
|--------|------|
| New developer | 1, 3, 4, 5, 8, 12 |
| Operations/SRE | 3, 7, 8 (observability), 11 |
| Architect/reviewer | 1, 2, 4, 9, 10, 11 |
| Auditor | 2, 8 (security), 9, 10 |

## Sources

arc42.org template and documentation; Gernot Starke and Peter Hruschka, *arc42 by Example* and docs.arc42.org tips;
Ralf D. Müller, docToolchain.

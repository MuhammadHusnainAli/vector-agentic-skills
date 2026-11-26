# Styling and Validation

## Theme-safe styling

- Prefer the platform theme (GitHub switches between light and dark automatically); avoid hard-coded fill colours.
- If you must colour, choose mid-tone fills with explicit text colour:
  `classDef warn fill:#f59e0b,stroke:#b45309,color:#111`
- Encode meaning with shape/line style too (`stroke-dasharray` for external, cylinders for data stores).
- Init directive for a theme where supported:
  ```
  %%{init: {"theme": "neutral", "flowchart": {"curve": "basis"}}}%%
  ```
  (newer versions use YAML front matter `config:`).

## Layout tricks

- `direction LR` inside subgraphs (may be ignored when nodes link outside the subgraph).
- Invisible links to align: `A ~~~ B`.
- Edge length: `A ---> B` (longer).
- ELK renderer for complex flowcharts: `config: layout: elk` (Mermaid 11+, if the platform supports it).
- Split diagrams over ~20 nodes; link them in prose.

## Accessibility

`accTitle:` and `accDescr:` (or `accDescr { multi-line }`) are rendered as SVG title/description for screen readers.
Also describe the diagram's point in the surrounding text.

## Validation in CI

```bash
npx -p @mermaid-js/mermaid-cli mmdc -i docs/diagrams/order-flow.mmd -o /tmp/order-flow.svg
# Markdown files: mmdc -i README.md -o /tmp/README.md   (renders every mermaid block; fails on parse errors)
```
Pin the mermaid-cli version close to the platform's Mermaid version to catch "works locally, breaks on GitHub".

## Common errors

| Error | Cause | Fix |
|-------|-------|-----|
| Parse error near `(` | Unquoted label with parentheses | Quote: `A["text (x)"]` |
| Diagram ends early | Node ID `end` | Rename the ID |
| Unknown diagram type | Platform's Mermaid too old | Use an older type or render to SVG |
| Arrow becomes circle/cross | `--o`/`--x` edge syntax | Add space or quote node IDs |
| Styles ignored | `class` applied before node defined, or theme overrides | Define nodes first; set `color` explicitly |

## Sources

Mermaid documentation (mermaid.js.org); GitHub and GitLab Mermaid rendering docs; mermaid-cli README.

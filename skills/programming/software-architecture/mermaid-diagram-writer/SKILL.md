---
name: mermaid-diagram-writer
description: "Write Mermaid diagrams that render correctly the first time on GitHub, GitLab, Notion, Confluence and documentation sites, and that read well: choosing the diagram type (flowchart, sequence, class, state, ER, C4, gantt, timeline, mindmap, gitGraph, architecture, block, sankey, quadrant, xychart), syntax rules that commonly break rendering (special characters, quotes, reserved words like end, node IDs vs labels, subgraph direction, line breaks), layout control (direction, subgraphs, invisible links, ELK renderer), styling with classDef and themes that work in light and dark mode, accessibility (accTitle, accDescr), keeping diagrams small and splitting large ones, and validating with mermaid-cli in CI. Includes copy-ready templates for common architecture diagrams. Reviews diagrams for parse errors, unreadable spaghetti layouts, colour-only meaning, hard-coded colours that vanish in dark mode and diagrams too big to scan. Use when writing or fixing Mermaid diagrams."
metadata:
  category: programming
  subcategory: software-architecture
  version: "1.0.0"
---

# Mermaid Diagram Writer

Mermaid turns text into diagrams wherever Markdown renders, which makes it the default for docs-as-code. It also fails in
small, frustrating ways. A parenthesis in a label breaks parsing. A node called `end` ends a subgraph. Colours chosen in
light mode disappear in dark mode. Forty nodes produce a hairball no one can follow. This skill picks the right diagram
type, writes syntax that renders on the target platform, lays it out for reading, and validates it with mermaid-cli.

## Trigger Conditions

Activate this skill when the user:
- Wants a diagram in Mermaid (flowchart, sequence, state, ER, class, C4, gantt, timeline, mindmap, architecture)
- Has a Mermaid diagram that doesn't render or is unreadable
- Sets up diagram validation in CI for docs

C4 specifics: [c4-model-diagram-generator](../c4-model-diagram-generator/SKILL.md). Sequence specifics: [sequence-diagram-generator](../sequence-diagram-generator/SKILL.md).

## Choosing the Type

| Question the diagram answers | Type |
|------------------------------|------|
| What steps/decisions happen? | `flowchart` |
| Who calls whom, in what order? | `sequenceDiagram` |
| What states can X be in and how does it move? | `stateDiagram-v2` |
| What data exists and how is it related? | `erDiagram` |
| What types/classes exist? | `classDiagram` |
| What's the system structure (C4)? | `C4Context`/`C4Container` or `architecture-beta` |
| When does work happen? | `gantt`, `timeline` |
| How do ideas relate? | `mindmap` |
| How do flows split by volume? | `sankey-beta` |
| Where do items sit on two axes? | `quadrantChart` |

## Syntax Rules That Prevent Breakage

- Quote labels with special characters: `A["Order (PENDING)"]`; use `#quot;` for quotes inside labels.
- Never use `end` as a bare node ID (use `End` or `finish`); avoid IDs starting with `o`/`x` right after `--` (`A---oB` is a
  circle edge).
- IDs are short and stable (`api`, `db`); labels carry the text.
- Line breaks in labels: `<br/>` (or Markdown strings with backticks in newer versions).
- One statement per line; indent subgraphs; close every `subgraph`/`alt`/`loop` with `end`.
- Check the platform's Mermaid version: GitHub and GitLab lag the latest release, so newer types (`architecture-beta`,
  `block-beta`) may not render.

## Workflow

```
1. QUESTION  -> what the reader must understand; pick the type (table)
2. DRAFT     -> IDs + labels; direction (LR for flows, TB for hierarchies) (references/templates.md)
3. LAYOUT    -> subgraphs for boundaries; <= ~15-20 nodes; split otherwise
4. STYLE     -> classDef with theme-safe colours; meaning never by colour alone (references/styling-and-validation.md)
5. ACCESS    -> accTitle/accDescr
6. VALIDATE  -> mmdc -i diagram.mmd -o out.svg (CI); preview on the target platform
```

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| MD001 | high | Diagram fails to parse on the target platform |
| MD002 | medium | Too many nodes/crossings to follow; should be split |
| MD003 | medium | Meaning conveyed by colour only; hard-coded colours unreadable in dark mode |
| MD004 | medium | Wrong diagram type for the question (flowchart for a state machine) |
| MD005 | low | No accessible title/description |

## Output

Mermaid source ready to paste, rendering notes for the target platform, validation command, and fixes for broken
diagrams.

## Additional Resources

| File | Content |
|------|---------|
| [templates.md](references/templates.md) | Copy-ready flowchart, state, ER, class, gantt, timeline, mindmap and architecture templates |
| [styling-and-validation.md](references/styling-and-validation.md) | Themes, classDef, dark mode, layout tricks, ELK, accessibility, mermaid-cli in CI, common errors, sources |

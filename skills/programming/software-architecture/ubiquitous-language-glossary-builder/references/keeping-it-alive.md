# Keeping It Alive

## Repository layout

```
docs/glossary/
  underwriting.md
  claims.md
  billing.md
  README.md        (how to add terms, owners, link to context map)
```
Markdown next to the code means changes go through PR review with the code that uses them.

## PR rules

- New domain concept in code -> glossary entry in the same PR.
- Renamed concept -> glossary updated, old term added to "Avoid".
- CODEOWNERS: domain expert or product owner reviews glossary changes.

## Drift checks (simple CI step)

```bash
# fail if banned synonyms appear in domain code for the Underwriting context
! grep -rniE '\b(contract|agreement)\b' src/underwriting --include='*.py' --include='*.ts'
```
Keep the banned list in the glossary entries (Avoid lines) and generate the grep from them; or use a Vale vocabulary
(`accept.txt` / `reject.txt`) for documentation.

## Linking to code

- Entry lists classes, events and endpoints; code comments link back to the entry for subtle terms.
- Event catalogue and API docs reuse the glossary definitions.

## Using it

Onboarding reading; reference in refinement and EventStorming sessions; tests named in the language
("a lapsed policy cannot be endorsed").

## Sources

Eric Evans, *Domain-Driven Design*, chapter 2 "Communication and the Use of Language"; Vaughn Vernon, *Implementing
Domain-Driven Design*; Vlad Khononov, *Learning Domain-Driven Design*.

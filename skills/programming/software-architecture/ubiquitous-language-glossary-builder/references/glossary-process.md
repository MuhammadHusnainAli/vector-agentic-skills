# Glossary Process

## Harvesting

| Source | What to extract |
|--------|-----------------|
| Expert interviews | Nouns they repeat, verbs for what they do, exceptions ("except when...") |
| EventStorming board | Event names, commands, policies, hotspots about terms |
| Support tickets and emails | Customer-facing words, misunderstandings |
| Contracts, regulations | Legal definitions that constrain meaning |
| UI labels | Terms users already see |
| Code and database | Existing identifiers (often divergent) |

## Writing good definitions

- Genus and difference: "A Quote is an offer (genus) that is not yet binding and expires after 30 days (difference)."
- Concrete example and a counter-example of a near-miss term.
- Rules and lifecycle states, since many disputes are about when something becomes what.
- Avoid circular definitions ("An Order is an order placed by a customer").
- Keep technical implementation out (no table names in the definition; put them under Code).

## Same word, different contexts

| Term | Sales context | Billing context | Support context |
|------|---------------|-----------------|-----------------|
| Customer | Organisation in the pipeline with an owner and stage | Account with payment method and terms | Person raising tickets |
| Order | Signed deal | Invoiceable item set | Reference for a complaint |

Record each in its own context glossary, and the mapping in the context map's translation notes.

## Resolving conflicts

1. Capture both meanings with examples.
2. Ask: are these different concepts (split, new names) or the same concept seen differently (one definition, context
   notes)?
3. Decide with the domain expert who owns the context; record the decision and date in the entry ("Decision log").
4. Rename in code and UI as part of the follow-up.

## Verbs matter

Commands and events come from verbs: "issue a policy", "endorse a policy", "lapse". Capture verbs with who performs them
and their preconditions.

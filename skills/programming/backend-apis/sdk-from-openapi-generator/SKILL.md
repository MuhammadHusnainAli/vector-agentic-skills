---
name: sdk-from-openapi-generator
description: "Generate and ship client SDKs from an OpenAPI spec that developers enjoy using: preparing the spec for generation (operationIds, tags, named schemas, discriminators, examples), choosing a generator (OpenAPI Generator, Speakeasy, Fern, Stainless, Kiota, openapi-typescript, oapi-codegen, openapi-python-client), naming and idiomatic output per language, a thin hand-written layer for auth, retries with backoff, timeouts, pagination iterators, idempotency keys, errors as typed exceptions, webhook signature helpers, forward-compatible models (unknown enum values and fields), versioning and changelogs tied to the API, packaging and publishing to npm, PyPI, Maven Central, NuGet and Go modules, CI that regenerates on spec changes, and tests against mocks and the sandbox. Reviews SDKs for generic method names, closed enums that break on new values, no retries or timeouts, leaky HTTP details, untyped errors and drift from the spec. Use when creating or maintaining SDKs from an OpenAPI spec."
metadata:
  category: programming
  subcategory: backend-apis
  version: "1.0.0"
---

# SDK from OpenAPI Generator

A generated SDK is only as good as the spec and the layer around the generator. Feed a generator a spec without
operationIds and you get `postV1OrdersOrderIdCancel()`. Use closed enums and every new value you add crashes old clients.
Skip the hand-written layer and every customer writes their own retries and pagination loops. This skill prepares the
spec, picks a generator per language, adds the ergonomic layer once, and automates releases so SDKs never drift from the
API.

## Trigger Conditions

Activate this skill when the user:
- Generates client SDKs or typed clients from an OpenAPI spec
- Chooses between OpenAPI Generator, Speakeasy, Fern, Stainless, Kiota or language-specific generators
- Maintains SDKs that are awkward, drift from the API or break on API additions
- Publishes SDKs to package registries with CI

Spec quality: [openapi-spec-writer](../openapi-spec-writer/SKILL.md). Breaking changes: [rest-api-versioning-strategist](../rest-api-versioning-strategist/SKILL.md). Consuming third-party APIs:
[third-party-api-client-generator](../third-party-api-client-generator/SKILL.md).

## Workflow

```
1. SPEC      -> lint (openapi_lint.py), operationIds verbNoun, tags = resource groups, named schemas, examples (references/generation-setup.md)
2. GENERATOR -> per language: idiomatic output, maintained, customisable templates
3. LAYER     -> auth, retries, timeouts, pagination, idempotency, typed errors, webhooks helper (references/sdk-ergonomics.md)
4. COMPAT    -> open enums, ignore unknown fields, optional new fields; semver for the SDK
5. TEST      -> generated tests + hand-written tests against Prism mocks and the sandbox
6. RELEASE   -> CI regenerates on spec change, diffs, bumps version, changelog, publishes
7. DOCS      -> README quickstart, examples per operation, reference docs from the spec
```

## Generator Options

| Generator | Languages | Notes |
|-----------|-----------|-------|
| OpenAPI Generator | 50+ | Free, many templates; quality varies by language; customise with templates/config |
| Speakeasy, Stainless, Fern | Major languages | Commercial; idiomatic output, retries, pagination, publishing automation |
| Microsoft Kiota | C#, Go, Java, TypeScript, Python, PHP, Ruby | Fluent request builders; good for large APIs |
| openapi-typescript + openapi-fetch | TypeScript | Types only + tiny fetch client; great DX for TS |
| oapi-codegen | Go | Idiomatic Go types and clients |
| openapi-python-client | Python | Typed, attrs/pydantic-style models |

## Review Codes

| Code | Severity | Check |
|------|----------|-------|
| SG001 | high | Closed enums or strict deserialisation: new API values/fields crash clients |
| SG002 | high | SDK out of sync with the deployed API (manual regeneration) |
| SG003 | medium | Method names derived from paths (no operationIds) |
| SG004 | medium | No retries/timeouts/idempotency keys in the client layer |
| SG005 | medium | Errors returned as raw HTTP responses instead of typed exceptions with codes |
| SG006 | medium | Pagination left to callers |
| SG007 | low | No changelog or semver discipline |

## Output

Spec fixes for generation, generator configuration per language, the hand-written layer, CI pipeline for regenerate,
test and publish, and review findings.

## Additional Resources

| File | Content |
|------|---------|
| [generation-setup.md](references/generation-setup.md) | Spec preparation, generator configs, naming, templates, CI regeneration and publishing per registry |
| [sdk-ergonomics.md](references/sdk-ergonomics.md) | Client design: config, auth, retries, pagination iterators, errors, webhooks, compatibility, versioning, docs |

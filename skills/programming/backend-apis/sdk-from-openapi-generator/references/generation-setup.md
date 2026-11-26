# Generation Setup

## Spec preparation

| Spec element | Effect in SDKs |
|--------------|----------------|
| `operationId: listOrders` | Method `orders.list()` / `listOrders()` |
| `tags: [Orders]` | Resource grouping (`client.orders`) |
| Named schemas in components | Readable model class names (no `InlineResponse2001`) |
| `discriminator` on `oneOf` | Typed unions / polymorphic models |
| `x-` extensions (e.g. `x-speakeasy-pagination`, `x-fern-sdk-method-name`) | Generator-specific behaviour |
| Examples | Generated docs and tests |
| Security schemes | Auth configuration options |

Keep a separate "SDK overlay" (OpenAPI Overlay spec) for generator-specific tweaks rather than polluting the source spec.

## OpenAPI Generator config (example)

```yaml
# openapitools.json / config-typescript.yaml
generatorName: typescript-fetch
inputSpec: openapi.yaml
outputDir: sdks/typescript/src/generated
additionalProperties:
  npmName: "@acme/orders"
  supportsES6: true
  enumUnknownDefaultCase: true        # tolerate new enum values
  modelPropertyNaming: camelCase
  withInterfaces: true
```
Similar `enumUnknownDefaultCase` options exist for Java, Kotlin, C# and others. Commit generated code to the SDK repo so
diffs are reviewable.

## Layout

```
sdks/typescript/
  src/generated/      (regenerated, never edited)
  src/client.ts       (hand-written: config, auth, retries, pagination, errors)
  src/webhooks.ts     (signature verification helper)
  tests/
```

## CI pipeline

1. Trigger: spec change merged in the API repo (or a published spec version).
2. Lint and breaking-change diff of the spec.
3. Regenerate all SDKs; run unit tests and mock-server tests (Prism).
4. Determine version bump from the diff (major for breaking, minor for additions, patch for fixes).
5. Open a PR per SDK with the changelog; on merge, tag and publish.

## Publishing

| Registry | Notes |
|----------|-------|
| npm | Provenance (`npm publish --provenance`), ESM + CJS builds, types included |
| PyPI | Trusted publishing (OIDC from CI), wheels + sdist, type hints (`py.typed`) |
| Maven Central | Signed artifacts, Sonatype Central Portal |
| NuGet | Signed packages, SourceLink |
| Go | Git tags `v1.2.3`; major versions `v2+` in the module path |
| RubyGems, Packagist | Per ecosystem norms |

# Enforcement Rules

## Java: ArchUnit

```java
@AnalyzeClasses(packages = "com.acme")
class ArchitectureTest {
  @ArchTest static final ArchRule layers = layeredArchitecture().consideringAllDependencies()
      .layer("Domain").definedBy("..domain..")
      .layer("Application").definedBy("..application..")
      .layer("Adapters").definedBy("..adapter..")
      .whereLayer("Adapters").mayNotBeAccessedByAnyLayer()
      .whereLayer("Application").mayOnlyBeAccessedByLayers("Adapters")
      .whereLayer("Domain").mayOnlyBeAccessedByLayers("Application", "Adapters");
  @ArchTest static final ArchRule noSpringInDomain = noClasses().that().resideInAPackage("..domain..")
      .should().dependOnClassesThat().resideInAnyPackage("org.springframework..", "jakarta.persistence..");
}
```
Freeze existing violations with `FreezingArchRule.freeze(rule)` and fail only on new ones.

## .NET: NetArchTest / ArchUnitNET

```csharp
Types.InAssembly(typeof(Order).Assembly).That().ResideInNamespace("Shop.Domain")
     .ShouldNot().HaveDependencyOnAny("Microsoft.EntityFrameworkCore", "Shop.Infrastructure").GetResult().IsSuccessful.Should().BeTrue();
```
Project references enforce most of it already: Domain references nothing; Application references Domain; Infrastructure
references Application.

## Python: import-linter

```ini
[importlinter:contract:layers]
name = Clean layers
type = layers
layers =
    app.main
    app.adapters
    app.application
    app.domain
[importlinter:contract:no-frameworks-in-domain]
name = Domain is framework-free
type = forbidden
source_modules = app.domain
forbidden_modules = sqlalchemy, fastapi, pydantic
```
(import-linter lists layers top = outermost.)

## TypeScript: dependency-cruiser / eslint-plugin-boundaries

```js
// .dependency-cruiser.js
{ name: "domain-is-inner", severity: "error",
  from: { path: "^src/domain" }, to: { path: "^src/(application|infrastructure|main)" } },
{ name: "no-frameworks-in-domain", severity: "error",
  from: { path: "^src/domain" }, to: { dependencyTypes: ["npm"], path: "@nestjs|typeorm|express|@prisma" } }
```
eslint-plugin-boundaries gives the same in-editor feedback with element types and allow rules.

## Go

Package layout plus `internal/`; for layer rules use `go-arch-lint` or `depguard` (golangci-lint) with per-package
deny lists.

## Baselining

Run `layer_rules.py --json` on main, store the findings as a baseline, and fail CI only when new violations appear;
burn the baseline down per sprint.

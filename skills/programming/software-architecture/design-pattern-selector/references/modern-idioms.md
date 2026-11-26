# Modern Idioms

## Strategy as functions

```python
PRICING = {"standard": lambda o: o.total, "vip": lambda o: o.total * 0.9}
price = PRICING[customer.tier](order)
```
```ts
const pricing: Record<Tier, (o: Order) => number> = { standard: o => o.total, vip: o => o.total * 0.9 };
```

## Sealed types and pattern matching instead of Visitor/type switches

```java
sealed interface Shape permits Circle, Square {}
record Circle(double r) implements Shape {}
record Square(double s) implements Shape {}
double area(Shape s) { return switch (s) { case Circle c -> Math.PI * c.r() * c.r(); case Square q -> q.s() * q.s(); }; }
```
The compiler enforces exhaustiveness: adding a shape breaks every switch that must handle it. The same idea works with
TypeScript discriminated unions + `never` checks, Kotlin sealed classes, Rust enums, C# switch expressions on records,
and Python `match` with `assert_never`.

## Builder

Python dataclasses/attrs with defaults and keyword arguments, Kotlin named/default arguments, C# object initialisers and
`with` expressions on records, TypeScript object literals with types: usually no Builder class needed. Keep Builders for
staged construction with validation (Java without records' named args, fluent DSLs).

## Decorator

Python function decorators, TypeScript decorators/higher-order functions, Go middleware `func(http.Handler) http.Handler`,
Java/Spring AOP for cross-cutting concerns.

## Command

Closures or records queued for execution; for durable commands, serialisable records with a handler registry.

## Observer

Language events (C# `event`), RxJS/reactive streams, signals in UI frameworks, domain event dispatchers for back ends.

## Singleton

Container-managed scope (singleton lifetime in DI), module-level instances in Python/JS created in the composition root,
`sync.Once` in Go for lazy initialisation.

## Iterator / Generator

Generators (`yield`) in Python, JS, C#, Kotlin sequences, Go 1.23 range-over-func iterators, Rust `Iterator`.

## Sources

Gamma, Helm, Johnson and Vlissides, *Design Patterns* (1994); Martin Fowler, *Patterns of Enterprise Application
Architecture*; Michael Nygard, *Release It!*; Peter Norvig, "Design Patterns in Dynamic Languages" (1996);
Joshua Kerievsky, *Refactoring to Patterns*.

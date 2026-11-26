# Refactoring Steps

## Before (Python)

```python
def shipping_cost(order):
    if order.country == "DE":
        return 4.90 if order.total < 50 else 0
    elif order.country == "FR":
        return 5.50 + 0.5 * order.weight_kg
    elif order.country == "US":
        return ups_rate(order.weight_kg, order.zip)
    else:
        return 15.00

def delivery_days(order):
    if order.country == "DE": return 2
    elif order.country == "FR": return 3
    elif order.country == "US": return 7
    else: return 10
```
Two switches on `country`; a new country edits both (and the ones in invoicing and customs you haven't found yet).

## Step 1: pin behaviour

```python
@pytest.mark.parametrize("country,total,weight,expected", [("DE", 40, 1, 4.90), ("DE", 60, 1, 0), ("FR", 10, 2, 6.50), ("XX", 10, 1, 15.00)])
def test_shipping_cost(country, total, weight, expected): ...
```

## Step 2: interface covering what varies together

```python
class ShippingPolicy(Protocol):
    def cost(self, order: Order) -> Decimal: ...
    def delivery_days(self, order: Order) -> int: ...
```

## Step 3: extract one variant at a time

```python
class GermanyShipping:
    def cost(self, o): return Decimal("4.90") if o.total < 50 else Decimal(0)
    def delivery_days(self, o): return 2

POLICIES: dict[str, ShippingPolicy] = {"DE": GermanyShipping()}
def shipping_cost(order):
    if order.country in POLICIES: return POLICIES[order.country].cost(order)
    ...                                               # remaining branches until extracted
```
Run tests after each variant.

## Step 4: explicit default and a registry test

```python
DEFAULT = InternationalShipping()
def policy_for(country: str) -> ShippingPolicy: return POLICIES.get(country, DEFAULT)

def test_all_supported_countries_have_policies():
    assert set(SUPPORTED_COUNTRIES) <= POLICIES.keys()
```

## TypeScript version

```ts
interface ShippingPolicy { cost(o: Order): number; deliveryDays(o: Order): number }
const policies = new Map<Country, ShippingPolicy>([["DE", germany], ["FR", france], ["US", unitedStates]]);
export const policyFor = (c: Country) => policies.get(c) ?? international;
```
If `Country` is a closed union and every country must have a policy, use `Record<Country, ShippingPolicy>`: the compiler
then refuses a missing entry.

# Software Architecture & Design script cases (see tests/run_tests.sh for syntax)

# ---- Architecture styles
MC="$AR/modular-monolith-designer/scripts/module_coupling.py"
t 'module_coupling: cycle detected' 1 'MC001 [error] cycle: billing -> orders -> billing' "$MC" --root "$FX/ar/modmono_bad"
t 'module_coupling: deep import into internals' 1 "MC002 [warning] orders imports billing internals: 'billing.domain.invoice' in orders/model.py" "$MC" --root "$FX/ar/modmono_bad"
t 'module_coupling: zone of pain' 1 'MC004 [info] shared: zone of pain' "$MC" --root "$FX/ar/modmono_bad"
t 'module_coupling: metrics row' 1 'orders       2   1   3  0.75  0.00  0.25' "$MC" --root "$FX/ar/modmono_bad"
t 'module_coupling: public sub-package allowed' 1 '4 modules, 1 errors, 1 warnings' "$MC" --root "$FX/ar/modmono_bad" --public api,money
t 'module_coupling: clean TS modules with alias' 0 '3 modules, 0 errors, 0 warnings' "$MC" --root "$FX/ar/modmono_good" --prefix @/
t 'module_coupling: dot output' 0 '"orders" -> "catalog" [label="1"];' "$MC" --root "$FX/ar/modmono_good" --prefix @/ --dot
t 'module_coupling: missing root exits 2' 2 'is not a directory' "$MC" --root "$FX/ar/nope"
LR="$AR/clean-architecture-layer-reviewer/scripts/layer_rules.py"
t 'layer_rules: outward import from domain' 1 "LR001 [error] domain/order.py:3: domain imports outer layer adapters ('..adapters.persistence')" "$LR" --root "$FX/ar/layers_bad"
t 'layer_rules: application imports adapters' 1 "LR001 [error] application/place_order.py:2: application imports outer layer adapters ('adapters.web')" "$LR" --root "$FX/ar/layers_bad"
t 'layer_rules: forbidden framework in domain' 1 "LR002 [error] domain/order.py:2: domain imports forbidden package 'sqlalchemy.orm'" "$LR" --root "$FX/ar/layers_bad" --forbid domain=sqlalchemy,fastapi
t 'layer_rules: unlayered files' 1 'LR004 [info] ' "$LR" --root "$FX/ar/layers_bad"
t 'layer_rules: clean TS layers' 0 '0 errors, 0 warnings' "$LR" --root "$FX/ar/layers_good" --prefix @/ --forbid domain=@prisma,express
t 'layer_rules: strict mode skip' 1 "LR003 [warning] infrastructure/prisma-order-repository.ts:2: adapters skips application to import domain" "$LR" --root "$FX/ar/layers_good" --prefix @/ --strict
t 'layer_rules: custom layers' 0 'Layers (inner -> outer): domain (1 files) -> application (1 files) -> adapters (1 files)' "$LR" --root "$FX/ar/layers_good" --prefix @/ --layer domain --layer application --layer adapters=infrastructure
t 'layer_rules: unknown forbid layer exits 2' 2 'unknown layer' "$LR" --root "$FX/ar/layers_good" --forbid nope=x

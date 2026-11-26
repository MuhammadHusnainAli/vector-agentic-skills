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

from db import conn


def list_orders():
    return conn.execute("SELECT id, number, total FROM orders ORDER BY created_at DESC LIMIT 50")


def find_customer(tenant_id, email):
    return conn.execute(f"SELECT * FROM customers WHERE tenant_id = '{tenant_id}' AND email = %s", (email,))


def wipe_invoices():
    conn.execute("DELETE FROM invoices")


def add_order(order_id, number):
    conn.execute("INSERT INTO orders (id, number, total) VALUES (%s, %s, 0)", (order_id, number))


def customers_for_rls():
    return conn.execute("SELECT id, email FROM customers")

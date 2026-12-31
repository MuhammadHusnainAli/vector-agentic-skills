def list_orders(conn, tenant_id):
    return conn.execute("SELECT id, number FROM orders WHERE tenant_id = %s ORDER BY id LIMIT 50", (tenant_id,))


def add_order(conn, tenant_id, order_id, number):
    conn.execute("INSERT INTO orders (id, tenant_id, number) VALUES (%s, %s, %s)", (order_id, tenant_id, number))


def unrelated(conn):
    return conn.execute("SELECT 1 FROM health")

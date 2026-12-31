export async function orderById(db: Db, tenantId: string, id: string) {
  return db.query(`SELECT * FROM orders WHERE id = $1 AND tenant_id = '${tenantId}'`, [id]);
}

export async function allInvoices(db: Db) {
  return db.query("SELECT * FROM invoices JOIN orders ON orders.id = invoices.order_id");
}

CREATE TABLE orders (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  number text NOT NULL,
  total numeric NOT NULL,
  UNIQUE (number)
);

CREATE TABLE invoices (
  id uuid PRIMARY KEY,
  order_id uuid NOT NULL,
  amount numeric NOT NULL
);

CREATE TABLE customers (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  email text NOT NULL UNIQUE
);
ALTER TABLE customers ENABLE ROW LEVEL SECURITY;

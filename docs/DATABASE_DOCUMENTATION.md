# Database Documentation

## Technology and configuration

The project uses PostgreSQL and Psycopg 3. Connection settings are loaded by `database/db_connection.py` using `python-dotenv`:

```text
DB_HOST=localhost
DB_PORT=5432
DB_NAME=ecommerce
DB_USER=postgres
DB_PASSWORD=your_password
```

The repository currently contains `.env`, but `.env.example` was not present during documentation inspection. Passwords are not hardcoded in the reusable connection module.

## Schema

| Table | Purpose |
|---|---|
| `customers` | Registered ecommerce customers |
| `products` | Product catalog and stock |
| `orders` | Customer orders and payment/order status |
| `order_items` | Products and quantities belonging to each order |

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in

    CUSTOMERS {
        bigint customer_id PK
        varchar customer_name
        varchar email UK
        varchar phone
        varchar city
        varchar state
        varchar country
        date registration_date
    }
    PRODUCTS {
        bigint product_id PK
        varchar product_name
        varchar category
        numeric price
        integer stock_quantity
        timestamptz created_at
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        timestamptz order_date
        numeric total_amount
        varchar order_status
        varchar payment_status
    }
    ORDER_ITEMS {
        bigint order_item_id PK
        bigint order_id FK
        bigint product_id FK
        integer quantity
        numeric unit_price
        numeric subtotal
    }
```

`schema.sql` defines primary keys, a unique customer email, foreign keys, checks for non-negative monetary values, positive quantities, and allowed status values. Foreign-key support indexes are created for `orders.customer_id`, `order_items.order_id`, and `order_items.product_id`. Experiment-specific indexes are not created automatically.

## Data generation and loading

`generate_data.py` provides deterministic generators for customers, products, orders, and order items. It uses seeded random values, realistic Indian cities/states, categories, statuses, dates, prices, and relationships.

`seed_data.py`:

1. Applies the idempotent schema.
2. Optionally truncates and reseeds only when `--replace` is explicitly supplied.
3. Uses Psycopg `COPY` for efficient batch insertion.
4. Repairs existing orders without items.
5. Recalculates order totals from item subtotals.

Default development dataset:

| Table | Rows |
|---|---:|
| Customers | 1,000 |
| Products | 250 |
| Orders | 5,000 |
| Order items | 10,662 after repair |

The generator accepts larger configurable counts:

```powershell
.\venv\Scripts\python.exe -m database.seed_data --customers 100000 --products 10000 --orders 500000 --order-items 1000000
```

## Verification

`database/verify.py` is read-only. It reports table counts and checks for orphan orders, orphan order items, orders without items, and non-positive order totals.

```powershell
.\venv\Scripts\python.exe -m database.verify
```

## Metadata access

`database/metadata.py` reads existing indexed table/column pairs and PostgreSQL planner relation row estimates. The optimizer uses these values to avoid recommending indexes that already exist and to identify sequential scans on large relations.

## Safety

The dashboard accepts only one `SELECT`. `EXPLAIN (FORMAT JSON)` is used for estimates. Only curated benchmark cases use `EXPLAIN ANALYZE`; the benchmark transaction is read-only. Index recommendations are displayed but never executed.

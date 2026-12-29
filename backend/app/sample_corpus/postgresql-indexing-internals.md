# PostgreSQL Indexing Internals

## Index Types and When to Use Them
PostgreSQL ships with multiple index access methods tuned for different query patterns:
- **B-Tree** (default): Ideal for equality (`=`) and range (`<`, `<=`, `>`, `>=`, `BETWEEN`) predicates, as well as `ORDER BY` sorting on scalar types.
- **GIN (Generalized Inverted Index)**: Built for composite values such as `JSONB`, arrays, and full-text `tsvector` columns. Fast for reads, more expensive to update on high-churn writes.
- **GiST (Generalized Search Tree)**: Supports geometric queries, range overlap checks, and nearest-neighbor search.
- **BRIN (Block Range Index)**: Stores only min/max summaries per physical page range. Tiny storage footprint for massive append-only time-series tables correlated with physical disk order.

## Composite Indexes and the Leftmost Prefix Rule
A composite B-Tree index on `(tenant_id, created_at)` accelerates queries filtering on `tenant_id` alone or on both `(tenant_id, created_at)`. Place high-selectivity equality columns before range columns so PostgreSQL can jump directly to the narrow slice before scanning sequentially.

## Covering Indexes and Index-Only Scans
Using the `INCLUDE` clause (for example, `CREATE INDEX idx_orders_user ON orders (user_id) INCLUDE (status, total)`) attaches non-key payload columns to leaf pages. When the visibility map confirms a heap page is all-visible, PostgreSQL satisfies the query through an **index-only scan** without random heap fetches, dramatically reducing I/O.

## Diagnosing Slow Queries
Run `EXPLAIN (ANALYZE, BUFFERS)` to compare planner row estimates against actual row counts. Large misestimates signal stale statistics (fix with `ANALYZE`), while heavy `Buffers: shared read` values indicate cold cache misses or sequential scans that need a targeted index.

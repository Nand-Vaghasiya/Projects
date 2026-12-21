# QueryScope

A SQL workbench for answering a specific question. If the result stays the same, what does an index change about the work PostgreSQL performs?

![Customer order history with the sequential scan and indexed plan side by side](screen.webp)

## Start locally

Use Node.js 22.12+ and a current desktop browser. From this directory run

```sh
npm ci
npm test
npm run dev
```

Open the local URL printed by Vite. The first load runs PostgreSQL via PGlite in a browser worker and seeds 2,500 customers, 60,000 orders and 45,000 shipments. All data is generated. No server or API key is required. For a production build, run `npm run build` followed by `npm run preview`.

## Reproduce the comparison

1. Open **Customer history**. Customer 234 has 25 orders.
2. Choose **Compare plans**. Inspect the two scan paths, expand a node to compare cardinality estimates and actual rows, then open **JSON** for the underlying plan.
3. Switch to **Revenue by region** and compare again. Grouping delivered orders across all four regions does not filter on a single customer. Look for the join and the aggregate, and check whether the new index still helps.
4. Edit a query, run it with Ctrl/⌘ + Enter and export the result preview to CSV. The last 15 saved or executed queries stay in browser storage.

## What the measurements mean

- [engine.js](engine.js) uses `EXPLAIN (ANALYZE, FORMAT JSON, BUFFERS)`. Each experimental index on `(customer_id, ordered_at DESC)` exists inside a transaction that rolls back even on error.
- The plan executes the full query. The preview runs separately and returns up to 1,000 rows. Queries using volatile expressions can give different values on the second execution. Use unique column aliases.
- One run per plan is useful for inspecting choices. Browser load, warm caches and planner statistics affect timings. Index creation time is excluded. The screenshot shows a single run.
- [db.js](db.js) owns the disposable database. **Stop** or a 15-second timeout terminates the worker and rebuilds its contents. The input check is intentionally narrow and rejects even quoted semicolons. Use trusted local queries only.

The [11 tests](test.mjs) cover all five sample queries with and without the index, index selection and cleanup, failed statements, the preview limit, input checks and CSV escaping.

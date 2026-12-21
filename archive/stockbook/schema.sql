PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS balances(
    sku TEXT PRIMARY KEY, stock INTEGER NOT NULL, held INTEGER NOT NULL,
    CHECK(stock >= held AND held >= 0)
);
CREATE TABLE IF NOT EXISTS orders(
    ref TEXT PRIMARY KEY, state TEXT NOT NULL CHECK(state IN ('reserved','shipped','released'))
);
CREATE TABLE IF NOT EXISTS lines(
    ref TEXT REFERENCES orders, sku TEXT REFERENCES balances,
    qty INTEGER NOT NULL CHECK(qty>0), PRIMARY KEY(ref,sku)
);
CREATE TABLE IF NOT EXISTS events(
    token TEXT PRIMARY KEY, payload TEXT NOT NULL, result TEXT NOT NULL,
    recorded_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS movements(
    token TEXT REFERENCES events, sku TEXT REFERENCES balances,
    physical INTEGER NOT NULL, reserved INTEGER NOT NULL, PRIMARY KEY(token,sku)
);
CREATE INDEX IF NOT EXISTS movements_by_sku ON movements(sku);

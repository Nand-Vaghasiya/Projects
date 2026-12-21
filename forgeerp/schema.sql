CREATE TABLE IF NOT EXISTS product (
    sku text PRIMARY KEY, title text NOT NULL, price integer NOT NULL CHECK (price>0),
    pack integer NOT NULL CHECK (pack>0), finished boolean NOT NULL
);
CREATE TABLE IF NOT EXISTS bom (
    parent text REFERENCES product, part text REFERENCES product, units integer NOT NULL CHECK (units>0),
    PRIMARY KEY (parent, part), CHECK (parent<>part)
);
CREATE TABLE IF NOT EXISTS stock (
    sku text PRIMARY KEY REFERENCES product, qty integer NOT NULL DEFAULT 0,
    held integer NOT NULL DEFAULT 0 CHECK (held>=0 AND held<=qty)
);
CREATE TABLE IF NOT EXISTS sale (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY, customer text NOT NULL,
    sku text REFERENCES product NOT NULL, units integer NOT NULL CHECK (units>0),
    status text NOT NULL DEFAULT 'open' CHECK (status IN ('open','reserved','shipped','paid','cancelled'))
);
CREATE TABLE IF NOT EXISTS operation (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    token uuid NOT NULL UNIQUE, payload jsonb NOT NULL, sale_id integer REFERENCES sale,
    created timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE IF NOT EXISTS movement (
    op bigint REFERENCES operation, sku text REFERENCES stock, delta integer NOT NULL,
    reserved integer NOT NULL, PRIMARY KEY(op,sku)
);
-- Each transfer is balanced by construction. All amounts are whole rupees.
CREATE TABLE IF NOT EXISTS transfer (
    op bigint REFERENCES operation, debit text NOT NULL, credit text NOT NULL,
    amount bigint NOT NULL CHECK (amount>0), PRIMARY KEY(op,debit,credit), CHECK(debit<>credit)
);
INSERT INTO product VALUES
 ('AX','Axis task lamp',3200,1,true), ('AR','Arc floor lamp',5900,1,true),
 ('LX','Lux wall light',2450,1,true), ('LED','LED module',360,10,false),
 ('ARM','Alloy arm',480,5,false), ('KIT','Wiring kit',150,12,false),
 ('BSE','Steel base',610,4,false), ('DRV','Driver',240,6,false)
ON CONFLICT DO NOTHING;
INSERT INTO bom VALUES ('AX','LED',1),('AX','ARM',1),('AX','KIT',1),('AX','BSE',1),
 ('AR','LED',2),('AR','ARM',2),('AR','BSE',1),('AR','KIT',1),('AR','DRV',1),
 ('LX','LED',1),('LX','KIT',1),('LX','DRV',1)
ON CONFLICT DO NOTHING;
INSERT INTO stock(sku) SELECT sku FROM product ON CONFLICT DO NOTHING;

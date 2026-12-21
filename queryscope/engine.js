import { PGlite } from '@electric-sql/pglite';

export const examples = [
    ['Customer history', 'SELECT id, ordered_at, status, total\nFROM orders\nWHERE customer_id = 234\nORDER BY ordered_at DESC;'],
    ['Revenue by region', "SELECT c.region, count(*) AS orders, sum(o.total) AS revenue\nFROM orders o JOIN customers c ON c.id = o.customer_id\nWHERE o.status = 'delivered'\nGROUP BY c.region\nORDER BY revenue DESC;"],
    ['Late shipments', "SELECT s.carrier, count(*) AS delayed,\n       round(avg(s.delivered_on - o.ordered_at), 1) AS avg_days\nFROM shipments s JOIN orders o ON o.id = s.order_id\nWHERE s.delivered_on > o.ordered_at + 5\nGROUP BY s.carrier ORDER BY delayed DESC;"],
    ['Rolling total', "WITH daily AS (\n  SELECT ordered_at, sum(total) AS revenue FROM orders\n  GROUP BY ordered_at\n)\nSELECT *, sum(revenue) OVER (ORDER BY ordered_at ROWS\n  BETWEEN 6 PRECEDING AND CURRENT ROW) AS trailing_week\nFROM daily ORDER BY ordered_at DESC;"],
    ['Customers without orders', "SELECT c.id, c.name FROM customers c\nWHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.id)\nORDER BY c.id;"],
];

export const schema = {
    customers:['id','name','region'],
    orders:['id','customer_id','ordered_at','status','total'],
    shipments:['id','order_id','carrier','delivered_on']
};
export const volumes = [2500,60000,45000];
export async function seed() {
    const pg = new PGlite();
    await pg.exec(`
        CREATE TABLE customers (id int primary key, name text, region text);
        CREATE TABLE orders (id int primary key, customer_id int references customers(id),
           ordered_at date, status text, total numeric(10,2));
        CREATE TABLE shipments (id int primary key, order_id int unique references orders(id),
           carrier text, delivered_on date);
        INSERT INTO customers SELECT i, 'Buyer ' || i,
           (ARRAY['North','South','West','East'])[1+i%4] FROM generate_series(1,2500) i;
        INSERT INTO orders SELECT i, 1+(i*13)%2400, date '2025-01-01'+(i*23)%365,
           CASE WHEN ((i-1)/5)%4<>0 THEN 'delivered' WHEN ((i-1)/5)%12=0 THEN 'cancelled' ELSE 'open' END,
           (5000+(i*997)%105000)/100.0 FROM generate_series(1,60000) i;
        INSERT INTO shipments SELECT id, id,
           (ARRAY['Cedar','Swift','Arrow'])[1+id%3], ordered_at + 1+(id*17)%11
           FROM orders WHERE status='delivered';
        ANALYZE;
    `);
    return pg;
}

export function flatten(node, depth=0) {
    return [{depth, operation:node['Node Type'], relation:node['Relation Name'] || '',
        index:node['Index Name'], rows:node['Actual Rows'], estimate:node['Plan Rows'],
        time:node['Actual Total Time'], loops:node['Actual Loops'], cost:node['Total Cost'],
        predicate:node['Index Cond'] || node.Filter || node['Hash Cond'] || ''},
        ...(node.Plans || []).flatMap(p=>flatten(p,depth+1))];
}

// Always roll back experiments. The database lives only inside a disposable worker.
export async function execute(pg, sql, indexed=false) {
    sql=sql.trim().replace(/;$/, '').trim();
    if(!/^(select|with)\b/i.test(sql)) throw Error('Start with a SELECT or WITH query.');
    if(sql.includes(';')) throw Error('Use a single statement without embedded semicolons.');
    await pg.exec('BEGIN');
    try {
        if(indexed) await pg.exec('CREATE INDEX qs_customer_date ON orders(customer_id, ordered_at DESC)');
        const res=await pg.query('EXPLAIN (ANALYZE, FORMAT JSON, BUFFERS) '+sql);
        const plan=res.rows[0]['QUERY PLAN'][0];
        const result=await pg.query('SELECT * FROM ('+sql+'\n) AS preview LIMIT 1001');
        return {cols:result.fields.map(f=>f.name),rows:result.rows.slice(0,1000),
            clipped:result.rows.length>1000, time:plan['Execution Time'],
            planning:plan['Planning Time'], nodes:flatten(plan.Plan),raw:plan};
    } finally {
        await pg.exec('ROLLBACK');
    }
}
export function csv(data) {
    const quote=value=>{
        let s=String(value??'');
        if(typeof value==='string' && /^[\s]*[=+@-]/.test(s)) s="'"+s;
        return '"'+s.replaceAll('"','""')+'"';
    };
    return [data.cols,...data.rows.map(row=>data.cols.map(c=>row[c]))]
        .map(row=>row.map(quote).join(',')).join('\r\n');
}

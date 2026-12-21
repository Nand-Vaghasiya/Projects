import test, { after } from 'node:test';
import assert from 'node:assert/strict';
import {seed,execute,csv,examples} from './engine.js';

const db=await seed();
after(()=>db.close());
for(const [label,sql] of examples) {
    test(label+' returns consistent rows',async()=>{
        const a=await execute(db,sql);
        const b=await execute(db,sql,true);
        assert.deepEqual(a.rows,b.rows);
        assert.ok(a.nodes.length && a.rows.length);
    });
}
test('index chosen for selective lookup and removed after experiment',async()=>{
    const d=await execute(db,examples[0][1],true);
    assert.equal(d.rows.length,25);
    assert.ok(d.nodes.some(n=>n.index==='qs_customer_date'));
    assert.equal((await db.query("SELECT to_regclass('qs_customer_date') AS name")).rows[0].name,null);
});
test('invalid SQL rolls back temporary index',async()=>{
    await assert.rejects(execute(db,'SELECT invalid_column FROM orders',true));
    await execute(db,'SELECT 1',true);
});
test('bounded preview',async()=>{
    const d=await execute(db,'SELECT id FROM orders');
    assert.equal(d.rows.length,1000);assert.ok(d.clipped);
});
test('disallow multi-statement input',()=>assert.rejects(execute(db,'SELECT 1;SELECT 2')));
test('disallow direct writes',()=>assert.rejects(execute(db,'DELETE FROM orders')));
test('CSV quotes commas, quotes, and spreadsheet formulas',()=>{
    assert.equal(csv({cols:['a'],rows:[{a:'a,"b'},{a:'=4'}]}),'"a"\r\n"a,""b"\r\n"\'=4"');
});

import assert from 'node:assert/strict';
import {solve,greedy} from './solver.mjs';

// Independent oracle: enumerate every feasible allocation, including partial ones.
function oracle(a,b,c) {
  let best = [-1,Infinity];
  function visit(k,count,cost) {
    if (k === a.length*b.length) {
      if (count>best[0] || (count===best[0] && cost<best[1])) best = [count,cost];
      return;
    }
    const i=Math.floor(k/b.length), j=k%b.length;
    const cap = c[i][j]===null ? 0 : Math.min(a[i],b[j]);
    for(let q=0;q<=cap;q++) {
      a[i]-=q; b[j]-=q;
      visit(k+1,count+q,cost+q*c[i][j]);
      a[i]+=q; b[j]+=q;
    }
  }
  visit(0,0,0);
  return best;
}
function check(a,b,c) {
  const {shipped,cost,matrix,unmet}=solve(a,b,c);
  assert.deepEqual([shipped,cost],oracle(a,b,c));
  let total=0;
  matrix.forEach((row,i)=>{
    assert.ok(row.reduce((s,q)=>s+q,0)<=a[i]);
    row.forEach((q,j)=>{
      assert.ok(q>=0 && Number.isInteger(q) && (!q || c[i][j]!==null));
      total+=q*c[i][j];
    });
  });
  assert.equal(total,cost);
  assert.equal(shipped,b.reduce((s,q,j)=>s+q-unmet[j],0));
  unmet.forEach((x,j)=>assert.ok(x>=0 && x===b[j]-matrix.reduce((s,r)=>s+r[j],0)));
}
for (let i=0;i<3**8;i++) {
  const [a,b,c,d,...rates]=Array.from({length:8},(_,k)=>Math.floor(i/3**k)%3);
  const r=rates.map(x=>[null,0,3][x]);
  check([a,b],[c,d],[r.slice(0,2),r.slice(2)]);
}
let seed=2026;
function random(n){seed=(Math.imul(1664525,seed)+1013904223)>>>0;return Math.floor(seed*n/2**32)}
const triple=fn=>Array.from({length:3},fn);
for(let i=0;i<500;i++) check(triple(()=>random(4)),triple(()=>random(4)),
  triple(()=>triple(()=>random(4)===0?null:random(20))));
const example=[[10,10],[10,10],[[1,2],[2,20]]];
assert.equal(solve(...example).cost,40);
assert.equal(greedy(...example).cost,210);
assert.throws(()=>solve([1],[-1],[[1]]));
assert.throws(()=>solve([1],[1],[[1.2]]));
console.log('6,561 exhaustive 2x2 inputs and 500 seeded 3x3 inputs match the oracle.');

// Maximize shipped quantity, then minimize total cost for that quantity.
// null disables a lane. Integers keep residual capacities and money exact.
export function solve(stock, demand, costs) {
  const m = stock.length, n = demand.length;
  const valid = q => Number.isSafeInteger(q) && q >= 0 && q <= 10000;
  if (!m || !n || m > 20 || n > 20 || ![...stock, ...demand].every(valid) ||
      costs.length !== m || costs.some(row => row.length !== n ||
      row.some(c => c !== null && !valid(c)))) throw new RangeError('Invalid transport matrix');

  const src = m + n, sink = src + 1;
  const graph = Array.from({length: sink + 1}, () => []);
  function edge(u, v, cap, rate) {
    const a = {to: v, cap, rate, rev: graph[v].length};
    const b = {to: u, cap: 0, rate: -rate, rev: graph[u].length};
    graph[u].push(a);
    graph[v].push(b);
    return b; // Reverse capacity tracks the final net flow on this lane.
  }
  stock.forEach((qty,i) => edge(src,i,qty,0));
  demand.forEach((qty,j) => edge(m+j,sink,qty,0));
  const lanes = costs.map((row,i) => row.map((c,j) =>
    c === null ? null : edge(i,m+j,Math.min(stock[i],demand[j]),c)));
  let shipped = 0, cost = 0;
  while (true) {
    // Bellman-Ford accepts the negative-cost reverse edges used for reallocation.
    const dist = graph.map(() => Infinity), prev = [];
    dist[src] = 0;
    for (let step = 1; step < graph.length; step++) {
      let changed = false;
      graph.forEach((edges,u) => {
        for (const e of edges) {
          if (e.cap && dist[u]+e.rate < dist[e.to]) {
            dist[e.to] = dist[u]+e.rate;
            prev[e.to] = [u,e];
            changed = true;
          }
        }
      });
      if (!changed) break;
    }
    if (!prev[sink]) break;
    const path = [];
    for (let v = sink; v !== src;) {
      const [u,e] = prev[v];
      path.push(e);
      v = u;
    }
    const delta = Math.min(...path.map(e => e.cap));
    for (const e of path) {
      e.cap -= delta;
      graph[e.to][e.rev].cap += delta;
    }
    cost += delta * dist[sink];
    shipped += delta;
  }
  const matrix = lanes.map(row => row.map(reverse => reverse?.cap ?? 0));
  const unmet = demand.map((qty,j) => qty - matrix.reduce((s,r) => s+r[j],0));
  return {matrix, cost, shipped, unmet};
}

export function greedy(stock,demand,costs) {
  const a = stock.slice(), b = demand.slice();
  let cost = 0, shipped = 0;
  const edges = costs.flatMap((row,i) => row.map((rate,j) => ({i,j,rate})));
  for (const {i,j,rate} of edges.filter(e => e.rate !== null).sort((x,y) => x.rate-y.rate)) {
    const q = Math.min(a[i],b[j]);
    a[i] -= q;
    b[j] -= q;
    shipped += q;
    cost += q * rate;
  }
  return {cost,shipped};
}

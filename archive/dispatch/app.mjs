import {solve,greedy} from './solver.mjs';
const $ = id => document.getElementById(id);
const sources = ['Surat','Vadodara','Rajkot'], destinations=['Bharuch','Anand','Vapi'];
const money = x => '₹'+x.toLocaleString('en-IN');
const rates = [[6,9,18],[7,26,28],[19,12,8]];
const scenarios = [
  [[55,40,35],[40,50,40],rates],
  [[25,35,30],[40,50,40],rates],
  [[55,40,35],[40,50,40],[[6,null,18],...rates.slice(1)]]
];
let current=0, csv='';
function field(id,value,label,qty=false) {
  return '<td><input aria-label="'+label+'" type="number" step="1" min="0" max="10000" id="'+id+
    '" value="'+(value??'')+'" '+(qty?'required class="qty"':'placeholder="Off"')+'></td>';
}
function load(index) {
  current=index;
  const [a,b,c]=scenarios[index];
  document.querySelectorAll('[data-id]').forEach(el=>el.setAttribute('aria-pressed',Number(el.dataset.id)===index));
  $('matrix').innerHTML='<table><thead><tr><th>From</th><th>Stock</th>'+destinations.map(d=>'<th>'+d+'</th>').join('')+
    '</tr></thead><tbody>'+sources.map((s,i)=>'<tr><th>'+s+'</th>'+field('s'+i,a[i],s+' stock',true)+
    destinations.map((d,j)=>field('c'+i+j,c[i][j],s+' to '+d+' rate')).join('')+'</tr>').join('')+
    '<tr><th>Demand</th><td></td>'+destinations.map((d,j)=>field('d'+j,b[j],d+' demand',true)).join('')+'</tr></tbody></table>';
  update();
}
function chart(matrix,stock,demand,unmet) {
  const out=matrix.map(row=>row.reduce((x,y)=>x+y,0)), max=Math.max(1,...matrix.flat());
  const y=i=>37+i*77;
  const lines=matrix.flatMap((row,i)=>row.map((q,j)=>q?
    '<path d="M104 '+y(i)+' C215 '+y(i)+' 275 '+y(j)+' 388 '+y(j)+'" fill="none" stroke="'+
    ['#078979','#7b63bd','#ce7828'][i]+'" opacity=".8" stroke-width="'+(2+19*q/max)+'"><title>'+
    sources[i]+' to '+destinations[j]+', '+q+' units</title></path>':'')).join('');
  function node(x,i,name,amount,anchor){
    return '<circle cx="'+x+'" cy="'+y(i)+'" r="5" fill="#163b35"/><text text-anchor="'+anchor+'" x="'+(x===104?0:492)+
      '" y="'+(y(i)-4)+'" font-weight="650">'+name+'</text><text text-anchor="'+anchor+'" x="'+(x===104?0:492)+'" y="'+(y(i)+17)+'">'+amount+'</text>';
  }
  return '<svg role="img" aria-label="Allocation diagram. Exact units in shipment detail." viewBox="0 0 492 226">'+lines+
    sources.map((s,i)=>node(104,i,s,out[i]+' / '+stock[i],'start')).join('')+
    destinations.map((d,j)=>node(388,j,d,(demand[j]-unmet[j])+' / '+demand[j],'end')).join('')+'</svg>';
}
function update(){
  const valid=[...$('matrix').querySelectorAll('input')].every(e=>e.validity.valid);
  $('error').textContent=valid?'':'Use whole units from 0 to 10,000. Stock and demand are required.';
  $('export').disabled=!valid;
  if(!valid){
    for(const key of ['chart','metrics','detail','decision']) $(key).replaceChildren();
    return;
  }
  const stock=sources.map((_,i)=>+$('s'+i).value), demand=destinations.map((_,i)=>+$('d'+i).value);
  const costs=sources.map((_,i)=>destinations.map((_,j)=>{
    const v=$('c'+i+j).value;
    return v===''?null:+v;
  }));
  const best=solve(stock,demand,costs), baseline=greedy(stock,demand,costs);
  const equal=best.shipped===baseline.shipped, savings=baseline.cost-best.cost;
  const total=demand.reduce((a,b)=>a+b,0);
  const metrics=[['Units shipped',best.shipped+' / '+total],['Unfilled units',total-best.shipped],
    ['Freight cost',money(best.cost)],equal?['Savings vs. greedy',money(savings)]:['Extra units vs. greedy',best.shipped-baseline.shipped]];
  $('metrics').innerHTML=metrics.map(([key,v])=>'<div class="metric"><span>'+key+'</span><strong>'+v+'</strong></div>').join('');
  $('chart').innerHTML=chart(best.matrix,stock,demand,best.unmet);
  const rows=[];
  best.matrix.forEach((row,i)=>row.forEach((q,j)=>{
    if(q) rows.push([sources[i],destinations[j],q,costs[i][j],q*costs[i][j]]);
  }));
  csv=[['Warehouse','Destination','Units','Rate_INR','Total_INR'],...rows].map(r=>r.join(',')).join('\r\n');
  $('detail').innerHTML=rows.length?'<table><thead><tr><th>Warehouse</th><th>To</th><th>Units</th><th>Rate</th><th>Cost</th></tr></thead><tbody>'+
    rows.map(([s,d,q,r,c])=>'<tr><td>'+s+'</td><td>'+d+'</td><td>'+q+'</td><td>'+money(r)+'</td><td>'+money(c)+'</td></tr>').join('')+
    '</tbody></table>':'<p>No units can be dispatched under these constraints.</p>';
  const gaps=best.unmet.map((q,i)=>q?destinations[i]+' ('+q+')':'').filter(Boolean);
  $('decision').textContent='Cheapest-first routing ships '+baseline.shipped+' units for '+money(baseline.cost)+'. '+
    (equal?(savings?'Reallocating stock saves '+money(savings)+' at the same volume.':'Both plans cost the same.'):'Costs differ because the plans ship different quantities.')+
    (gaps.length?' Unfilled demand at '+gaps.join(', ')+'.':'');
}
$('export').onclick=()=>{
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));
  a.download='dispatch.csv';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
$('matrix').oninput=()=>{document.querySelectorAll('[data-id]').forEach(b=>b.setAttribute('aria-pressed','false'));update()};
$('reset').onclick=()=>load(current);
document.querySelectorAll('[data-id]').forEach(btn=>btn.onclick=()=>load(+btn.dataset.id));
load(0);

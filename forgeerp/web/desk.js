const $ = id => document.getElementById(id);
const esc = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const rupees = n => '₹' + n.toLocaleString('en-IN');
const ref = id => 'SO-' + String(id).padStart(4,'0');
const sum = (rows,fn) => rows.reduce((a,x)=>a+fn(x),0);
const stateNames = {open:'Open',reserved:'Reserved',shipped:'Shipped',paid:'Paid',cancelled:'Cancelled'};
const labels = {opening:'Opening balance', create:'Order created', receive:'Parts received',
    build:'Assembly completed', reserve:'Stock reserved', ship:'Shipment invoiced', pay:'Payment received',
    cancel:'Order cancelled'};
let data, current=1, tab=0, busy=false, retry;
const item = row => data.products[row.sku];
const total = row => item(row).price * row.units;
const stage = o => o.status!=='open' ? stateNames[o.status] : o.spend ? 'Buy parts' : o.build ? 'Assemble' : 'In stock';
const badge = o => '<span class="tag '+(o.spend?'warn':o.build?'build':o.status)+'">'+stage(o)+'</span>';
function table(cols,rows){
    return '<div class="scroll"><table><thead><tr>'+cols.map(x=>'<th>'+x+'</th>').join('')+
        '</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
}
function render(){
    const active=data.orders.filter(o=>['open','reserved'].includes(o.status));
    const issues=data.errors.length || data.ledger!==data.value;
    $('stats').innerHTML=[
        ['Orders in progress',active.length,rupees(sum(active,total))+' in orders'],
        ['Ready to reserve',active.filter(o=>!o.build && o.status==='open').length,'Finished stock available'],
        ['To collect',rupees(sum(data.orders.filter(o=>o.status==='shipped'),total)),'Shipped and unpaid'],
        ['Inventory value',rupees(data.value),issues?'Check balances':'✓ Stock reconciled']
    ].map(([label,n,hint])=>'<div><span>'+label+'</span><b>'+n+'</b><small>'+hint+'</small></div>').join('');
    $('desk').hidden=tab!==0;
    $('other').hidden=tab===0;
    $('title').textContent=['Order desk','Inventory','General journal'][tab];
    document.querySelectorAll('nav button').forEach((b,i)=>b.classList.toggle('on',tab===i));
    if(!tab) return showOrders();
    if(tab===1){
        $('other').innerHTML='<article><h2>Available stock</h2>'+
            table(['Product','Code','On hand','Reserved','Free','Pack','Unit cost','Value'],
                Object.values(data.products).map(p=>[p.title,p.sku,p.qty,p.held,p.free,p.pack,rupees(p.cost),rupees(p.qty*p.cost)]))+
            '<p>Stock at cost '+rupees(data.value)+' · Ledger '+rupees(data.ledger)+
            (issues?' · Review '+data.errors.map(e=>e.sku).join(', '):' · All balances agree')+'</p></article>'+
            '<article><h2>Stock movements</h2>'+table(['Item','Entry','Quantity Δ','Held Δ'],
                data.movements.map(m=>[item(m).title,'#'+m.op,m.delta,m.reserved]))+'</article>';
    }else{
        const balance={};
        for(const t of data.journal){
            balance[t.debit]=(balance[t.debit]||0)+t.amount;
            balance[t.credit]=(balance[t.credit]||0)-t.amount;
        }
        const link=new Map(data.history.map(h=>[h.id,h]));
        $('other').innerHTML='<article><h2>Trial balance</h2>'+table(['Account','Debit','Credit'],
            Object.entries(balance).map(([k,v])=>[k,v>0?rupees(v):'—',v<0?rupees(-v):'—']))+'</article>'+
            '<article><div class="row"><h2>Journal entries</h2><button id="csv">Export CSV ↓</button></div>'+
            table(['Entry','Order','Event','Debit','Credit','Amount'],data.journal.map(t=>{
                const h=link.get(t.op);
                return ['#'+t.op,h.sale_id?ref(h.sale_id):'—',labels[h.action],t.debit,t.credit,rupees(t.amount)];
            }))+'</article>';
        $('csv').onclick=()=>{
            const lines=['Entry,Debit,Credit,Amount (INR)', ...data.journal.map(t=>[t.op,t.debit,t.credit,t.amount].join(','))];
            const a=document.createElement('a');
            a.href=URL.createObjectURL(new Blob([lines.join('\r\n')],{type:'text/csv'}));
            a.download='journal.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),500);
        };
    }
}
function showOrders(){
    const q=$('search').value.toLowerCase().trim(), status=$('filter').value;
    const rows=data.orders.filter(o=>(!status||o.status===status)&&
        [o.customer,ref(o.id),item(o).title].join(' ').toLowerCase().includes(q));
    const selected=rows.find(o=>o.id===current)||rows[0];
    current=selected?.id;
    $('queue').innerHTML=rows.map(o=>`
        <button class="ticket ${o===selected?'selected':''}" data-id="${o.id}">
          <span class="row"><small>${ref(o.id)}</small>${badge(o)}</span>
          <b>${esc(o.customer)}</b>
          <span class="row"><span>${o.units} × ${item(o).title}</span><strong>${rupees(total(o))}</strong></span>
        </button>`).join('')||'<p>No matching orders.</p>';
    $('detail').innerHTML=selected?detail(selected):'Clear filters to see more orders.';
}
function detail(o){
    const p=item(o), action=o.status==='open'?(o.spend?'receive':o.build?'build':'reserve'):
        ({reserved:'ship',shipped:'pay'})[o.status];
    const names={receive:'Receive parts · '+rupees(o.spend), build:'Assemble '+o.build+' units',
        reserve:'Reserve '+o.units+' units',ship:'Ship & invoice',pay:'Record payment'};
    let breakdown='';
    if(o.build){
        breakdown='<h3>Material requirements</h3>'+
          table(['Component','Needed','Free','Pack','Buy','Cost'],o.parts.map(l=>[item(l).title,l.demand,item(l).free,
            item(l).pack,l.buy?'<strong class="orange">+'+l.buy+'</strong>':'—',l.buy?rupees(l.value):'—']))+
          '<p>Purchase quantities round up to full supplier packs. Free stock is shared across open orders.</p>';
    }else if(['shipped','paid'].includes(o.status)){
        breakdown='<h3>Invoice · INV-'+o.id+'</h3>'+table(['Description','Quantity','Rate','Subtotal'],
            [[p.title,o.units,rupees(p.price),rupees(total(o))]])+'<p>Outstanding &nbsp; '+rupees(o.status==='paid'?0:total(o))+'</p>';
    }
    const timeline=data.history.filter(h=>h.sale_id===o.id);
    return `<div class="row"><small>${ref(o.id)} &nbsp; / &nbsp; ${p.sku}</small>${badge(o)}</div>
        <div class="row"><h2>${esc(o.customer)}</h2><h2>${rupees(total(o))}</h2></div>
        <div class="product">${o.units} × ${p.title} &nbsp; · &nbsp; ${rupees(p.price)} each</div>
        <div class="flow">${['Ordered','Reserved','Shipped','Paid'].map((s,i)=>'<span class="'+
            (i<=['open','reserved','shipped','paid'].indexOf(o.status)?'done':'')+'">'+s+'</span>').join('')}</div>
        <div class="sheet"><div>Free units<b>${p.free}</b></div><div>To assemble<b>${o.build}</b></div>
        <div>Parts to buy<b>${rupees(o.spend)}</b></div><div>Gross margin<b>${rupees(total(o)-p.cost*o.units)}</b></div></div>
        ${breakdown}
        <div class="actions">${action?'<button class="primary" data-action="'+action+'">'+names[action]+' →</button>':''}
        ${['open','reserved'].includes(o.status)?'<button data-action="cancel">Cancel order</button>':''}</div>
        <h3>Order history</h3>${timeline.map(h=>'<p>#'+h.id+' &nbsp; '+labels[h.action]+' · '+
        new Date(h.created).toLocaleString('en-IN')+'</p>').join('')||'<p>Opening order · No movements yet</p>'}`;
}
async function refresh(){
    const r=await fetch('/api/desk');
    if(!r.ok) throw Error('Could not refresh. Check the server connection.');
    data=await r.json();
    $('product').innerHTML=Object.values(data.products).filter(p=>p.finished)
        .map(p=>'<option value="'+p.sku+'">'+p.title+'</option>').join('');
    render();
}
async function send(body){
    if(busy)return;
    busy=true;
    $('msg').textContent='Saving…';
    const key=JSON.stringify(body);
    if(retry?.key!==key)retry={key,token:crypto.randomUUID()};
    try{
        const r=await fetch('/api/commands',{method:'POST',headers:{'Content-Type':'application/json'},
            body:JSON.stringify({...body,token:retry.token})});
        const result=await r.json();
        if(!r.ok)throw Error(typeof result.detail==='string'?result.detail:'Check the customer and quantity.');
        current=result.order; tab=0;
        $('search').value=$('filter').value='';
        $('msg').textContent=ref(current)+' · '+labels[body.action];
        retry=null;
    }catch(e){$('msg').textContent=e.message;}
    finally{busy=false;await refresh().catch(showError);}
}
function showError(e){$('msg').textContent=e.message;}
$('queue').onclick=e=>{
    const b=e.target.closest('[data-id]');
    if(b){current=Number(b.dataset.id);showOrders();}
};
$('detail').onclick=e=>{
    const action=e.target.dataset.action;
    if(!action||busy)return;
    if(action==='cancel'&&!confirm('Cancel '+ref(current)+' and release any reservation?'))return;
    const body={order:current,action};
    if(action==='receive')body.quote=data.orders.find(o=>o.id===current).spend;
    send(body);
};
$('search').oninput=$('filter').onchange=showOrders;
document.querySelectorAll('nav button').forEach((b,i)=>b.onclick=()=>{if(data){tab=i;render();}});
$('refresh').onclick=()=>refresh().catch(showError);
$('new').onclick=()=>{if(data)$('create').showModal();};
$('close').onclick=()=>$('create').close();
$('form').onsubmit=e=>{
    e.preventDefault();
    const body=Object.fromEntries(new FormData(e.target));
    body.units=Number(body.units);
    $('create').close();e.target.reset();send({action:'create',...body});
};
refresh().catch(showError);

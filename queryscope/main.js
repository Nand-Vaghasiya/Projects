import { basicSetup } from 'codemirror';
import { EditorView } from '@codemirror/view';
import { sql, PostgreSQL } from '@codemirror/lang-sql';
import { oneDark } from '@codemirror/theme-one-dark';
import { examples, schema, volumes, csv } from './engine.js';

const $ = id => document.getElementById(id);
const esc = v => String(v).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const pretty = v => v==null?'NULL':typeof v==='object'?JSON.stringify(v):String(v);
const editor = new EditorView({doc:examples[0][1],parent:$('editor'),extensions:[
    basicSetup, oneDark, sql({dialect:PostgreSQL,schema}), EditorView.lineWrapping,
    EditorView.updateListener.of(update=>{if(update.docChanged){$('examples').value='-1';$('msg').textContent="SQL changed. Run to refresh the results.";}}),
]});
let worker, ready=false, busy=false, timer, result, pair, page=0, tab='rows', pending;
let history=JSON.parse(localStorage.getItem('qs.history')||'[]');
function setSQL(value) {
    editor.dispatch({changes:{from:0,to:editor.state.doc.length,insert:value}});
    $('examples').value=String(examples.findIndex(e=>e[1]===value));
    $('msg').textContent='SQL changed. Run to refresh the results.';
    pair=null; result=null; page=0; show('rows');
}
$('examples').add(new Option('Custom SQL','-1'));
examples.forEach(([name],i)=>$('examples').add(new Option(name,i)));
$('examples').value='0';
$('examples').onchange=e=>{if(e.target.value!=='-1') setSQL(examples[e.target.value][1]);};
$('tables').innerHTML=Object.entries(schema).map(([name,cols],i)=>
    '<details open><summary>'+name+'<small>'+volumes[i].toLocaleString('en')+'</small></summary>'+
    cols.map(col=>'<button data-col="'+col+'">'+(col==='id'?'◆ ':col.endsWith('_id')?'↳ ':'· ')+col+'</button>').join('')+'</details>').join('');
$('tables').onclick=e=>{
    const name=e.target.dataset.col;
    if(name){editor.dispatch(editor.state.replaceSelection(name));editor.focus();}
};
function historyList(){
    $('history').replaceChildren();
    history.forEach((q,i)=>{
        const b=document.createElement('button');b.title=q;b.textContent=q.replace(/\s+/g,' ').slice(0,42);
        b.onclick=()=>setSQL(history[i]);$('history').append(b);
    });
    if(!history.length)$('history').textContent='Run or save a query.';
}
function save(q){
    history=[q,...history.filter(old=>old!==q)].slice(0,15);
    localStorage.setItem('qs.history',JSON.stringify(history));historyList();
}
$('save').onclick=()=>save(editor.state.doc.toString());
function controls(){
    $('run').disabled=$('compare').disabled=!ready||busy;
    $('cancel').disabled=!busy;
    $('status').textContent=!ready?'Loading database…':busy?'Running…':'● PostgreSQL · local';
}
function boot(auto=false){
    if(worker)worker.terminate();
    clearTimeout(timer);
    if(pending)pending.reject(Error('Query stopped. The database has been reset.'));
    pending=null;ready=false;busy=false;controls();
    worker=new Worker(new URL('./db.js',import.meta.url),{type:'module'});
    worker.onmessage=({data})=>{
        if(data.ready){ ready=true; controls(); if(auto)run(true); return; }
        const p=pending;pending=null; clearTimeout(timer);
        if(data.error){
            if(p)p.reject(Error(data.error));else $('msg').textContent=data.error;
        } else p?.resolve(data.result);
    };
    worker.onerror=e=>{ $('msg').textContent=e.message || 'Database worker failed. Reset to try again.'; };
}
function query(sql,indexed){
    return new Promise((resolve,reject)=>{
        pending={resolve,reject};timer=setTimeout(()=>boot(),15000);worker.postMessage({sql,indexed});
    });
}
async function run(both=false){
    if(busy||!ready)return;
    const q=editor.state.doc.toString();
    busy=true;controls();result=null;pair=null;page=0;show('rows');$('msg').textContent='Executing…';
    try {
        if(both){pair=[await query(q,false),await query(q,true)];result=pair[1];}
        else result=await query(q,$('idx').checked);
        save(q);
        $('msg').textContent=result.rows.length+(result.clipped?'+':'')+' rows  ·  '+result.time+' ms execution  ·  '+result.planning+' ms planning';
        show(both?'diff':'rows');
    }catch(e){$('msg').textContent=e.message;}
    finally{busy=false;controls();}
}
function tree(data) {
    return data.nodes.map(n=>'<details class="node" style="margin-left:'+Math.min(8,n.depth)*15+'px"><summary><b>'+
        esc(n.operation)+'</b> '+esc(n.relation)+'<small>'+n.time+' ms</small></summary>'+
        '<p>'+n.rows+' actual rows / '+n.estimate+' estimated · '+n.loops+' loops · '+n.cost+' cost</p><code>'+
        esc(n.index||'')+' '+esc(n.predicate)+'</code></details>').join('');
}
function table(){
    const count=Math.ceil(result.rows.length/25)||1;
    return '<div class="page"><button id="prev" '+(page===0?'disabled':'')+'>←</button> Page '+(page+1)+' of '+count+
        ' <button id="next" '+(page+1>=count?'disabled':'')+'>→</button> '+(result.clipped?'First 1,000 rows only':'')+
        '</div><table><thead><tr>'+result.cols.map(c=>'<th>'+esc(c)+'</th>').join('')+'</tr></thead><tbody>'+
        result.rows.slice(page*25,page*25+25).map(row=>'<tr>'+result.cols.map(c=>'<td>'+esc(pretty(row[c]))+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
}
function show(view){
    tab=view;$('export').disabled=!result;
    for(const b of document.querySelectorAll('[data-view]')) b.classList.toggle('selected',b.dataset.view===view);
    let html='';
    if(view==='schema')html='<div class="rel">'+Object.entries(schema).map(([n,cols])=>
        '<div><strong>'+n+'</strong>'+cols.map(c=>'<p>'+c+(c==='id'?' · PK':c.endsWith('_id')?' · FK':'')+'</p>').join('')+'</div>').join('<span>1 → N</span>').replace(/<span>1 → N<\/span>(?=<div><strong>shipments)/,'<span>1 → 0..1</span>')+'</div>';
    else if(!result)html='<p>Run a query to inspect the result.</p>';
    else if(view==='rows')html=table();
    else if(view==='json')html='<pre>'+esc(JSON.stringify(result.raw,null,2))+'</pre>';
    else if(view==='nodes')html=tree(result);
    else if(pair){
        const max=Math.max(.001,...pair.map(p=>p.time));
        html='<div class="diff">'+pair.map((d,i)=>'<section><h3>'+(i?'With index':'Baseline')+
            '<strong>'+d.time+' ms</strong></h3><div class="bar"><i style="width:'+Math.max(1,d.time/max*100)+'%"></i></div>'+tree(d)+'</section>').join('')+
            '</div><p>One execution per plan. Cache warmth and browser load affect timings. Expand a node to see estimates and predicates.</p>';
    } else html='<p>Select Compare plans to rerun this query with and without the index.</p>';
    $('content').innerHTML=html;
    if($('prev'))$('prev').onclick=()=>{page--;show('rows');};
    if($('next'))$('next').onclick=()=>{page++;show('rows');};
}
$('tabs').onclick=e=>{if(e.target.dataset.view)show(e.target.dataset.view);};
$('export').onclick=()=>{
    const a=document.createElement('a');a.download='query.csv';
    a.href=URL.createObjectURL(new Blob([csv(result)],{type:'text/csv'}));a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
$('run').onclick=()=>run(); $('compare').onclick=()=>run(true);
$('reset').onclick=()=>{result=pair=null;show('rows');$('msg').textContent='Resetting…';boot();};
$('cancel').onclick=()=>boot();
document.addEventListener('keydown',e=>{if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();run();}});
historyList();boot(true);

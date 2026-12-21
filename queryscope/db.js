import { seed, execute } from './engine.js';
const db=seed();
db.then(()=>postMessage({ready:true})).catch(err=>postMessage({error:err.message}));
onmessage=async ({data})=>{
    try { postMessage({result:await execute(await db,data.sql,data.indexed)}); }
    catch(e){ postMessage({error:e.message}); }
};

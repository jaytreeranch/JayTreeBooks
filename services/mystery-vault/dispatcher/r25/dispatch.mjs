// R25 bounded internal dispatcher. No public customer admission or real stock.
const valid=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
const hash=async s=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s))),x=>x.toString(16).padStart(2,'0')).join('');
const equal=(a,b)=>{if(!valid(a)||!valid(b))return false;let r=0;for(let i=0;i<64;i++)r|=a.charCodeAt(i)^b.charCodeAt(i);return r===0};
const reply=(x,status=200)=>Response.json(x,{status,headers:{'Cache-Control':'no-store','X-Robots-Tag':'noindex, nofollow'}});
const scope="EXISTS(SELECT 1 FROM r25_dispatch_scope q WHERE q.id=r20_outbox.id)";
const details="SELECT o.id,o.identity,o.attempts,o.state,a.tier,a.story_hash,a.dossier_hash,s.product,s.percent,s.code FROM r20_outbox o JOIN r25_dispatch_scope q ON q.id=o.id JOIN r20_awards a ON a.identity=o.identity LEFT JOIN r20_stock s ON s.id=a.stock_id WHERE o.id=?";
export async function dispatch(request,env){
 try{
  const h=request.headers.get('Authorization')||'';
  if(request.method!=='POST'||!h.startsWith('Bearer ')||!valid(h.slice(7))||Math.floor(Date.now()/1000)>=Number(env.DISPATCH_EXPIRES||0)||!equal(await hash(h.slice(7)),env.DISPATCH_HASH))return reply({error:'NOT_FOUND'},404);
  const len=Number(request.headers.get('Content-Length')||0);
  if(len<=0||len>1024||request.headers.get('Content-Type')?.split(';')[0]!=='application/json')return reply({error:'BODY'},400);
  const b=await request.json(),db=env.VAULT_DB,path=new URL(request.url).pathname;
  if(!b||typeof b!=='object'||Array.isArray(b))return reply({error:'BODY'},400);
  const gate=await db.prepare('SELECT release_open FROM campaign_gate WHERE id=1').first();
  if(!gate||gate.release_open!==0)return reply({error:'GATE'},409);
  if(path==='/dispatch/claim'){
   if(Object.keys(b).length)return reply({error:'BODY'},400);
   const r=await db.prepare("UPDATE r20_outbox SET state='sending',attempts=attempts+1 WHERE id=(SELECT o.id FROM r20_outbox o JOIN r25_dispatch_scope q ON q.id=o.id WHERE o.kind='reward' AND o.state='pending' ORDER BY o.id LIMIT 1) AND state='pending' RETURNING id").first();
   return reply({job:r?await db.prepare(details).bind(r.id).first():null,qaOnly:true});
  }
  if(path==='/dispatch/reconcile'){
   if(Object.keys(b).length)return reply({error:'BODY'},400);
   const rows=await db.prepare("SELECT id FROM r20_outbox WHERE state='sending' AND "+scope+" ORDER BY id").all();
   return reply({jobs:await Promise.all(rows.results.map(r=>db.prepare(details).bind(r.id).first())),qaOnly:true});
  }
  if(path==='/dispatch/settle'){
   if(typeof b.id!=='string'||!/^award:[0-9a-f]{64}$/.test(b.id)||!['sent','uncertain'].includes(b.state))return reply({error:'BODY'},400);
   if(b.state==='sent'&&b.receipt!=='r25-inbox-'+b.id.slice(6))return reply({error:'RECEIPT'},400);
   const r=await db.prepare("UPDATE r20_outbox SET state=?,receipt=? WHERE id=? AND kind='reward' AND state='sending' AND "+scope).bind(b.state,b.state==='sent'?b.receipt:null,b.id).run();
   if(r.meta.changes===1)return reply({state:b.state,qaOnly:true});
   const prior=await db.prepare("SELECT state,receipt FROM r20_outbox WHERE id=? AND "+scope).bind(b.id).first();
   if(prior?.state===b.state&&prior.receipt===(b.state==='sent'?b.receipt:null))return reply({state:b.state,qaOnly:true,replay:true});
   return reply({error:'CLAIM'},409);
  }
  return reply({error:'NOT_FOUND'},404);
 }catch{return reply({error:'UNAVAILABLE'},503)}
}

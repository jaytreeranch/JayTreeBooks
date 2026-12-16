import {unpack,digest,drain,openInventory,render} from './cloud-delivery.mjs';
const giftHash='eb956562cd2347b2112077582a1bdaf3c0b07c32f1733913fad21e9a5db31e9f';
const sender='JayTree Books <vault@rewards.jaytreebooks.com>';
const support='jaytreebooks@gmail.com';
const check=b=>{if(!b)throw Error('cloud delivery unavailable')};
export async function transmit(key,message,id,gift,fetcher=fetch,report=()=>{}){
 check(typeof key==='string'&&key.startsWith('re_')&&/^(confirmation|reward):[a-f0-9]{64}$/.test(id));
 const data={from:sender,to:[message.to],reply_to:support,subject:message.subject,text:message.text};
 if(message.gift){
  check(await digest(unpack(gift))===giftHash);
  data.attachments=[{content:gift,filename:'The-Last-Checkout.zip'}];
 }
 const opts={method:'POST',redirect:'manual',headers:{'Content-Type':'application/json','Authorization':'Bearer '+key,'Idempotency-Key':'mv46-'+id},body:JSON.stringify(data)};
 for(let i=0;i<2;i++){
  try{
   const response=await fetcher('https://api.resend.com/emails',{...opts,signal:AbortSignal.timeout(8000)});
   if(response.ok){
    const valid=/^[a-f0-9-]{36}$/i.test((await response.json()).id);
    report({kind:valid?'accepted':'invalid_receipt',status:response.status,attempt:i+1});
    return valid;
   }
   // Manual redirects are supported on our pinned Workers compatibility date. Never follow them.
   report({kind:'http_error',status:response.status,attempt:i+1});
   if(response.status<500)return false;
  }catch(error){
   const kind=error?.name==='TimeoutError'||error?.name==='AbortError'?'timeout':'transport_error';
   report({kind,status:null,attempt:i+1});
  }
 }
 return false;
}
async function inventoryFor(env){
 const db=env.VAULT_DB;
 const rows=(await db.prepare("SELECT id,journal_hash FROM r27_stock WHERE scope='live' AND tier='audiobook' AND product='GejHn'").all()).results;
 const assets=(await db.prepare('SELECT name,body FROM mv_assets ORDER BY name').all()).results;
 const blob=JSON.parse(assets.map(a=>a.body).join(''));
 const inventory=await openInventory(blob,env.MV_UNWRAP_KEY,rows,JSON.parse(env.R27_PUBLIC_KEY));

 check(await digest(unpack(inventory.gift))===giftHash);
 return inventory;
}
async function load(env){
 const inventory=await inventoryFor(env);
 const key=await env.MV_RESEND_API_KEY.get();
 check(key?.startsWith('re_'));
 return {inventory,key};
}
export async function canary(env){
 const db=env.VAULT_DB;
 const {inventory,key}=await load(env);
 const row=await db.prepare("UPDATE mv_canary SET state='sending' WHERE id=1 AND state='armed' AND (SELECT sender FROM mv_delivery WHERE id=1)='owner' RETURNING nonce").first();
 if(!row)return;
 const address='jaytreebooks@gmail.com';
 const email={to:address,subject:'JayTree Vault cloud delivery test',text:'Private sender test only. No prize was awarded and no coupon is included. The attached reader bundle is for delivery verification.',gift:true};
 const diagnostics=[];
 const ok=await transmit(key,email,'reward:'+row.nonce,inventory.gift,fetch,event=>diagnostics.push(event));
 // Canary only: numeric statuses and fixed categories, never credentials, recipient or payload.
 console.info('mv46_canary_transport',JSON.stringify(diagnostics));
 await db.prepare("UPDATE mv_canary SET state=? WHERE id=1 AND state='sending'").bind(ok?'accepted':'uncertain').run();
}
async function run(env,scheduled=false){
 const db=env.VAULT_DB;
 const mode=await db.prepare('SELECT sender FROM mv_delivery WHERE id=1').first();
 if(mode?.sender!=='cloud'){
  if(scheduled){
   const test=await db.prepare("SELECT state FROM mv_canary WHERE id=1").first();
   if(!test){
    await inventoryFor(env);
    await db.prepare("UPDATE mv_delivery SET checked=unixepoch() WHERE id=1 AND sender='owner'").run();
   }else if(test.state==='armed')await canary(env);
   else if(test.state==='verified'){
    await load(env);
    await db.prepare("UPDATE mv_delivery SET checked=unixepoch() WHERE id=1 AND sender='owner'").run();
   }
  }
  return;
 }
 const {inventory,key}=await load(env);
 const ok=await db.prepare("UPDATE mv_delivery SET checked=unixepoch() WHERE id=1 AND sender='cloud' AND NOT EXISTS(SELECT 1 FROM r27_outbox WHERE state='uncertain' OR (state='sending' AND created<unixepoch()-180)) RETURNING checked").first();
 if(!ok)return;
 await drain(db,j=>render(j,inventory),(m,id)=>transmit(key,m,id,inventory.gift));
}
export default {
 async scheduled(event,env){await run(env,true)},
 async fetch(request,env){
  // Only a service binding can reach this Worker. No external routes.
  if(request.method!=='POST'||request.url!=='https://delivery.internal/drain')return new Response(null,{status:404});
  try{await run(env);return new Response(null,{status:204})}catch{return new Response(null,{status:503})}
 }
};

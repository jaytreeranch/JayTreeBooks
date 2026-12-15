// R26 private customer-style acceptance: no public admission, no real coupon stock.
// Production promotion is not enabled. Test scope is one preapproved internal mailbox.
const CAMPAIGN='MV-20261213';
const token=()=>Array.from(crypto.getRandomValues(new Uint8Array(32)),x=>x.toString(16).padStart(2,'0')).join('');
const valid=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
const bytes=x=>new TextEncoder().encode(x);
const hex=x=>Array.from(new Uint8Array(x),b=>b.toString(16).padStart(2,'0')).join('');
const hash=async s=>hex(await crypto.subtle.digest('SHA-256',bytes(s)));
const equal=(a,b)=>{if(!valid(a)||!valid(b))return false;let x=0;for(let i=0;i<64;i++)x|=a.charCodeAt(i)^b.charCodeAt(i);return x===0};
const now=()=>Math.floor(Date.now()/1000);
class Gate extends Error{}
const need=(ok,why)=>{if(!ok)throw new Gate(why)};
const reply=(x,status=200)=>Response.json(x,{status,headers:{'Cache-Control':'no-store','X-Robots-Tag':'noindex, nofollow','Referrer-Policy':'no-referrer'}});
async function mac(env,s){
 const key=await crypto.subtle.importKey('raw',bytes(env.R26_ID_KEY),{name:'HMAC',hash:'SHA-256'},false,['sign']);
 return hex(await crypto.subtle.sign('HMAC',key,bytes(s)));
}
async function seal(env,value){
 const key=await crypto.subtle.importKey('jwk',JSON.parse(env.R26_PUBLIC_KEY),{name:'RSA-OAEP',hash:'SHA-256'},false,['encrypt']);
 const ciphertext=await crypto.subtle.encrypt({name:'RSA-OAEP'},key,bytes(JSON.stringify(value)));
 return btoa(String.fromCharCode(...new Uint8Array(ciphertext)));
}
async function session(db,b){
 need(valid(b.session)&&valid(b.csrf),'SESSION');
 const s=await db.prepare('SELECT * FROM r26_sessions WHERE id=? AND csrf=? AND expires>?').bind(await hash(b.session),await hash(b.csrf),now()).first();
 need(s,'SESSION');return s;
}
export async function accept(request,env){
 try{
  const h=request.headers.get('Authorization')||'';
  if(request.method!=='POST'||!h.startsWith('Bearer ')||!valid(h.slice(7))||now()>=Number(env.R26_EXPIRES||0)||!equal(await hash(h.slice(7)),env.R26_AUTH_HASH))return reply({error:'NOT_FOUND'},404);
  const n=Number(request.headers.get('Content-Length')||0);need(n>0&&n<=2048&&request.headers.get('Content-Type')?.split(';')[0]==='application/json','BODY');
  const b=await request.json(),db=env.VAULT_DB,path=new URL(request.url).pathname,t=now();
  need(b&&typeof b==='object'&&!Array.isArray(b),'BODY');
  const gate=await db.prepare('SELECT release_open FROM campaign_gate WHERE id=1').first();need(gate?.release_open===0,'GATE');
  if(path==='/accept/session'){
   need(Object.keys(b).length===0,'BODY');
   const raw=token(),csrf=token();
   await db.prepare('INSERT INTO r26_sessions(id,csrf,expires) VALUES(?,?,?)').bind(await hash(raw),await hash(csrf),t+3600).run();
   return reply({session:raw,csrf,state:'new',qaOnly:true});
  }
  if(path==='/accept/claim'){
   need(Object.keys(b).length===0,'BODY');
   const j=await db.prepare("UPDATE r26_outbox SET state='sending' WHERE id=(SELECT id FROM r26_outbox WHERE state='pending' ORDER BY created,id LIMIT 1) AND state='pending' RETURNING id,kind,identity,sealed,state").first();
   return reply({job:j||null,qaOnly:true});
  }
  if(path==='/accept/reconcile'){
   need(Object.keys(b).length===0,'BODY');
   return reply({jobs:(await db.prepare("SELECT id,kind,identity,sealed,state FROM r26_outbox WHERE state='sending' ORDER BY id").all()).results,qaOnly:true});
  }
  if(path==='/accept/settle'){
   need(typeof b.id==='string'&&/^(confirmation|reward):[0-9a-f]{64}$/.test(b.id)&&['sent','uncertain'].includes(b.state),'STATE');
   need(b.state!=='sent'||b.receipt==='r26-inbox-'+b.id,'RECEIPT');
   const r=await db.prepare("UPDATE r26_outbox SET state=?,receipt=? WHERE id=? AND state='sending'").bind(b.state,b.state==='sent'?b.receipt:null,b.id).run();
   if(r.meta.changes!==1){
    const old=await db.prepare('SELECT state,receipt FROM r26_outbox WHERE id=?').bind(b.id).first();
    need(old?.state===b.state&&old.receipt===(b.state==='sent'?b.receipt:null),'CLAIM');
   }
   return reply({state:b.state,qaOnly:true});
  }
  const s=await session(db,b);
  if(path==='/accept/entry'){
   need(!s.identity&&typeof b.marketingConsent==='boolean'&&typeof b.email==='string','ENTRY');
   const email=b.email.trim().toLowerCase();
   // Current lane is restricted to one actual authorized internal test address.
   need(email==='jaytreebooks@gmail.com','INTERNAL_ONLY');
   const id=await mac(env,'identity:'+email),proof=token(),ph=await mac(env,'proof:'+proof);
   const emailCipher=await seal(env,{email}),proofCipher=await seal(env,{email,proof,expires:t+600});
   // Atomic binding, challenge and confirmation outbox. First consent is immutable.
   await db.batch([
    db.prepare('INSERT INTO r26_identities(id,sealed_email,consent,created) VALUES(?,?,?,?) ON CONFLICT(id) DO NOTHING').bind(id,emailCipher,b.marketingConsent?1:0,t),
    db.prepare("UPDATE r26_sessions SET identity=? WHERE id=? AND identity IS NULL AND NOT EXISTS(SELECT 1 FROM r26_proofs WHERE identity=? AND expires>?)").bind(id,s.id,id,t),
    db.prepare('INSERT INTO r26_proofs(id,sid,identity,expires) SELECT ?,id,identity,? FROM r26_sessions WHERE id=? AND identity=?').bind(ph,t+600,s.id,id),
    db.prepare("INSERT INTO r26_outbox(id,kind,identity,sealed,created) SELECT 'confirmation:'||id,'confirmation',identity,?,? FROM r26_proofs WHERE id=?").bind(proofCipher,t,ph)
   ]);
   need(await db.prepare('SELECT id FROM r26_proofs WHERE id=?').bind(ph).first(),'ENTRY_RATE');
   return reply({state:'pending',qaOnly:true});
  }
  if(path==='/accept/confirm'){
   need(s.identity&&valid(b.proof),'PROOF');
   const ph=await mac(env,'proof:'+b.proof);
   const r=await db.batch([
    db.prepare('UPDATE r26_sessions SET confirmed=1 WHERE id=? AND EXISTS(SELECT 1 FROM r26_proofs WHERE id=? AND sid=? AND identity=? AND expires>? AND used=0)').bind(s.id,ph,s.id,s.identity,t),
    db.prepare('UPDATE r26_proofs SET used=1 WHERE id=? AND sid=? AND identity=? AND expires>? AND used=0').bind(ph,s.id,s.identity,t)
   ]);
   need(r[0].meta.changes===1&&r[1].meta.changes===1,'PROOF');
   return reply({state:'confirmed',qaOnly:true});
  }
  if(path==='/accept/spin'){
   need(s.confirmed===1,'CONFIRMATION_REQUIRED');
   // Guaranteed story-only for this internal proof acceptance, never a real weighted draw.
   await db.prepare("INSERT INTO r26_awards(identity,tier,created) VALUES(?,'story',?) ON CONFLICT(identity) DO NOTHING").bind(s.identity,t).run();
   const r=await db.prepare("SELECT state FROM r26_outbox WHERE id='reward:'||?").bind(s.identity).first();need(r,'OUTBOX');
   return reply({campaign:CAMPAIGN,recorded:true,storyIncluded:true,outcome:'story',delivery:r.state==='sent'?'sent':'pending',qaOnly:true});
  }
  return reply({error:'NOT_FOUND'},404);
 }catch(e){return reply({error:e instanceof Gate?e.message:'UNAVAILABLE'},e instanceof Gate?409:503)}
}

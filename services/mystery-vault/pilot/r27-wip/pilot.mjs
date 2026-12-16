import {verifyMembership} from '../../kit/r31/kit_membership.mjs';
import {enabled as instantEnabled,availableStock,instantResult,instantSpin,claimInstant} from './instant.mjs';
const configured=env=>Boolean(env.MV_KIT_API_KEY?.trim() && /^[1-9]\d{0,14}$/.test(env.MV_KIT_FORM_ID||'') && env.MV_KIT_FORM_NAME?.trim());
export function couponTier(n){
 if(!Number.isInteger(n)||n<0||n>=100)throw new RangeError('DRAW');
 return n<59?'ten':n<79?'fifteen':n<91?'twenty':n<98?'twentyfive':'audiobook';
}
async function subscriber(env,e,email){
 check(e.consent===1&&typeof email==='string','CONSENT_REQUIRED');
 const address=email.trim().toLowerCase();
 check(equal(e.id,await mac(env,'identity:live:'+address)),'MAILBOX_MISMATCH');
 const result=await verifyMembership({key:env.MV_KIT_API_KEY,formId:env.MV_KIT_FORM_ID,
  formName:env.MV_KIT_FORM_NAME,formUrl:env.MV_KIT_FORM_URL,verifiedEmail:address,proofVerified:true});
 check(result.verified===true,'SUBSCRIPTION_REQUIRED');
}
// R27 bounded pilot; independent release gate defaults closed.
const campaign='MV-20261213',levels=[['story',25],['ten',30],['fifteen',20],['twenty',12],['twentyfive',7],['dossier',4],['audiobook',2]];
const now=()=>Math.floor(Date.now()/1000),bytes=s=>new TextEncoder().encode(s),hex=b=>Array.from(new Uint8Array(b),x=>x.toString(16).padStart(2,'0')).join('');
const token=()=>hex(crypto.getRandomValues(new Uint8Array(32))),valid=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x),sha=async s=>hex(await crypto.subtle.digest('SHA-256',bytes(s)));
const equal=(a,b)=>{if(!valid(a)||!valid(b))return false;let v=0;for(let i=0;i<64;i++)v|=a.charCodeAt(i)^b.charCodeAt(i);return v===0};
class Denial extends Error{}
const check=(x,m)=>{if(!x)throw new Denial(m)};
const resp=(v,status=200,cookie=null)=>{const headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff','X-Robots-Tag':'noindex, nofollow'};if(cookie)headers['Set-Cookie']=cookie;return Response.json(v,{status,headers})};
async function mac(env,s){const k=await crypto.subtle.importKey('raw',bytes(env.R27_ID_KEY),{name:'HMAC',hash:'SHA-256'},false,['sign']);return hex(await crypto.subtle.sign('HMAC',k,bytes(s)))}
async function seal(env,v){const k=await crypto.subtle.importKey('jwk',JSON.parse(env.R27_PUBLIC_KEY),{name:'RSA-OAEP',hash:'SHA-256'},false,['encrypt']);return btoa(String.fromCharCode(...new Uint8Array(await crypto.subtle.encrypt({name:'RSA-OAEP'},k,bytes(JSON.stringify(v))))))}
async function auth(h,pin,expires){return typeof h==='string'&&h.startsWith('Bearer ')&&valid(h.slice(7))&&now()<Number(expires||0)&&equal(await sha(h.slice(7)),pin)}
function draw(){const a=new Uint8Array(1);do{crypto.getRandomValues(a)}while(a[0]>=200);return a[0]%100}
function pick(n){for(const [tier,w] of levels){if(n<w)return tier;n-=w}throw new Denial('DRAW')}
const details="SELECT o.id,o.identity,o.scope,o.kind,o.sealed,o.state,a.tier,a.stock_id,s.journal_hash,s.product FROM r27_outbox o LEFT JOIN r27_awards a ON o.kind='reward' AND a.identity=o.identity LEFT JOIN r27_stock s ON s.id=a.stock_id WHERE o.id=?";
const effectiveHeartbeat=cloud=>cloud?
 "CASE WHEN (SELECT sender FROM mv_delivery WHERE id=1)='cloud' THEN (SELECT checked+105 FROM mv_delivery WHERE id=1) ELSE heartbeat END":"heartbeat";
async function gate(db,cloud){
 const effective=effectiveHeartbeat(cloud);
 return db.prepare("SELECT open,rules_ready,"+effective+" AS heartbeat,cap,(SELECT count(*) FROM r38_reserved WHERE scope='live') AS admitted,(SELECT count(*) FROM r27_awards WHERE scope='live') AS awarded,(SELECT count(*) FROM r27_outbox WHERE scope='live' AND state='uncertain') AS uncertain FROM r27_gate WHERE id=1").first()}
const discounts=Object.freeze({ten:'JTBOOK10',fifteen:'JTBOOK15',twenty:'JTBOOK20',twentyfive:'JTBOOK25'});
export function publicResult(row){
 const code=discounts[row.tier];
 const result={campaign,outcome:row.tier,recorded:true,storyIncluded:true};
 if(code)return {...result,delivery:'display',code};
 return {...result,delivery:row.state==='sent'?'sent':'pending'};
}
const inStock="EXISTS(SELECT 1 FROM r27_stock s WHERE s.scope='live' AND s.tier='audiobook' AND s.product='GejHn' AND NOT EXISTS(SELECT 1 FROM r27_awards a WHERE a.stock_id=s.id))";
async function ready(db){return (await db.prepare('SELECT '+inStock+' AS ok').first()).ok===1}
async function body(req){
 check(req.method==='POST'&&req.headers.get('Content-Type')?.split(';')[0]==='application/json','METHOD');
 const declared=req.headers.get('Content-Length');
 check(req.body&&(declared===null||(/^[0-9]+$/.test(declared)&&Number(declared)<=2048)),'LENGTH');
 const reader=req.body.getReader(),data=new Uint8Array(2048);
 let n=0;
 try{
  for(;;){
   const {value,done}=await reader.read();
   if(done)break;
   if(n+value.length>data.length){await reader.cancel();check(false,'LENGTH')}
   data.set(value,n);n+=value.length;
  }
 }finally{reader.releaseLock()}
 check(n>0&&(declared===null||Number(declared)===n),'LENGTH');
 let b;
 try{b=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(data.subarray(0,n)))}catch{check(false,'BODY')}
 check(b&&typeof b==='object'&&!Array.isArray(b),'BODY');
 return b;
}
async function worker(request,env,path){
 if(!await auth(request.headers.get('Authorization'),env.R27_WORKER_HASH,env.R27_WORKER_EXPIRES))return resp({error:'NOT_FOUND'},404);
 const db=env.VAULT_DB,t=now(),b=await body(request);
 const owner=env.MV_DELIVERY?" AND (SELECT sender FROM mv_delivery WHERE id=1)='owner'":"";
 if(path==='/pilot-worker/readiness'){
  check(Object.keys(b).length===0,'BODY');
  const {results}=await db.prepare("SELECT id,journal_hash FROM r27_stock WHERE scope='live' AND tier='audiobook' AND product='GejHn' ORDER BY id LIMIT 11").all();
  const key=JSON.parse(env.R27_PUBLIC_KEY);
  return resp({campaign,origin:env.MV_ORIGIN,publicKey:JSON.stringify({kty:key.kty,n:key.n,e:key.e}),stock:results});
 }
 if(path==='/pilot-worker/heartbeat'){check(Object.keys(b).length===0,'BODY');await db.prepare('UPDATE r27_gate SET heartbeat=? WHERE id=1').bind(t).run();return resp({ok:true})}
 if(path==='/pilot-worker/claim'){check(Object.keys(b).length===0,'BODY');const j=await db.prepare("UPDATE r27_outbox SET state='sending' WHERE id=(SELECT id FROM r27_outbox WHERE state='pending' AND (kind='reward' OR EXISTS(SELECT 1 FROM r27_entries e WHERE e.id=r27_outbox.identity AND e.confirmed=0 AND e.expires>unixepoch())) ORDER BY created,id LIMIT 1) AND state='pending'"+owner+" RETURNING id").first();return resp({job:j?await db.prepare(details).bind(j.id).first():null})}
 if(path==='/pilot-worker/reconcile'){check(Object.keys(b).length===0,'BODY');const rows=await db.prepare("SELECT id FROM r27_outbox WHERE state='sending'"+owner+" ORDER BY id").all();return resp({jobs:await Promise.all(rows.results.map(x=>db.prepare(details).bind(x.id).first()))})}
 if(path==='/pilot-worker/settle'){check(/^(confirmation|reward):[a-f0-9]{64}$/.test(b.id||'')&&['sent','uncertain'].includes(b.state),'STATE');check(b.state!=='sent'||b.receipt==='r27-provider-'+b.id,'RECEIPT');const receipt=b.state==='sent'?b.receipt:null;const r=await db.prepare("UPDATE r27_outbox SET state=?,receipt=? WHERE id=? AND state='sending'"+owner).bind(b.state,receipt,b.id).run();if(r.meta.changes!==1){const old=await db.prepare('SELECT state,receipt FROM r27_outbox WHERE id=?').bind(b.id).first();check(old?.state===b.state&&old.receipt===receipt,'CLAIM')}return resp({state:b.state})}
 return resp({error:'NOT_FOUND'},404)
}
async function session(req,env,scope){
 const raw=(req.headers.get('Cookie')||'').split(/;\s*/).find(x=>x.startsWith('__Host-jtv27='))?.slice(13);
 if(raw){const [sid,sign]=raw.split('.');if(valid(sid)&&equal(sign,await mac(env,'session:'+scope+':'+sid)))return {sid,cookie:null,csrf:await mac(env,'csrf:'+scope+':'+sid)}}
 const sid=token(),sign=await mac(env,'session:'+scope+':'+sid);return {sid,csrf:await mac(env,'csrf:'+scope+':'+sid),cookie:'__Host-jtv27='+sid+'.'+sign+'; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age=86400'}
}

async function status(db,g,s,e,scope,stockReady){
 const active=scope==='qa'?g.open===0:g.open===1&&g.rules_ready===1&&g.uncertain===0&&stockReady;
 const live=Boolean(active)&&g.heartbeat>=now()-45;
 const award=e?await db.prepare("SELECT a.tier,o.state FROM r27_awards a LEFT JOIN r27_outbox o ON o.id='reward:'||a.identity WHERE a.identity=?").bind(e.id).first():null;
 return resp({campaign,open:live,fulfillmentReady:g.heartbeat>=now()-45,rulesReady:scope==='qa'||g.rules_ready===1,csrf:s.csrf,award:award&&live?publicResult(award):undefined,state:!live?'closed':award?'awarded':e?.confirmed?'confirmed':e?(e.expires<=now()?'expired':'pending'):'new'},200,s.cookie)
}
export async function pilot(request,env){
 try{
  const db=env.VAULT_DB,path=new URL(request.url).pathname,t=now();
  if(path.startsWith('/pilot-worker/'))return await worker(request,env,path);
  check(!request.headers.has('X-Pilot-Test'),'CLOSED');const scope='live',g=await gate(db,Boolean(env.MV_DELIVERY));
  check(g,'GATE');const s=await session(request,env,scope),sid=await sha(s.sid);
  const e=await db.prepare('SELECT id,scope,consent,confirmed,expires,proof_hash,created FROM r27_entries WHERE sid=? AND scope=?').bind(sid,scope).first();
  if(e?.confirmed && e.created+86400<=t && !await db.prepare('SELECT 1 FROM r27_awards WHERE identity=?').bind(e.id).first()){
   e.confirmed=0;e.expires=0;
  }
  const instant=instantEnabled(env),instantSchema=instant||env.MV_INSTANT_SPIN==='drain'&&Boolean(env.MV_DELIVERY);
  const instantRow=instantSchema?await db.prepare('SELECT id,tier,state,expires FROM mv47_draws WHERE sid=?').bind(sid).first():null;
  const stockReady=configured(env)&&(await ready(db)||instantRow?.state==='ready'||Boolean(e?.confirmed&&await db.prepare('SELECT 1 FROM r27_awards WHERE identity=?').bind(e.id).first()));
  if(path==='/api/mystery-vault/status'&&request.method==='GET'){
   const base=await status(db,g,s,e,scope,stockReady);
   if(!instantSchema)return base;
   const body=await base.json();
   if(body.open&&instantRow){const award=await instantResult(db,instantRow);return resp({...body,state:award?'awarded':'pendingSignup',award:award||undefined,signupReview:instantRow.state==='review'},200,s.cookie)}
   return resp({...body,legacy:!!e,instant},200,s.cookie);
  }
  check(g.heartbeat>=t-45,'WORKER_OFFLINE');
  check(g.open===1&&g.rules_ready===1&&g.uncertain===0&&(stockReady||(instantSchema&&path==='/api/mystery-vault/claim')),'CLOSED');
  check(!s.cookie&&equal(request.headers.get('X-Vault-CSRF'),s.csrf)&&request.headers.get('Origin')===new URL(request.url).origin,'SESSION');
  const b=await body(request);
  const helpers={check,mac,seal,token,valid,couponTier,draw,subscriber,effectiveHeartbeat};
  if(path==='/api/mystery-vault/instant'){check(instant&&!e,'ENTRY_UNAVAILABLE');return resp(await instantSpin({db,env,request,b,sid,t,helpers}))}
  if(path==='/api/mystery-vault/claim'){check(instantSchema,'ENTRY_UNAVAILABLE');return resp(await claimInstant({db,env,b,t,helpers}))}
  if(path==='/api/mystery-vault/entry'){
   check(!instantRow&&(!instant||!!e),'ENTRY_UNAVAILABLE');
   check(b.marketingConsent===true,'CONSENT_REQUIRED');
   check((!e||(!e.confirmed&&e.expires<=t))&&typeof b.marketingConsent==='boolean'&&b.eligible===true&&typeof b.email==='string','ENTRY');
   const email=b.email.trim().toLowerCase();
   check(email.length<=150&&/^[a-z0-9.!#$%&'*+/=?^_{}~-]{1,64}@[a-z0-9-]+(?:\.[a-z0-9-]+)+$/.test(email),'EMAIL');
   const id=await mac(env,'identity:'+scope+':'+email),proof=token(),ph=await mac(env,'proof:'+proof);
   if(instantSchema)check(!await db.prepare('SELECT id FROM mv47_draws WHERE id=?').bind(id).first(),'ENTRY_UNAVAILABLE');
   const enc=await seal(env,{email,identity:id}),challenge=await seal(env,{email,proof,expires:t+900});
   const ip=await mac(env,'ip:'+scope+':'+(request.headers.get('CF-Connecting-IP')||'unknown'));
   // Preserve sent receipts. Never requeue an uncertain delivery or an award.
   if(e||await db.prepare('SELECT 1 FROM r27_entries WHERE id=?').bind(id).first()){
    check(!e||e.id===id,'ENTRY_UNAVAILABLE');
    const refreshed=await db.prepare(`UPDATE r27_entries SET proof_hash=?,proof_cipher=?,expires=?,created=?,confirmed=0,sid=?,ip_hash=?
      WHERE id=? AND scope=? AND consent=?
      AND NOT EXISTS(SELECT 1 FROM r38_reserved WHERE id=?)
      AND (SELECT count(*) FROM r38_reserved WHERE scope=?)<?
      AND (SELECT count(*) FROM r38_reserved WHERE scope=? AND ip_hash=? AND NOT EXISTS(SELECT 1 FROM r27_awards WHERE identity=r38_reserved.id))<3
      AND NOT EXISTS(SELECT 1 FROM r27_outbox WHERE identity=? AND (state IN ('sending','uncertain') OR (state='sent' AND receipt IS NULL)))
      AND (SELECT count(*) FROM r27_outbox WHERE identity=? AND kind='confirmation' AND state='sent')<3 RETURNING id`)
      .bind(ph,challenge,t+900,t,sid,ip,id,scope,b.marketingConsent?1:0,id,scope,Number.MAX_SAFE_INTEGER,scope,ip,id,id).first();
    check(refreshed?.id===id,'ENTRY_UNAVAILABLE');
    return resp({campaign,open:true,fulfillmentReady:true,rulesReady:true,csrf:s.csrf,state:'pending'});
   }
   const r=await db.prepare("INSERT INTO r27_entries(id,scope,sid,ip_hash,consent,email_cipher,proof_hash,proof_cipher,expires,created) SELECT ?,?,?,?,?,?,?,?,?,? WHERE (SELECT count(*) FROM r38_reserved WHERE scope=?)<? AND (?='qa' OR ((SELECT open FROM r27_gate WHERE id=1)=1 AND (SELECT count(*) FROM r38_reserved WHERE scope='live' AND ip_hash=? AND NOT EXISTS(SELECT 1 FROM r27_awards WHERE identity=r38_reserved.id))<3)) ON CONFLICT DO NOTHING RETURNING id").bind(id,scope,sid,ip,b.marketingConsent?1:0,enc,ph,challenge,t+900,t,scope,Number.MAX_SAFE_INTEGER,scope,ip).first();
   check(r?.id===id,'ENTRY_UNAVAILABLE');return resp({campaign,open:true,fulfillmentReady:true,rulesReady:true,csrf:s.csrf,state:'pending'})
  }
  if(path==='/api/mystery-vault/confirm'){
   check(!instantRow,'PROOF');
   check(e&&valid(b.proof)&&e.expires>t&&!e.confirmed,'PROOF');
   const r=await db.prepare('UPDATE r27_entries SET confirmed=1 WHERE id=? AND sid=? AND proof_hash=? AND confirmed=0 AND expires>? AND expires>unixepoch()').bind(e.id,sid,await mac(env,'proof:'+b.proof),t).run();
   check(r.meta.changes===1,'PROOF');return resp({campaign,open:true,fulfillmentReady:true,rulesReady:true,csrf:s.csrf,state:'confirmed'})
  }
  if(path==='/api/mystery-vault/spin'){
   check(!instantRow,'CONFIRMATION_REQUIRED');
   check(e?.confirmed===1,'CONFIRMATION_REQUIRED');{
    check(Object.keys(b).length===1&&typeof b.email==='string','BODY');
    const prior=await db.prepare("SELECT a.tier,o.state FROM r27_awards a LEFT JOIN r27_outbox o ON o.id='reward:'||a.identity WHERE a.identity=?").bind(e.id).first();
    if(prior)return resp(publicResult(prior));
    await subscriber(env,e,b.email);
   }
   const tier=couponTier(draw());
   await db.prepare("INSERT INTO r27_awards(identity,scope,tier,stock_id,created) SELECT ?,?,?,CASE WHEN (?='live' AND ?!='audiobook') OR ? IN ('story','dossier') THEN NULL ELSE (SELECT s.id FROM r27_stock s WHERE s.scope=? AND s.tier=? AND NOT EXISTS(SELECT 1 FROM r27_awards a WHERE a.stock_id=s.id) ORDER BY s.id LIMIT 1) END,? WHERE EXISTS(SELECT 1 FROM r38_reserved WHERE id=? AND sid=? AND confirmed=1) AND NOT EXISTS(SELECT 1 FROM r27_awards WHERE identity=?) AND (?='qa' OR EXISTS(SELECT 1 FROM r27_gate WHERE id=1 AND open=1 AND rules_ready=1 AND "+effectiveHeartbeat(Boolean(env.MV_DELIVERY))+">=? AND "+"("+availableStock(instantSchema)+")>0 AND NOT EXISTS(SELECT 1 FROM r27_outbox WHERE scope='live' AND state='uncertain'))) ON CONFLICT(identity) DO NOTHING").bind(e.id,scope,tier,scope,tier,tier,scope,tier,now(),e.id,sid,e.id,scope,now()-45).run();
   const a=await db.prepare("SELECT a.tier,o.state FROM r27_awards a LEFT JOIN r27_outbox o ON o.id='reward:'||a.identity WHERE a.identity=?").bind(e.id).first();check(a,'AWARD');
   return resp(publicResult(a))
  }
  return resp({error:'NOT_FOUND'},404)
 }catch(e){return resp({error:e instanceof Denial?e.message:'UNAVAILABLE'},e instanceof Denial?409:503)}
}

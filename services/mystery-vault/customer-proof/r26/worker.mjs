import {accept} from './accept.mjs';
import {dispatch} from './dispatch.mjs';
import {gmailPreflight} from './smtp-preflight.mjs';
import page from './preview-html.mjs';
import browser from './preview-js.mjs';
// R20 Cloudflare D1 allocation candidate. Public campaign is unconditionally closed.
// Private, expiring QA lane accepts fixture-only addresses and nonredeemable stock.
const CAMPAIGN='MV-20261213', VERSION='R26';
const LEVELS=[['story',25],['ten',30],['fifteen',20],['twenty',12],['twentyfive',7],['dossier',4],['audiobook',2]];
const PAID=['ten','fifteen','twenty','twentyfive','audiobook'];
const STORY='eb956562cd2347b2112077582a1bdaf3c0b07c32f1733913fad21e9a5db31e9f';
const DOSSIER='44b685277be8766e90004ec0745f76345084e2ec7126ce2e7ecda397b9fd7ae6';
const token=()=>Array.from(crypto.getRandomValues(new Uint8Array(32)),x=>x.toString(16).padStart(2,'0')).join('');
const valid=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x);
const hash=async x=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(x))),b=>b.toString(16).padStart(2,'0')).join('');
const eq=(a,b)=>{if(!valid(a)||!valid(b))return false;let x=0;for(let i=0;i<64;i++)x|=a.charCodeAt(i)^b.charCodeAt(i);return x===0};
const now=()=>Math.floor(Date.now()/1000);
class Gate extends Error{}
const require=(ok,code)=>{if(!ok)throw new Gate(code)};
function draw(){const a=new Uint8Array(1);do{crypto.getRandomValues(a)}while(a[0]>=200);return a[0]%100}
function pick(n){require(Number.isInteger(n)&&n>=0&&n<100,'DRAW');for(const [t,w] of LEVELS){if(n<w)return t;n-=w}}
function reply(body,status=200){return Response.json(body,{status,headers:{'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Robots-Tag':'noindex, nofollow','Referrer-Policy':'no-referrer'}})}
const STOCK_OK="(SELECT COUNT(DISTINCT s.tier) FROM r20_stock s WHERE s.expires>? AND NOT EXISTS(SELECT 1 FROM r20_awards a WHERE a.stock_id=s.id))=5";
async function closed(db){
 const r=await db.prepare("SELECT campaign,release_open,schema_version,(SELECT COUNT(*) FROM reward_weights) AS tiers,(SELECT SUM(weight) FROM reward_weights) AS total_weight FROM campaign_gate WHERE id=1").first();
 require(r&&r.campaign===CAMPAIGN&&r.release_open===0&&r.schema_version===1&&r.tiers===7&&r.total_weight===100,'GATE_INVALID');
 return {campaign:CAMPAIGN,open:false,fulfillmentReady:false,rulesReady:false,state:'closed',databaseReady:true,qaOnly:true,version:VERSION};
}
async function authorize(request,env){
 const h=request.headers.get('Authorization')||'';
 if(!h.startsWith('Bearer ')||!valid(h.slice(7))||now()>=Number(env.QA_EXPIRES||0))return false;
 return eq(await hash(h.slice(7)),env.QA_HASH);
}
async function session(db,b){
 require(valid(b.session)&&valid(b.csrf),'SESSION');
 const r=await db.prepare("SELECT * FROM r20_sessions WHERE sid=? AND csrf=? AND expires>?").bind(await hash(b.session),await hash(b.csrf),now()).first();
 require(r,'SESSION');return r;
}
async function award(db,s){
 const a=await db.prepare("SELECT a.tier,o.state FROM r20_awards a JOIN r20_outbox o ON o.id='award:'||a.identity WHERE a.identity=?").bind(s.identity).first();
 if(!a)return null;
 return {campaign:CAMPAIGN,recorded:true,storyIncluded:true,outcome:a.tier,delivery:a.state==='sent'?'sent':'pending',qaOnly:true};
}
async function qa(path,db,b){
 const t=now();
 if(path==='/qa/session'){
  require(Object.keys(b).length===0,'BODY');
  const raw=token(),csrf=token();
  await db.prepare("INSERT INTO r20_sessions(sid,csrf,expires) VALUES(?,?,?)").bind(await hash(raw),await hash(csrf),t+3600).run();
  return {session:raw,csrf,state:'new',qaOnly:true};
 }
 const s=await session(db,b);
 if(path==='/qa/entry'){
  require(!s.identity&&typeof b.consent==='boolean'&&typeof b.email==='string'&&/^[a-z0-9._+-]{1,64}@example\.invalid$/.test(b.email),'FIXTURE_ENTRY');
  const i=await hash('r20-fixture:'+b.email),proof=token(),h=await hash(proof);
  // Atomic session binding + challenge + durable confirmation record.
  await db.batch([
   db.prepare("INSERT INTO r20_identities(id,consent,created) VALUES(?,?,?) ON CONFLICT(id) DO NOTHING").bind(i,b.consent?1:0,t),
   db.prepare("UPDATE r20_sessions SET identity=? WHERE sid=? AND identity IS NULL").bind(i,s.sid),
   db.prepare("INSERT INTO r20_challenges(token,sid,identity,expires) SELECT ?,sid,identity,? FROM r20_sessions WHERE sid=? AND identity=? AND NOT EXISTS(SELECT 1 FROM r20_challenges WHERE identity=? AND expires>?)").bind(h,t+600,s.sid,i,i,t),
   db.prepare("INSERT INTO r20_outbox(id,kind,identity,created) SELECT 'confirm:'||sid,'confirmation',identity,? FROM r20_challenges WHERE token=?").bind(t,h)
  ]);
  const r=await db.prepare("SELECT 1 AS ok FROM r20_challenges WHERE token=?").bind(h).first();require(r,'CHALLENGE_RATE');
  // This token is returned ONLY to the time-limited administrative fixture lane.
  return {state:'pending',fixtureProof:proof,qaOnly:true};
 }
 if(path==='/qa/confirm'){
  require(valid(b.proof)&&s.identity,'CONFIRMATION');
  const h=await hash(b.proof);
  const r=await db.batch([
   db.prepare("UPDATE r20_sessions SET confirmed=1 WHERE sid=? AND EXISTS(SELECT 1 FROM r20_challenges WHERE token=? AND sid=? AND identity=? AND used=0 AND expires>?)").bind(s.sid,h,s.sid,s.identity,t),
   db.prepare("UPDATE r20_challenges SET used=1 WHERE token=? AND sid=? AND identity=? AND used=0 AND expires>?").bind(h,s.sid,s.identity,t)
  ]);
  require(r[0].meta.changes===1&&r[1].meta.changes===1,'CONFIRMATION');
  return {state:'confirmed',qaOnly:true};
 }
 if(path==='/qa/spin'){
  require(s.confirmed===1,'CONFIRMATION_REQUIRED');
  const old=await award(db,s);if(old)return old;
  // The private lane may force a test draw; production API does not exist.
  const tier=pick(b.fixtureDraw===undefined?draw():b.fixtureDraw);
  // Single SQL insertion, guarded by all-tier stock readiness. UNIQUE stock_id and
  // AFTER INSERT outbox trigger provide atomic reservation and idempotent replay.
  const sql="INSERT INTO r20_awards(identity,tier,stock_id,created,story_hash,dossier_hash) SELECT ?,?,CASE WHEN ? IN ('story','dossier') THEN NULL ELSE (SELECT id FROM r20_stock q WHERE q.tier=? AND q.expires>? AND NOT EXISTS(SELECT 1 FROM r20_awards x WHERE x.stock_id=q.id) ORDER BY id LIMIT 1) END,?,?,? WHERE NOT EXISTS(SELECT 1 FROM r20_awards WHERE identity=?) AND "+STOCK_OK;
  await db.prepare(sql).bind(s.identity,tier,tier,tier,t+3600,t,STORY,tier==='dossier'?DOSSIER:null,s.identity,t+3600).run();
  const a=await award(db,s);require(a,'STOCK_CLOSED');return a;
 }
 if(path==='/qa/claim'){
  require(s.confirmed===1,'CONFIRMATION_REQUIRED');
  const id='award:'+s.identity;
  const r=await db.prepare("UPDATE r20_outbox SET state='sending',attempts=attempts+1 WHERE id=? AND state='pending' RETURNING id,kind,attempts").bind(id).first();
  require(r,'CLAIM');
  const a=await db.prepare("SELECT a.tier,a.story_hash,a.dossier_hash,s.product,s.percent,s.code FROM r20_awards a LEFT JOIN r20_stock s ON s.id=a.stock_id WHERE a.identity=?").bind(s.identity).first();
  require(a,'AWARD');return {job:r,reward:a,qaOnly:true};
 }
 if(path==='/qa/settle'){
  require(s.confirmed===1&&['sent','uncertain'].includes(b.state),'STATE');
  require(b.state!=='sent'||typeof b.receipt==='string'&&/^fixture-[a-z0-9-]{1,100}$/.test(b.receipt),'RECEIPT');
  const r=await db.prepare("UPDATE r20_outbox SET state=?,receipt=? WHERE id=? AND state='sending'").bind(b.state,b.state==='sent'?b.receipt:null,'award:'+s.identity).run();
  require(r.meta.changes===1,'CLAIM');return {state:b.state,qaOnly:true};
 }
 throw new Gate('NOT_FOUND');
}
export default {async fetch(request,env){
 const path=new URL(request.url).pathname;
 if(path.startsWith('/accept/'))return accept(request,env);
 if(path.startsWith('/dispatch/'))return dispatch(request,env);
 try{
  if(request.method==='GET' && (path==='/' || path==='/mystery-vault.html' || path==='/mystery-vault.js')) return new Response(path.endsWith('.js')?browser:page,{headers:{'Content-Type':path.endsWith('.js')?'application/javascript; charset=utf-8':'text/html; charset=utf-8','Cache-Control':'no-store','X-Robots-Tag':'noindex, nofollow','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"}});
if(!path.startsWith('/qa/')){
   if(request.method!=='GET')return reply({error:'VAULT_CLOSED'},405);
   if(!['/health','/api/mystery-vault/status'].includes(path))return reply({error:'NOT_FOUND'},404);
   return reply(await closed(env.VAULT_DB));
  }
  if(request.method!=='POST'||!await authorize(request,env))return reply({error:'NOT_FOUND'},404);
  await closed(env.VAULT_DB);
  if(path==='/qa/smtp-preflight')return reply(await gmailPreflight());
  const length=Number(request.headers.get('Content-Length')||0);
  if(length<=0||length>4096||request.headers.get('Content-Type')?.split(';')[0]!=='application/json')return reply({error:'BODY'},400);
  const b=await request.json();require(b&&typeof b==='object'&&!Array.isArray(b),'BODY');
  return reply(await qa(path,env.VAULT_DB,b));
 }catch(e){return reply({error:e instanceof Gate?e.message:'UNAVAILABLE',open:false},e instanceof Gate?409:503)}
}};

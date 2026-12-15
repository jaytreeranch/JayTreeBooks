import {createRequire} from 'node:module';
import {readFileSync} from 'node:fs';
import {resolve,join} from 'node:path';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const dir=resolve(process.argv[2]);
process.chdir(dir);
const {Miniflare,Response}=createRequire(join(dir,'package.json'))('miniflare');
const path=f=>join(dir,'bundle','worker',f);
const read=f=>JSON.parse(readFileSync(path(f),'utf8'));
const key=await crypto.subtle.generateKey({name:'RSA-OAEP',modulusLength:4096,publicExponent:new Uint8Array([1,0,1]),hash:'SHA-256'},true,['encrypt','decrypt']);
const decode=async job=>JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:'RSA-OAEP'},key.privateKey,Buffer.from(job.sealed,'base64'))));
const token='b'.repeat(64),pub=read('public-bindings.json');
let email;
const publicJwk=JSON.stringify(await crypto.subtle.exportKey('jwk',key.publicKey));
const mf=new Miniflare({host:'127.0.0.1',modules:true,scriptPath:path('index.mjs'),d1Databases:['VAULT_DB'],compatibilityDate:'2025-11-01',
 bindings:{...pub,R27_ID_KEY:crypto.randomUUID(),R27_PUBLIC_KEY:JSON.stringify(await crypto.subtle.exportKey('jwk',key.publicKey)),
 R27_WORKER_HASH:createHash('sha256').update(token).digest('hex'),R27_WORKER_EXPIRES:String(Math.floor(Date.now()/1000)+600),MV_KIT_API_KEY:'fixture'},
 outboundService:async req=>{
  assert.equal(new URL(req.url).origin,'https://api.kit.com');
  return Response.json({pagination:{has_next_page:false},forms:[{id:Number(pub.MV_KIT_FORM_ID),name:pub.MV_KIT_FORM_NAME,archived:false,embed_url:pub.MV_KIT_FORM_URL}],subscribers:[{email_address:email,id:999,state:'active'}]});
 }});
try{
 const db=await mf.getD1Database('VAULT_DB');
 for(const sql of read('statements.json'))await db.prepare(sql).run();
 const fetch=(p,opt)=>mf.dispatchFetch(pub.MV_ORIGIN+p,opt);
 const health=async()=>await (await fetch('/health')).json();
 assert.equal((await health()).open,false);
 assert.equal((await fetch('/')).status,503);
 const work=async(action,body={})=>{
  const r=await fetch('/pilot-worker/'+action,{method:'POST',headers:{authorization:'Bearer '+token,'content-type':'application/json'},body:JSON.stringify(body)});
  const data=await r.json();assert.equal(r.status,200,action+' '+data.error);return data;
 };
 const denied=await fetch('/pilot-worker/readiness',{method:'POST',body:'{}'});
 assert.equal(denied.status,404);
 const oversize=await fetch('/pilot-worker/heartbeat',{method:'POST',headers:{authorization:'Bearer '+token,'content-type':'application/json'},body:' '.repeat(2049)});
 assert.equal((await oversize.json()).error,'LENGTH');
 await work('heartbeat');
 await db.prepare('UPDATE r27_gate SET open=1,rules_ready=1').run();
 assert.equal((await health()).open,false);
 for(let i=1;i<=10;i++)await db.prepare("INSERT INTO r27_stock VALUES(?,'live','audiobook','GejHn',?)").bind('tier-100-'+String(i).padStart(3,'0'),String(i).padStart(64,'0')).run();
 const check=await work('readiness');
 assert.equal(check.stock.length,10);
 assert.equal(check.publicKey.includes('"d":'),false);
 assert.equal(JSON.parse(check.publicKey).n,JSON.parse(publicJwk).n);
 assert.equal((await health()).live,true);
 assert.equal((await fetch('/')).status,200);
 const settle=async j=>work('settle',{id:j.id,state:'sent',receipt:'r27-provider-'+j.id});
 let free=0,discount=0;
 for(let i=0;i<450&&(!free||!discount);i++){
  if(i%10===0)await work('heartbeat');
  email='reader'+i+'@example.invalid';
  const r=await fetch('/api/mystery-vault/status');
  const cookie=r.headers.get('set-cookie').split(';')[0],s=await r.json();
  const call=async(p,b)=>{
   const resp=await fetch('/api/mystery-vault/'+p,{method:'POST',body:JSON.stringify(b),headers:{cookie,origin:pub.MV_ORIGIN,'X-Vault-CSRF':s.csrf,'Content-Type':'application/json'}});
   const data=await resp.json();assert.equal(resp.status,200,p+' '+data.error);return data;
  };
  assert.equal((await call('entry',{email,marketingConsent:true,eligible:true})).state,'pending');
  const c=(await work('claim')).job;
  const proof=await decode(c);assert.equal(proof.email,email);await settle(c);
  assert.equal((await call('confirm',{proof:proof.proof})).state,'confirmed');
  const a=await call('spin',{email});
  assert.deepEqual(await call('spin',{email}),a);
  const reward=(await work('claim')).job;
  if(a.outcome==='audiobook'){
   free++;assert.ok(!('code' in a));
   assert.equal(reward.tier,'audiobook');
   assert.deepEqual(await decode(reward),{email,identity:reward.identity});
   await settle(reward);
  }else{
   discount++;assert.match(a.code,/^JTREAD(10|15|20|25)$/);assert.equal(reward,null);
  }
 }
 assert.ok(free&&discount);
 await db.prepare("DELETE FROM r27_stock WHERE id NOT IN(SELECT stock_id FROM r27_awards WHERE stock_id IS NOT NULL)").run();
 assert.equal((await health()).open,false);
 assert.equal((await fetch('/')).status,503);
 console.log(JSON.stringify({localWorker:true,localD1:true,syntheticKit:true,syntheticMail:true,free,discount,replay:true,exhaustion:true}));
}finally{await mf.dispose()}

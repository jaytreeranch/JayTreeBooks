import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {route as pilot} from './router.mjs';
import {couponTier} from './pilot.mjs';

test('all 100 draws require coupon stock',()=>{
 const counts={};
 for(let n=0;n<100;n++){const tier=couponTier(n);counts[tier]=(counts[tier]||0)+1}
 assert.deepEqual(counts,{ten:59,fifteen:20,twenty:12,twentyfive:7,audiobook:2});
 assert.throws(()=>couponTier(100));
});

test('newsletter, proof, award and outbox in isolated SQLite',async t=>{
 const db=new DatabaseSync(':memory:');
 t.after(()=>db.close());
 for(const sql of JSON.parse(readFileSync(new URL('schema.json',import.meta.url))))db.exec(sql);
 const env={VAULT_DB:{prepare(sql){
  const stmt=db.prepare(sql);
  return {bind(...args){return {first:()=>stmt.get(...args),run:()=>({meta:stmt.run(...args)})}},
   first:()=>stmt.get(),all:()=>({results:stmt.all()})}
 }},R27_ID_KEY:crypto.randomUUID()};
 const pair=await crypto.subtle.generateKey({name:'RSA-OAEP',modulusLength:3072,publicExponent:new Uint8Array([1,0,1]),hash:'SHA-256'},true,['encrypt','decrypt']);
 env.R27_PUBLIC_KEY=JSON.stringify(await crypto.subtle.exportKey('jwk',pair.publicKey));
 const origin='https://example.invalid',email='reader@example.invalid';
 const workerToken='b'.repeat(64);
 env.R27_WORKER_HASH=createHash('sha256').update(workerToken).digest('hex');
 env.R27_WORKER_EXPIRES=Math.floor(Date.now()/1000)+60;
 Object.assign(env,{MV_ORIGIN:origin,MV_KIT_FORM_URL:'https://fixture.kit.com/abcd',MV_RULES_URL:'https://www.jaytreebooks.com/rules.html'});
 const view=(path,patch={})=>pilot(new Request(origin+path),{...env,...patch});
 assert.equal((await view('/')).status,503);
 assert.equal((await (await view('/health')).json()).open,false);
 let cookie='',csrf='';
 async function call(path,data){
  const body=JSON.stringify(data);
  const res=await pilot(new Request(origin+'/api/mystery-vault/'+path,{method:body?'POST':'GET',body,
   headers:{cookie,origin,'X-Vault-CSRF':csrf,'Content-Type':'application/json','Content-Length':String(body?.length||0)}}),env);
  cookie=res.headers.get('set-cookie')?.split(';')[0]||cookie;
  const out=await res.json();csrf=out.csrf||csrf;return out;
 }
 for(const tier of ['ten','fifteen','twenty','twentyfive','audiobook'])
  for(let i=0;i<10;i++)db.prepare("INSERT INTO r27_stock VALUES(?,'live',?,'GejHn',?)").run(tier+i,tier,'a'.repeat(64));
 db.exec('UPDATE r27_gate SET open=1,rules_ready=1,heartbeat=unixepoch()');

 Object.assign(env,{MV_KIT_API_KEY:'fixture',MV_KIT_FORM_ID:'123',MV_KIT_FORM_NAME:'Subscriber Rewards'});
 assert.equal((await call('status')).open,true);
 for(const patch of [{MV_KIT_FORM_NAME:'Private QA'},{MV_ORIGIN:'https://other.invalid'},{R27_WORKER_EXPIRES:1},{MV_KIT_FORM_URL:''},{MV_RULES_URL:''},{MV_KIT_API_KEY:''}]){
  assert.equal((await view('/',patch)).status,503);
  assert.equal((await view('/api/mystery-vault/status',patch)).status,503);
 }
 assert.deepEqual(await (await view('/health')).json(),{open:true,fulfillmentReady:true,rulesReady:true});
 const release={...env,MV_ORIGIN:'https://jaytree-mystery-vault.jaytreebooks.workers.dev',
 MV_KIT_FORM_ID:'10338926',MV_KIT_FORM_URL:'https://jaytree-books.kit.com/9053222398',
 MV_KIT_FORM_NAME:'JayTree Mystery Vault - Subscriber Rewards'};
 const health=origin=>pilot(new Request(release.MV_ORIGIN+'/health',{headers:{origin}}),release);
 const allowed=await health('https://www.jaytreebooks.com');
 assert.equal(allowed.headers.get('access-control-allow-origin'),'https://www.jaytreebooks.com');
 assert.equal((await allowed.json()).live,true);
 assert.equal((await health('https://other.invalid')).headers.get('access-control-allow-origin'),null);
 db.exec("DELETE FROM r27_stock WHERE id='ten0'");
 assert.equal((await (await health('https://www.jaytreebooks.com')).json()).open,false);
 db.prepare("INSERT INTO r27_stock VALUES('ten0','live','ten','GejHn',?)").run('a'.repeat(64));
 const home=await view('/');
 assert.equal(home.status,200);
 assert.match(await home.text(),/https:\/\/fixture.kit.com\/abcd/);
 assert.equal(home.headers.get('cache-control'),'no-store');
 assert.equal((await view('/mystery-vault.js')).status,200);
 assert.equal((await view('/api/mystery-vault/spin')).status,503);
 assert.equal((await call('entry',{email,marketingConsent:false,eligible:true})).error,'CONSENT_REQUIRED');
 assert.equal((await call('entry',{email,marketingConsent:true,eligible:true})).state,'pending');
 assert.equal((await call('spin',{email})).error,'CONFIRMATION_REQUIRED');
 const stale=db.prepare('SELECT sealed FROM r27_outbox').get();
 const old=JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:'RSA-OAEP'},pair.privateKey,Buffer.from(stale.sealed,'base64'))));
 db.exec('UPDATE r27_entries SET expires=0');
 assert.equal((await call('status')).state,'expired');
 async function claim(){
  const response=await pilot(new Request(origin+'/pilot-worker/claim',{method:'POST',body:'{}',
   headers:{Authorization:'Bearer '+workerToken,'Content-Type':'application/json','Content-Length':'2'}}),env);
  assert.equal(response.status,200);
  return (await response.json()).job;
 }
 assert.equal(await claim(),null);
 const retry={email,marketingConsent:true,eligible:true};
 assert.equal((await call('entry',{...retry,email:'other@example.invalid'})).error,'ENTRY_UNAVAILABLE');
 for(const state of ['sending','uncertain','sent']){
  db.prepare('UPDATE r27_outbox SET state=?').run(state);
  assert.ok((await call('entry',retry)).error);
 }
 db.exec("UPDATE r27_outbox SET state='pending'");
 assert.equal((await call('entry',retry)).state,'pending');
 assert.equal((await call('confirm',{proof:old.proof})).error,'PROOF');
 assert.equal(db.prepare('SELECT count(*) n FROM r27_outbox').get().n,1);
 const row=db.prepare('SELECT sealed FROM r27_outbox').get();
 assert.equal((await claim()).sealed,row.sealed);
 assert.equal(await claim(),null);
 const {proof}=JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:'RSA-OAEP'},pair.privateKey,Buffer.from(row.sealed,'base64'))));
 db.exec("UPDATE r27_outbox SET state='sent',receipt='r27-provider-'||id;UPDATE r27_entries SET expires=0");
 assert.equal(db.prepare('SELECT count(*) n FROM r38_reserved').get().n,0);
 cookie='';csrf='';
 assert.equal((await call('status')).state,'new');
 assert.equal((await call('entry',retry)).state,'pending');
 const resent=await claim();
 assert.ok(resent.id!==db.prepare("SELECT id FROM r27_outbox WHERE state='sent'").get().id);
 assert.equal((await call('confirm',{proof})).error,'PROOF');
 const renewed=JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:'RSA-OAEP'},pair.privateKey,Buffer.from(resent.sealed,'base64'))));
 assert.equal((await call('confirm',{proof:renewed.proof})).state,'confirmed');
 assert.equal((await call('spin',{email:'other@example.invalid'})).error,'MAILBOX_MISMATCH');
 assert.equal((await call('spin',{email,fixtureDraw:99})).error,'BODY');
 let active=false,formUrl="https://fixture.kit.com/other";
 t.mock.method(globalThis,'fetch',async url=>{
  const member={email_address:email,id:42,state:'active'};
  return Response.json({pagination:{has_next_page:false},forms:[{id:123,name:'Subscriber Rewards',archived:false,embed_url:formUrl}],
   subscribers:!active&&url.includes('/forms/123/')?[]:[member]});
 });
 assert.equal((await call('spin',{email})).error,'UNAVAILABLE');
 formUrl=env.MV_KIT_FORM_URL;
 assert.equal((await call('spin',{email})).error,'SUBSCRIPTION_REQUIRED');
 assert.equal(db.prepare('SELECT count(*) n FROM r27_awards').get().n,0);
 active=true;
 const result=await call('spin',{email});
 assert.equal(result.recorded,true);
 assert.deepEqual(await call('spin',{email}),result);
 assert.equal(db.prepare('SELECT count(stock_id) n FROM r27_awards').get().n,1);
 assert.equal(db.prepare("SELECT count(*) n FROM r27_outbox WHERE kind='reward'").get().n,1);
 db.exec('UPDATE r27_entries SET created=0,expires=0');
 assert.equal(db.prepare('SELECT count(*) n FROM r38_reserved').get().n,1);
 assert.equal((await call('status')).state,'awarded');
 assert.ok((await call('entry',retry)).error);
 db.exec('UPDATE r27_gate SET heartbeat=0');
 assert.equal((await call('spin',{email})).error,'WORKER_OFFLINE');
});

import {validateStock} from './stock.mjs';
import {createHash} from 'node:crypto';
test('inventory rejects substitutions, duplicate, changed and missing files',()=>{
 const rows=[10,15,20,25,100].flatMap(percent=>Array.from({length:10},(_,i)=>{
  const id='tier-'+percent+'-'+String(i+1).padStart(3,'0');
  return {id,percent,product:'GejHn',uses:1,verifiedUnused:true,private:'hidden',
   localJournalSHA256:createHash('sha256').update(id+'.dpapi').digest('hex')};
 }));
 const read=name=>Buffer.from(name);
 const stock=validateStock(rows,read);
 assert.equal(stock.length,50);
 assert.equal(JSON.stringify(stock).includes('hidden'),false);
 for(const change of [{product:'other'},rows[1],{percent:15},{uses:2},{verifiedUnused:false},{id:'../bad'}])
  assert.throws(()=>validateStock([{...rows[0],...change},...rows.slice(1)],read),/SCOPE/);
 assert.throws(()=>validateStock(rows.slice(1),read),/COUNT/);
 assert.throws(()=>validateStock(rows,()=>Buffer.from('changed')),/JOURNAL/);
});

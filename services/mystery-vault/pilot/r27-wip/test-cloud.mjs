import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {migration,switchTo,claim,drain,render,openInventory} from './cloud-delivery.mjs';
import cloud,{transmit} from './cloud-worker.mjs';
const identity='a'.repeat(64),id='confirmation:'+identity;
function fixture(t){
 const db=new DatabaseSync(':memory:');t.after(()=>db.close());
 for(const sql of [...JSON.parse(readFileSync('schema.json')),...migration,...migration])db.exec(sql);
 db.prepare("INSERT INTO r27_entries VALUES(?,'live','sid','ip',1,'sealed','proof','cipher',unixepoch()+900,0,unixepoch())").run(identity);
 const d={prepare(sql){const stmt=db.prepare(sql);return {first:()=>stmt.get(),bind:(...args)=>({first:()=>stmt.get(...args)})}}};
 return {d,db,start:async()=>{db.exec("UPDATE mv_delivery SET checked=unixepoch(); INSERT INTO mv_canary VALUES(1,'verified','fixture')");assert.equal((await switchTo(d,'owner','cloud')).sender,'cloud')}};
}
test('owner stays active without cloud readiness and migrations preserve queue',async t=>{
 const {d}=fixture(t);assert.equal(await switchTo(d,'owner','cloud'),undefined);assert.equal(await claim(d),null);
});
test('only one claim, cutover forbidden during sending',async t=>{
 const {d,start}=fixture(t);await start();
 assert.equal((await Promise.all([claim(d),claim(d)])).filter(Boolean).length,1);
 assert.equal(await switchTo(d,'cloud','owner'),undefined);
});
test('unknown responses quarantined with no reissue',async t=>{
 const {d,start,db}=fixture(t);await start();let calls=0;
 const once=()=>drain(d,x=>x,()=>{calls++;throw Error()});
 assert.equal(await once(),'review');await once();assert.equal(calls,1);
 assert.equal(db.prepare('SELECT state FROM r27_outbox').get().state,'uncertain');
 assert.equal(await switchTo(d,'cloud','owner'),undefined);
});
test('sent receipt survives replay and handback',async t=>{
 const {d,start,db}=fixture(t);await start();let calls=0;
 await drain(d,x=>x,()=>{calls++;return true});await drain(d,x=>x,()=>{calls++;return true});
 assert.equal(calls,1);assert.equal(db.prepare('SELECT state FROM r27_outbox').get().state,'sent');
 assert.equal((await switchTo(d,'cloud','owner')).sender,'owner');
});
test('retry uses exactly the same message and idempotency key',async()=>{
 const observed=[];
 assert.ok(await transmit('re_fake',{to:'test@example.invalid',subject:'test',text:'fixture'},id,null,async(url,opts)=>{
  assert.equal(url,'https://api.resend.com/emails');observed.push([opts.body,opts.headers['Idempotency-Key']]);
  if(observed.length===1)throw Error();
  return Response.json({id:crypto.randomUUID()});
 }));
 assert.equal(observed.length,2);assert.deepEqual(observed[0],observed[1]);assert.ok(observed[0][1]);
});
test('reject wrong gift and reject external HTTP routes',async()=>{
 await assert.rejects(transmit('re_fake',{gift:true},id,'AAAA'));
 assert.equal((await cloud.fetch(new Request('https://public.invalid/'),{})).status,404);
});
test('encrypted envelope, proof and single-use prize are identity bound',async()=>{
 const subtle=crypto.subtle, params={name:'RSA-OAEP',hash:'SHA-256',modulusLength:2048,publicExponent:new Uint8Array([1,0,1])};
 const pair=()=>subtle.generateKey(params,true,['encrypt','decrypt']);
 const recipient=await pair(),wrap=await pair(),jwk=await subtle.exportKey('jwk',recipient.privateKey);
 const b64=b=>Buffer.from(b).toString('base64');
 const str=x=>Buffer.from(JSON.stringify(x));
 const aes=await subtle.generateKey({name:'AES-GCM',length:256},true,['encrypt']);
 const iv=crypto.getRandomValues(new Uint8Array(12));
 const stock=Array.from({length:10},(_,i)=>({id:'tier-100-'+String(i+1).padStart(3,'0'),hash:String(i).repeat(64),code:'TESTONLY'+i}));
 const rows=stock.map(({id,hash})=>({id,journal_hash:hash}));
 const envelope={iv:b64(iv),wrap:b64(await subtle.encrypt(params,wrap.publicKey,await subtle.exportKey('raw',aes))),data:b64(await subtle.encrypt({name:'AES-GCM',iv,additionalData:Buffer.from('JayTree-MV-20261213')},aes,str({stock,jwk})))};
 const secret=b64(await subtle.exportKey('pkcs8',wrap.privateKey));
 const inv=await openInventory(envelope,secret,rows,jwk);
 await assert.rejects(openInventory({...envelope,data:'AAAA'},secret,rows,jwk));
 await assert.rejects(openInventory(envelope,secret,rows.slice(1),jwk));
 const email='reader@example.invalid',expires=Math.floor(Date.now()/1000)+900;
 const seal=async x=>b64(await subtle.encrypt(params,recipient.publicKey,str(x)));
 const job={id,kind:'confirmation',identity,state:'sending',scope:'live',expires,sealed:await seal({email,proof:identity,expires})};
 assert.equal((await render(job,inv)).to,email);
 const reward={...job,id:'reward:'+identity,kind:'reward',sealed:await seal({email,identity}),tier:'audiobook',product:'GejHn',stock_id:stock[0].id,journal_hash:stock[0].hash};
 assert.ok((await render(reward,inv)).text.includes('TESTONLY0'));
 await assert.rejects(render({...reward,identity:'b'.repeat(64)},inv));
 await assert.rejects(render({...reward,journal_hash:'fake'},inv));
});
import {route} from './router.mjs';
import {createHash} from 'node:crypto';
test('standby cannot claim or reconcile cloud jobs, stale heartbeat closes public entry',async t=>{
 const {db,d,start}=fixture(t);
 const token='b'.repeat(64),origin='https://fixture.example';
 const env={MV_DELIVERY:{},VAULT_DB:{prepare(sql){
  const stmt=db.prepare(sql);
  return {first:()=>stmt.get(),all:()=>({results:stmt.all()}),bind:(...args)=>({first:()=>stmt.get(...args),run:()=>({meta:stmt.run(...args)})})};
 }},MV_ORIGIN:origin,MV_KIT_FORM_ID:'1234',MV_KIT_FORM_NAME:'Vault',MV_KIT_FORM_URL:'https://fixture.kit.com/vault',
 MV_RULES_URL:'https://www.jaytreebooks.com/rules.html',MV_KIT_API_KEY:'fixture',R27_ID_KEY:crypto.randomUUID(),R27_PUBLIC_KEY:'{}',R27_WORKER_HASH:createHash('sha256').update(token).digest('hex'),R27_WORKER_EXPIRES:2000000000};
 db.exec("UPDATE r27_gate SET open=1,rules_ready=1,heartbeat=0;INSERT INTO r27_stock VALUES('fixture','live','audiobook','GejHn','fake')");
 const job=async action=>await (await route(new Request(origin+'/pilot-worker/'+action,{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:'{}'}),env)).json();
 const live=async()=>await (await route(new Request(origin+'/health'),env)).json();
 assert.equal((await live()).open,false);
 await start();
 assert.equal((await live()).open,true);
 assert.equal((await job('claim')).job,null);
 assert.equal((await claim(d)).id,id);
 assert.deepEqual((await job('reconcile')).jobs,[]);
 await job('heartbeat');
 db.exec('UPDATE mv_delivery SET checked=unixepoch()-151');
 assert.equal((await live()).open,false);
 db.exec("UPDATE r27_outbox SET state='sent'");
 await switchTo(d,'cloud','owner');
 assert.equal((await live()).open,true);
});
test('scheduled and immediate service use one ledger with actual bundle and stub transport',{skip:!process.env.MV_TEST_BUNDLE},async t=>{
 const {db}=fixture(t);
 const dbApi={prepare(sql){
  const st=db.prepare(sql);
  return {first:()=>st.get(),run:()=>st.run(),all:()=>({results:st.all()}),bind:(...args)=>({first:()=>st.get(...args),run:()=>st.run(...args)})};
 }};
 const subtle=crypto.subtle,params={name:'RSA-OAEP',hash:'SHA-256',modulusLength:3072,publicExponent:new Uint8Array([1,0,1])};
 const pair=()=>subtle.generateKey(params,true,['encrypt','decrypt']);
 const recipient=await pair(),wrap=await pair(),jwk=await subtle.exportKey('jwk',recipient.privateKey);
 const b64=b=>Buffer.from(b).toString('base64'),str=x=>Buffer.from(JSON.stringify(x));
 const aes=await subtle.generateKey({name:'AES-GCM',length:256},true,['encrypt']);
 const iv=crypto.getRandomValues(new Uint8Array(12));
 const stock=Array.from({length:10},(_,i)=>({id:'tier-100-'+String(i+1).padStart(3,'0'),hash:String(i).repeat(64),code:'DEMO'+i}));
 for(const item of stock)db.prepare("INSERT INTO r27_stock VALUES(?,'live','audiobook','GejHn',?)").run(item.id,item.hash);
 const gift=b64(readFileSync(process.env.MV_TEST_BUNDLE));
 const envelope={iv:b64(iv),wrap:b64(await subtle.encrypt(params,wrap.publicKey,await subtle.exportKey('raw',aes))),data:b64(await subtle.encrypt({name:'AES-GCM',iv,additionalData:Buffer.from('JayTree-MV-20261213')},aes,str({stock,jwk,gift})))};
 db.prepare("INSERT INTO mv_assets VALUES('chunk0',?)").run(JSON.stringify(envelope));
 const env={VAULT_DB:dbApi,R27_PUBLIC_KEY:JSON.stringify(await subtle.exportKey('jwk',recipient.publicKey)),MV_UNWRAP_KEY:b64(await subtle.exportKey('pkcs8',wrap.privateKey)),MV_RESEND_API_KEY:{get:async()=> 're_fixture'}};
 const mail=[];
 t.mock.method(globalThis,'fetch',async(url,opts)=>{
  assert.equal(url,'https://api.resend.com/emails');mail.push(JSON.parse(opts.body));
  return Response.json({id:crypto.randomUUID()});
 });
 await cloud.scheduled({},env);
 assert.equal(mail.length,0);
 db.prepare("INSERT INTO mv_canary VALUES(1,'armed',?)").run('e'.repeat(64));
 await cloud.scheduled({},env);await cloud.scheduled({},env);
 assert.equal(mail.length,1);assert.equal(mail[0].attachments[0].content===gift,true);
 assert.equal(mail[0].text.includes('DEMO'),false);
 db.exec("UPDATE mv_canary SET state='verified'");
 await cloud.scheduled({},env);
 const email='reader@example.invalid',expires=db.prepare('SELECT expires FROM r27_entries').get().expires;
 const seal=async x=>b64(await subtle.encrypt(params,recipient.publicKey,str(x)));
 db.prepare('UPDATE r27_outbox SET sealed=?').run(await seal({email,expires,proof:identity}));
 db.prepare('UPDATE r27_entries SET email_cipher=?').run(await seal({email,identity}));
 assert.equal((await switchTo(dbApi,'owner','cloud')).sender,'cloud');
 const immediate=async()=>cloud.fetch(new Request('https://delivery.internal/drain',{method:'POST'}),env);
 await Promise.all([cloud.scheduled({},env),immediate()]);
 assert.equal(mail.length,2);assert.equal(mail[1].to[0],email);assert.ok(mail[1].text.includes(identity));
 db.prepare("INSERT INTO r27_awards VALUES(?,'live','audiobook',?,unixepoch())").run(identity,stock[0].id);
 await immediate();await cloud.scheduled({},env);
 assert.equal(mail.length,3);assert.ok(mail[2].text.includes('DEMO0'));
 assert.equal(mail[2].attachments[0].content===gift,true);
 assert.equal(db.prepare("SELECT count(*) n FROM r27_outbox WHERE state='sent'").get().n,2);
});

 test('transport uses manual redirects and reports only safe status categories',async()=>{
 const events=[]; const msg={to:'test@example.invalid',subject:'test',text:'fixture'};
 let calls=0;
 assert.equal(await transmit('re_fake',msg,id,null,async(url,opts)=>{calls++;assert.equal(opts.redirect,'manual');return new Response(null,{status:302,headers:{location:'https://example.invalid'}})},e=>events.push(e)),false);
 assert.equal(calls,1);assert.deepEqual(events,[{kind:'http_error',status:302,attempt:1}]);
 events.length=0;
 assert.equal(await transmit('re_fake',msg,id,null,async()=>new Response('private provider payload',{status:401}),e=>events.push(e)),false);
 assert.deepEqual(events,[{kind:'http_error',status:401,attempt:1}]);
 events.length=0;
 assert.equal(await transmit('re_fake',msg,id,null,async()=>{throw new DOMException('private exception','TimeoutError')},e=>events.push(e)),false);
 assert.deepEqual(events,[{kind:'timeout',status:null,attempt:1},{kind:'timeout',status:null,attempt:2}]);
});
test('cloud heartbeat allows real award with stopped owner; owner cannot settle cloud claim',async t=>{
 const {db,d,start}=fixture(t);
 const origin='https://fixture.example',token='b'.repeat(64),email='reader@example.invalid';
 const pair=await crypto.subtle.generateKey({name:'RSA-OAEP',modulusLength:3072,publicExponent:new Uint8Array([1,0,1]),hash:'SHA-256'},true,['encrypt','decrypt']);
 const env={MV_DELIVERY:{},VAULT_DB:{prepare(sql){const st=db.prepare(sql);return {first:()=>st.get(),all:()=>({results:st.all()}),bind:(...args)=>({first:()=>st.get(...args),run:()=>({meta:st.run(...args)})})}}},MV_ORIGIN:origin,MV_KIT_FORM_ID:'1234',MV_KIT_FORM_NAME:'Vault',MV_KIT_FORM_URL:'https://fixture.kit.com/vault',MV_RULES_URL:'https://www.jaytreebooks.com/rules.html',MV_KIT_API_KEY:'fixture',R27_ID_KEY:crypto.randomUUID(),R27_PUBLIC_KEY:JSON.stringify(await crypto.subtle.exportKey('jwk',pair.publicKey)),R27_WORKER_HASH:createHash('sha256').update(token).digest('hex'),R27_WORKER_EXPIRES:2000000000};
 db.exec("UPDATE r27_gate SET open=1,rules_ready=1,heartbeat=0;INSERT INTO r27_stock VALUES('fixture','live','audiobook','GejHn','fake')");
 await start(); assert.equal((await claim(d)).id,id);
 const settle=await route(new Request(origin+'/pilot-worker/settle',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify({id,state:'uncertain'})}),env);
 assert.equal(settle.status,409);assert.equal(db.prepare('SELECT state FROM r27_outbox').get().state,'sending');
 db.exec('DELETE FROM r27_outbox; DELETE FROM r27_entries');
 let cookie='',csrf='';
 async function call(action,data){const res=await route(new Request(origin+'/api/mystery-vault/'+action,{method:data?'POST':'GET',headers:{cookie,origin,'X-Vault-CSRF':csrf,'Content-Type':'application/json'},...(data?{body:JSON.stringify(data)}:{})}),env);cookie=res.headers.get('set-cookie')?.split(';')[0]||cookie;const out=await res.json();csrf=out.csrf||csrf;return out}
 assert.equal((await call('status')).open,true);
 assert.equal((await call('entry',{email,marketingConsent:true,eligible:true})).state,'pending');
 const sealed=db.prepare('SELECT sealed FROM r27_outbox').get().sealed;
 const proof=JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:'RSA-OAEP'},pair.privateKey,Buffer.from(sealed,'base64')))).proof;
 db.exec("UPDATE r27_outbox SET state='sent',receipt='fixture'");
 assert.equal((await call('confirm',{proof})).state,'confirmed');
 t.mock.method(globalThis,'fetch',async()=>Response.json({pagination:{has_next_page:false},forms:[{id:1234,name:'Vault',archived:false,embed_url:env.MV_KIT_FORM_URL}],subscribers:[{email_address:email,id:42,state:'active'}]}));
 const award=await call('spin',{email});assert.equal(award.recorded,true);assert.equal(db.prepare('SELECT count(*) n FROM r27_awards').get().n,1);
 db.exec('UPDATE mv_delivery SET checked=unixepoch()-151');assert.equal((await call('spin',{email})).error,'WORKER_OFFLINE');
});
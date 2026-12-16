import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {route} from './router.mjs';
import {migration,render} from './cloud-delivery.mjs';
import {instantMigration,availableStock} from './instant.mjs';
import {page,instantClient} from './subscriber-page.mjs';
const origin='https://fixture.example',email='reader@example.invalid';
async function fixture(t,number){
 const db=new DatabaseSync(':memory:');t.after(()=>db.close());
 for(const sql of [...JSON.parse(readFileSync('schema.json')),...migration,...instantMigration,...instantMigration])db.exec(sql);
 db.exec("UPDATE r27_gate SET open=1,rules_ready=1,heartbeat=0; UPDATE mv_delivery SET sender='cloud',checked=unixepoch(); INSERT INTO r27_stock VALUES('free1','live','audiobook','GejHn','fake')");
 const pair=await crypto.subtle.generateKey({name:'RSA-OAEP',modulusLength:3072,publicExponent:new Uint8Array([1,0,1]),hash:'SHA-256'},true,['encrypt','decrypt']);
 const env={MV_DELIVERY:{},MV_INSTANT_SPIN:'1',VAULT_DB:{prepare(sql){const st=db.prepare(sql);return {first:()=>st.get(),all:()=>({results:st.all()}),bind:(...args)=>({first:()=>st.get(...args),run:()=>({meta:st.run(...args)})})}}},MV_ORIGIN:origin,MV_KIT_FORM_ID:'1234',MV_KIT_FORM_NAME:'Vault',MV_KIT_FORM_URL:'https://fixture.kit.com/vault',MV_RULES_URL:'https://www.jaytreebooks.com/rules.html',MV_KIT_API_KEY:'fixture',R27_ID_KEY:crypto.randomUUID(),R27_PUBLIC_KEY:JSON.stringify(await crypto.subtle.exportKey('jwk',pair.publicKey)),R27_WORKER_HASH:'a'.repeat(64),R27_WORKER_EXPIRES:2000000000};
 const random=crypto.getRandomValues.bind(crypto);
 t.mock.method(crypto,'getRandomValues',a=>a.length===1?(a[0]=number,a):random(a));
 let active=false,created=false,fail=false;const calls=[];
 t.mock.method(globalThis,'fetch',async(url,options)=>{
  const u=new URL(url);assert.equal(u.origin,'https://api.kit.com');calls.push([u.pathname,options.method]);
  const member={email_address:email,id:42,state:active?'active':'inactive'};
  const pag=(k,v)=>Response.json({[k]:v,pagination:{has_next_page:false}});
  if(u.pathname==='/v4/forms')return pag('forms',[{id:1234,name:'Vault',archived:false,embed_url:env.MV_KIT_FORM_URL}]);
  if(u.pathname==='/v4/subscribers'&&options.method==='GET')return pag('subscribers',created?[member]:[]);
  if(u.pathname==='/v4/subscribers'&&options.method==='POST'){assert.equal(JSON.parse(options.body).state,'active');created=true;active=true;return Response.json({subscriber:{...member,state:'active'}},{status:201})}
  if(u.pathname==='/v4/forms/1234/subscribers/42')return fail?new Response(null,{status:503}):Response.json({subscriber:member},{status:201});
  if(u.pathname==='/v4/forms/1234/subscribers')return pag('subscribers',active?[member]:[]);
  throw Error('unexpected provider call');
 });
 const session=()=>{
  let cookie='',csrf='';
  return async(action,b)=>{
   const res=await route(new Request(origin+'/api/mystery-vault/'+action,{method:b?'POST':'GET',headers:{cookie,origin,'X-Vault-CSRF':csrf,'Content-Type':'application/json','CF-Connecting-IP':'192.0.2.8'},...(b?{body:JSON.stringify(b)}:{})}),env);
   cookie=res.headers.get('set-cookie')?.split(';')[0]||cookie;
   const out=await res.json();csrf=out.csrf||csrf;return out;
  };
 };
 return {db,env,session,pair,calls,activate:()=>active=true,deactivate:()=>active=false,fail:()=>fail=true};
}
const input={email,eligible:true,marketingConsent:true};
for(const [number,tier,code] of [[0,'ten','JTBOOK10'],[59,'fifteen','JTBOOK15'],[79,'twenty','JTBOOK20'],[91,'twentyfive','JTBOOK25']]){
 test('instant '+tier+' award: no extra email, no inventory use, no reroll',async t=>{
  const f=await fixture(t,number),call=f.session();
  assert.equal((await call('status')).instant,true);
  assert.equal((await call('instant',{...input,marketingConsent:false})).error,'CONSENT_REQUIRED');
  assert.equal(f.calls.length,0);
  const award=await call('instant',input);assert.equal(award.outcome,tier);assert.equal(award.code,code);assert.equal(f.calls.filter(x=>x[0]==='/v4/subscribers'&&x[1]==='POST').length,1);
  assert.equal(f.db.prepare('SELECT count(*) n FROM r27_outbox').get().n,0);
  assert.equal(f.db.prepare('SELECT count(*) n FROM r27_entries').get().n,0);
  assert.equal(f.db.prepare('SELECT count(*) n FROM r27_awards').get().n,0);
  assert.equal(f.db.prepare('SELECT count(*) n FROM mv47_draws').get().n,1);
  const count=f.calls.length;assert.deepEqual(await call('instant',input),award);assert.equal(f.calls.length,count);
  assert.deepEqual((await call('status')).award,award);
  const other=f.session();await other('status');assert.ok((await other('instant',input)).error);assert.ok((await other('entry',input)).error);assert.equal(f.calls.length,count);
 });
}
test('free prize reserves capacity without allocating a code until mailbox proof and active Kit membership',async t=>{
 const f=await fixture(t,99),call=f.session();await call('status');
 const award=await call('instant',input);assert.equal(award.outcome,'audiobook');assert.equal(award.requiresClaim,true);assert.equal('code' in award,false);
 assert.equal(f.db.prepare('SELECT count(*) n FROM r27_awards').get().n,0);
 assert.equal(f.db.prepare('SELECT '+availableStock(true)+' AS n').get().n,0);
 const row=f.db.prepare("SELECT o.*,e.expires FROM r27_outbox o JOIN r27_entries e ON e.id=o.identity").get();
 assert.equal(row.kind,'confirmation');assert.equal(f.db.prepare('SELECT count(*) n FROM r27_outbox').get().n,1);
 const data=JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:'RSA-OAEP'},f.pair.privateKey,Buffer.from(row.sealed,'base64'))));
 assert.equal(data.instant,true);assert.equal(data.email,email);
 const msg=await render({...row,state:'sending'},{privateKey:f.pair.privateKey});
 assert.match(msg.text,/https:\/\/jaytree-mystery-vault\.jaytreebooks\.workers\.dev\/#claim=[a-f0-9]{64}/);
 assert.ok(msg.text.includes('\n'));assert.ok(!msg.text.includes('\\n'));
 const claimant=f.session();await claimant('status');
 assert.equal((await claimant('claim',{proof:'a'.repeat(64),email})).error,'PROOF');
 assert.equal((await claimant('claim',{proof:data.proof,email:'other@example.invalid'})).error,'PROOF');
 f.deactivate(); assert.ok((await claimant('claim',{proof:data.proof,email})).error);
 assert.equal(f.db.prepare('SELECT count(*) n FROM r27_awards').get().n,0);
 f.db.exec("UPDATE r27_outbox SET state='sent',receipt='fixture'");
 f.activate();
 const prize=await claimant('claim',{proof:data.proof,email});assert.equal(prize.requiresClaim,false);assert.equal('code' in prize,false);
 assert.equal(f.db.prepare('SELECT count(*) n FROM r27_awards').get().n,1);
 assert.equal(f.db.prepare("SELECT count(*) n FROM r27_outbox WHERE kind='reward'").get().n,1);
 assert.equal((await claimant('claim',{proof:data.proof,email})).requiresClaim,false);
 assert.equal(f.db.prepare("SELECT count(*) n FROM r27_outbox WHERE kind='reward'").get().n,1);
});
test('ambiguous Kit result quarantines intent; no duplicate enrollment or reward',async t=>{
 const f=await fixture(t,0);f.fail();const call=f.session();await call('status');
 assert.equal((await call('instant',input)).error,'SIGNUP_UNAVAILABLE');
 assert.equal(f.db.prepare('SELECT state FROM mv47_draws').get().state,'review');
 const count=f.calls.length;assert.ok((await call('instant',input)).error);assert.equal(f.calls.length,count);
 const s=await call('status');assert.equal(s.state,'pendingSignup');assert.equal(s.signupReview,true);assert.equal(f.db.prepare('SELECT count(*) n FROM r27_outbox').get().n,0);
});
test('feature flag is off by default and instant client is valid JS',()=>{
 assert.doesNotThrow(()=>new Function(instantClient));
 assert.match(page('https://fixture.kit.com/vault','https://www.jaytreebooks.com/rules.html',true),/id="claim-form"/);
 assert.match(instantClient,/SUBSCRIBE & SPIN/);
 assert.doesNotMatch(page('https://fixture.kit.com/vault','https://www.jaytreebooks.com/rules.html'),/id="claim-form"/);
});

 test('free reservation is not consumed by another entry; drain mode keeps claim access',async t=>{
 const f=await fixture(t,99),call=f.session();await call('status');
 const a=await call('instant',input);assert.equal(a.requiresClaim,true);
 const count=f.calls.length;const other=f.session();await other('status');
 assert.ok((await other('instant',{...input,email:'other@example.invalid'})).error);assert.equal(f.calls.length,count);
 f.env.MV_INSTANT_SPIN='drain';assert.ok((await other('instant',{...input,email:'other@example.invalid'})).error);
 const sealed=f.db.prepare("SELECT sealed FROM r27_outbox WHERE kind='confirmation'").get().sealed;
 const p=JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:'RSA-OAEP'},f.pair.privateKey,Buffer.from(sealed,'base64'))));
 f.activate();f.db.exec("UPDATE r27_outbox SET state='sent',receipt='fixture'");
 const results=await Promise.all([other('claim',{proof:p.proof,email}),call('claim',{proof:p.proof,email})]);
 assert.ok(results.some(x=>x.requiresClaim===false));assert.equal(f.db.prepare('SELECT count(*) n FROM r27_awards').get().n,1);
 assert.equal(f.db.prepare("SELECT count(*) n FROM r27_outbox WHERE kind='reward'").get().n,1);
});

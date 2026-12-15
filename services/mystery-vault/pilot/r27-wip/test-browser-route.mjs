import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync,mkdtempSync,rmSync} from 'node:fs';
import {createServer} from 'node:http';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {route} from './router.mjs';

// Local fixtures only. Exercise real HTTP cookies, DOM, fetch, worker logic and SQL.
test('Chrome to router to SQLite with mock Kit and a synthetic mailbox',async t=>{
 const db=new DatabaseSync(':memory:');
 t.after(()=>db.close());
 for(const sql of JSON.parse(readFileSync(new URL('schema.json',import.meta.url))))db.exec(sql);
 const pair=await crypto.subtle.generateKey({name:'RSA-OAEP',modulusLength:3072,publicExponent:new Uint8Array([1,0,1]),hash:'SHA-256'},true,['encrypt','decrypt']);
 const env={VAULT_DB:{prepare(sql){
  const stmt=db.prepare(sql);
  return {bind(...args){return {first:()=>stmt.get(...args),run:()=>({meta:stmt.run(...args)})}},
   first:()=>stmt.get(),all:()=>({results:stmt.all()})}
 }},R27_ID_KEY:crypto.randomUUID(),R27_PUBLIC_KEY:JSON.stringify(await crypto.subtle.exportKey('jwk',pair.publicKey)),
 R27_WORKER_HASH:'a'.repeat(64),R27_WORKER_EXPIRES:Math.floor(Date.now()/1000)+120,
 MV_KIT_API_KEY:'fixture',MV_KIT_FORM_ID:'123',MV_KIT_FORM_NAME:'Subscriber Rewards',
 MV_KIT_FORM_URL:'https://fixture.kit.com/abcd',MV_RULES_URL:'https://www.jaytreebooks.com/rules.html'};
 for(const tier of ['ten','fifteen','twenty','twentyfive','audiobook'])
  for(let i=0;i<10;i++)db.prepare("INSERT INTO r27_stock VALUES(?,'live',?,'GejHn',?)").run(tier+i,tier,'a'.repeat(64));
 db.exec('UPDATE r27_gate SET open=1,rules_ready=1,heartbeat=unixepoch()');
 const email='fixture@example.invalid';
 t.mock.method(globalThis,'fetch',async url=>{
  assert.equal(new URL(url).hostname,'api.kit.com');
  return Response.json({pagination:{has_next_page:false},forms:[{id:123,name:env.MV_KIT_FORM_NAME,archived:false,embed_url:env.MV_KIT_FORM_URL}],
   subscribers:[{email_address:email,id:42,state:'active'}]});
 });
 const paths=[];
 const server=createServer(async(req,res)=>{
  try{
   const parts=[];for await(const p of req)parts.push(p);
   const headers=new Headers(req.headers);
   if(headers.get('origin')===local)headers.set('origin',env.MV_ORIGIN);
   const r=await route(new Request(env.MV_ORIGIN+req.url,{method:req.method,headers,
     body:parts.length?Buffer.concat(parts):undefined}),env);
   paths.push(req.url+' '+r.status);
   let body=await r.text();
   if(req.url==='/mystery-vault.js')body+=`
const submitWhenReady=setInterval(()=>{
 if(session?.state==='new'){
  clearInterval(submitWhenReady);
  $('email').value='fixture@example.invalid';$('consent').checked=$('eligible').checked=true;
  entry.requestSubmit();
 }
},25);
const inbox=new BroadcastChannel('fixture');
const check=async()=>{
 const message=await fetch('/fixture-mail.json');
 if(message.ok){$('proof').value=(await message.json()).proof;$('verify').requestSubmit()}
};
const watch=setInterval(()=>{
 if(session?.state==='pending'&&!running){clearInterval(watch);check()}
},25);
const drawOnce=setInterval(()=>{
 if(session?.state==='confirmed'&&!running){clearInterval(drawOnce);motion.checked=true;btn.click();btn.click()}
},25);`;
   if(req.url==='/fixture-mail.json'){
    const row=db.prepare("SELECT sealed FROM r27_outbox WHERE kind='confirmation'").get();
    const bytes=await crypto.subtle.decrypt({name:'RSA-OAEP'},pair.privateKey,Buffer.from(row.sealed,'base64'));
    const mail=JSON.parse(new TextDecoder().decode(bytes));
    assert.equal(mail.email,email);
    res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify({proof:mail.proof}));return;
   }
   res.writeHead(r.status,Object.fromEntries(r.headers));res.end(body);
  }catch{res.writeHead(500);res.end()}
 });
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 t.after(()=>{server.closeAllConnections();server.close()});
 const local='http://127.0.0.1:'+server.address().port;
 env.MV_ORIGIN=local.replace('http:','https:');
 const dir=mkdtempSync(join(tmpdir(),'vault-http-test-'));
 t.after(()=>rmSync(dir,{recursive:true,force:true,maxRetries:5}));
 const out=await promisify(execFile)(process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',
  ['--headless','--no-first-run','--disable-background-networking','--user-data-dir='+dir,'--virtual-time-budget=6000','--dump-dom',local+'/'],{timeout:18000});
 assert.ok(out.stdout.includes('data-state="complete"'),paths.join(','));
 assert.equal(db.prepare('SELECT count(*) AS n FROM r27_awards').get().n,1);
 assert.equal(db.prepare("SELECT count(*) AS n FROM r27_outbox WHERE kind='reward'").get().n,Number(db.prepare('SELECT tier FROM r27_awards').get().tier==='audiobook'));
});

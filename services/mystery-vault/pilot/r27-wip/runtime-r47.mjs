// Local Cloudflare workerd + D1 acceptance. All provider requests are intercepted.
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {readFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {migration} from './cloud-delivery.mjs';
import {instantMigration} from './instant.mjs';
const [tools,bundle]=process.argv.slice(2).map(x=>resolve(x));
const {Miniflare,Response}=createRequire(join(tools,'package.json'))('miniflare');
const origin='https://fixture.example',formId='1234',formName='Vault',formUrl='https://fixture.kit.com/vault';
const pair=await crypto.subtle.generateKey({name:'RSA-OAEP',modulusLength:3072,publicExponent:new Uint8Array([1,0,1]),hash:'SHA-256'},true,['encrypt','decrypt']);
const subscribers=new Map(),ids=new Map(),forms=new Set();let sends=0,serviceCalls=0;
const page=(key,v)=>Response.json({[key]:v,pagination:{has_next_page:false}});
const mf=new Miniflare({host:'127.0.0.1',modules:true,script:readFileSync(bundle,'utf8'),compatibilityDate:'2025-11-01',d1Databases:['VAULT_DB'],
 bindings:{MV_INSTANT_SPIN:'1',MV_ORIGIN:origin,MV_KIT_FORM_ID:formId,MV_KIT_FORM_NAME:formName,MV_KIT_FORM_URL:formUrl,MV_RULES_URL:'https://www.jaytreebooks.com/rules.html',MV_KIT_API_KEY:'fixture',R27_ID_KEY:crypto.randomUUID(),R27_PUBLIC_KEY:JSON.stringify(await crypto.subtle.exportKey('jwk',pair.publicKey)),R27_WORKER_HASH:'a'.repeat(64),R27_WORKER_EXPIRES:'2000000000'},
 serviceBindings:{MV_DELIVERY:async req=>{assert.equal(req.url,'https://delivery.internal/drain');serviceCalls++;return new Response(null,{status:204})}},
 outboundService:async req=>{
  const u=new URL(req.url);assert.equal(u.origin,'https://api.kit.com');assert.equal(req.headers.get('X-Kit-Api-Key'),'fixture');
  if(u.pathname==='/v4/forms')return page('forms',[{id:1234,name:formName,archived:false,embed_url:formUrl}]);
  if(u.pathname==='/v4/subscribers'&&req.method==='GET'){const v=subscribers.get(u.searchParams.get('email_address'));return page('subscribers',v?[v]:[])}
  if(u.pathname==='/v4/subscribers'&&req.method==='POST'){const body=await req.json();assert.equal(body.state,'active');const v={id:subscribers.size+1,email_address:body.email_address,state:'active'};subscribers.set(v.email_address,v);ids.set(v.id,v);return Response.json({subscriber:v},{status:201})}
  if(u.pathname==='/v4/forms/1234/subscribers'&&req.method==='GET')return page('subscribers',[...forms].map(i=>ids.get(i)).filter(x=>x.state==='active'));
  const match=/^\/v4\/forms\/1234\/subscribers\/(\d+)$/.exec(u.pathname);
  if(match&&req.method==='POST'){const id=Number(match[1]);assert.ok(ids.has(id));if(!forms.has(id))sends++;forms.add(id);return Response.json({subscriber:ids.get(id)},{status:201})}
  throw Error('Unexpected fixture call');
 }
});
try{
 const db=await mf.getD1Database('VAULT_DB');
 for(const sql of [...JSON.parse(readFileSync(new URL('schema.json',import.meta.url))),...migration,...instantMigration,...instantMigration])await db.prepare(sql).run();
 await db.prepare("UPDATE r27_gate SET open=1,rules_ready=1,heartbeat=0").run();
 await db.prepare("UPDATE mv_delivery SET sender='cloud',checked=unixepoch()").run();
 for(let i=1;i<=10;i++)await db.prepare("INSERT INTO r27_stock VALUES(?,'live','audiobook','GejHn',?)").bind('fixture-'+i,'a'.repeat(64)).run();
 const call=async session=>{
  const r=await mf.dispatchFetch(origin+'/api/mystery-vault/status');const s=await r.json();assert.equal(s.open,true);assert.equal(s.instant,true);
  const cookie=r.headers.get('set-cookie').split(';')[0];
  return async(action,body)=>{const p=await mf.dispatchFetch(origin+'/api/mystery-vault/'+action,{method:'POST',headers:{cookie,origin,'X-Vault-CSRF':s.csrf,'Content-Type':'application/json','CF-Connecting-IP':'192.0.2.'+session},body:JSON.stringify(body)});return {http:p.status,data:await p.json()}};
 };
 let discount=0,free=0;
 for(let i=1;i<=100&&!free;i++){
  const email='fixture'+i+'@example.invalid';const c=await call(i),input={email,eligible:true,marketingConsent:true};
  const {http,data:a}=await c('instant',input);assert.equal(http,200,JSON.stringify(a));
  if(a.outcome!=='audiobook'){
   assert.match(a.code,/^JTBOOK(10|15|20|25)$/);assert.equal((await c('instant',input)).data.code,a.code);discount++;continue;
  }
  assert.equal(a.requiresClaim,true);assert.equal('code' in a,false);
  const row=await db.prepare("SELECT o.*,e.expires FROM r27_outbox o JOIN r27_entries e ON e.id=o.identity WHERE o.kind='confirmation'").first();
  const claim=JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:'RSA-OAEP'},pair.privateKey,Buffer.from(row.sealed,'base64'))));
  assert.equal(claim.email,email);assert.equal(claim.instant,true);
  const before=await db.prepare("SELECT count(*) AS n FROM r27_awards").first();assert.equal(before.n,0);
  const newBrowser=await call(200);subscribers.get(email).state='inactive';assert.notEqual((await newBrowser('claim',{email,proof:claim.proof})).http,200);
  subscribers.get(email).state='active';
  await db.prepare("UPDATE r27_outbox SET state='sent',receipt='fixture' WHERE id=?").bind(row.id).run();
  const award=await newBrowser('claim',{email,proof:claim.proof});assert.equal(award.http,200,JSON.stringify(award.data));assert.equal(award.data.requiresClaim,false);assert.equal('code' in award.data,false);
  const jobs=await db.prepare("SELECT count(*) AS n FROM r27_outbox WHERE kind='reward'").first();assert.equal(jobs.n,1);free++;
 }
 assert.ok(discount||free);assert.equal(sends,subscribers.size);assert.ok(serviceCalls>0);
 console.log(JSON.stringify({exactBundle:true,localWorkerd:true,localD1:true,syntheticKit:true,syntheticDelivery:true,discount,free,formAdds:sends,serviceCalls}));
}finally{await mf.dispose()}

// Single D1 outbox shared with the existing owner-session dispatcher.
// Access only via a private service binding or scheduled handler.
const requireOk=x=>{if(!x)throw Error('invalid delivery')};
export function unpack(s){
 if(typeof Uint8Array.fromBase64==='function')return Uint8Array.fromBase64(s);
 const b=atob(s),u=new Uint8Array(b.length);
 for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);
 return u;
}
const hex=b=>Array.from(new Uint8Array(b),x=>x.toString(16).padStart(2,'0')).join('');
export const digest=async b=>hex(await crypto.subtle.digest('SHA-256',b));
const utf=s=>new TextEncoder().encode(s);
export async function openInventory(envelope,key,rows,publicKey){
 const rsa=await crypto.subtle.importKey('pkcs8',unpack(key),{name:'RSA-OAEP',hash:'SHA-256'},false,['decrypt']);
 const raw=await crypto.subtle.decrypt({name:'RSA-OAEP'},rsa,unpack(envelope.wrap));
 const aes=await crypto.subtle.importKey('raw',raw,'AES-GCM',false,['decrypt']);
 const bytes=await crypto.subtle.decrypt({name:'AES-GCM',iv:unpack(envelope.iv),additionalData:utf('JayTree-MV-20261213')},aes,unpack(envelope.data));
 const {jwk,stock,gift}=JSON.parse(new TextDecoder().decode(bytes));
 requireOk(jwk.n===publicKey.n&&jwk.e===publicKey.e&&jwk.kty==='RSA');
 const privateKey=await crypto.subtle.importKey('jwk',jwk,{name:'RSA-OAEP',hash:'SHA-256'},false,['decrypt']);
 requireOk(rows.length===10&&stock.length===10&&new Set(stock.map(x=>x.code)).size===10);
 const index=new Map(stock.map(x=>[x.id,x]));
 for(const row of rows){
  const item=index.get(row.id);
  requireOk(/^tier-100-0(0[1-9]|10)$/.test(row.id)&&item&&item.hash===row.journal_hash&&/^[A-Za-z0-9_-]{3,80}$/.test(item.code));
 }
 return {privateKey,index,gift};
}
export async function render(job,inventory){
 requireOk(job.scope==='live'&&job.state==='sending'&&/^[0-9a-f]{64}$/.test(job.identity));
 const decoded=await crypto.subtle.decrypt({name:'RSA-OAEP'},inventory.privateKey,unpack(job.sealed));
 const data=JSON.parse(new TextDecoder().decode(decoded));
 const to=data.email;
 requireOk(typeof to==='string'&&to.length<=150&&/^[a-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[a-z0-9-]+(?:\.[a-z0-9-]+)+$/.test(to));
 if(job.kind==='confirmation'){
  requireOk(/^confirmation:[a-f0-9]{64}$/.test(job.id)&&/^[a-f0-9]{64}$/.test(data.proof));
  requireOk(data.expires===job.expires&&data.expires>Date.now()/1000+15&&data.expires<=Date.now()/1000+(data.instant===true?86430:930));
  if(data.instant===true)return {to,subject:'Claim your free JayTree audiobook',text:'You won a free copy of Second Draft in the Mystery Vault. Open this private claim link within 24 hours. If you previously subscribed but remained unconfirmed, use your earlier Kit confirmation link first:\n\nhttps://jaytree-mystery-vault.jaytreebooks.workers.dev/#claim='+data.proof+'\n\nEnter the same email address to claim. No verification code to paste. If you did not request this prize, ignore this email.'};
  return {to,subject:'Your JayTree Mystery Vault verification code',text:'Paste this code into the Vault tab where you requested it. It expires 15 minutes after your request.\n\n'+data.proof+'\n\nIf you did not request this code, ignore this email.'};
 }
 const item=inventory.index.get(job.stock_id);
 requireOk(job.kind==='reward'&&job.id==='reward:'+job.identity&&job.identity===data.identity&&job.tier==='audiobook'&&job.product==='GejHn'&&item&&item.hash===job.journal_hash);
 return {to,subject:'Your Mystery Vault reward and The Last Checkout',text:'You won a free copy of the Second Draft audiobook, narrated by Vivian Arlow.\n\nVisit https://payhip.com/b/GejHn and enter your single-use coupon at checkout.\n\n'+item.code+'\n\nThis private code works once. Do not share it. Check that your total is zero before ordering. The attached ZIP contains The Last Checkout in PDF and EPUB.',gift:true};
}
export const migration=[
 "CREATE TABLE IF NOT EXISTS mv_canary (id INTEGER PRIMARY KEY CHECK(id=1),state TEXT NOT NULL CHECK(state IN ('armed','sending','accepted','uncertain','verified')),nonce TEXT NOT NULL)",
 "CREATE TABLE IF NOT EXISTS mv_assets (name TEXT PRIMARY KEY,body TEXT NOT NULL)",
 "CREATE TABLE IF NOT EXISTS mv_delivery (id INTEGER PRIMARY KEY CHECK(id=1),sender TEXT NOT NULL CHECK(sender IN ('owner','cloud')),checked INTEGER NOT NULL DEFAULT 0)",
 "INSERT OR IGNORE INTO mv_delivery(id,sender) VALUES(1,'owner')"
];
export const switchTo=async(db,from,to)=>db.prepare("UPDATE mv_delivery SET sender=? WHERE id=1 AND sender=? AND NOT EXISTS(SELECT 1 FROM r27_outbox WHERE state IN ('sending','uncertain')) AND (?='owner' OR (checked>=unixepoch()-120 AND EXISTS(SELECT 1 FROM mv_canary WHERE id=1 AND state='verified'))) RETURNING sender").bind(to,from,to).first();
export async function claim(db){
 const row=await db.prepare(`UPDATE r27_outbox SET state='sending' WHERE id=(
 SELECT o.id FROM r27_outbox o JOIN r27_entries e ON e.id=o.identity
 WHERE o.state='pending' AND o.scope='live' AND e.scope='live'
 AND (o.kind='reward' OR (e.confirmed=0 AND e.expires>unixepoch()+20))
 ORDER BY o.created,o.id LIMIT 1) AND state='pending'
 AND (SELECT sender FROM mv_delivery WHERE id=1)='cloud'
 AND NOT EXISTS(SELECT 1 FROM r27_outbox WHERE state IN ('sending','uncertain'))
 RETURNING id`).first();
 if(!row)return null;
 return db.prepare(`SELECT o.id,o.state,o.kind,o.identity,o.scope,o.sealed,e.expires,a.stock_id,a.tier,s.product,s.journal_hash
 FROM r27_outbox o JOIN r27_entries e ON e.id=o.identity
 LEFT JOIN r27_awards a ON o.kind='reward' AND a.identity=e.id
 LEFT JOIN r27_stock s ON a.stock_id=s.id AND s.scope='live' WHERE o.id=? AND o.state='sending'`).bind(row.id).first();
}
export async function drain(db,build,send){
 for(let i=0;i<3;i++){
  const job=await claim(db);
  if(!job)return 'idle';
  let state='uncertain';
  try{
   const message=await build(job);
   if(await send(message,job.id)===true)state='sent';
  }catch{}
  const result=await db.prepare("UPDATE r27_outbox SET state=?,receipt=? WHERE id=? AND state='sending' RETURNING state").bind(state,state==='sent'?'cloud-'+job.id:null,job.id).first();
  requireOk(result?.state===state);
  if(state!=='sent')return 'review';
 }
 return 'batch';
}

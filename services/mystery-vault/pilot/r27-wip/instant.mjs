import {signupKit} from '../../kit/r31/kit_signup.mjs';
// Additive ledger. No changes to existing entries, awards, outbox or stock.
export const instantMigration=[
 "CREATE TABLE IF NOT EXISTS mv47_draws(id TEXT PRIMARY KEY,sid TEXT UNIQUE NOT NULL,ip_hash TEXT NOT NULL,tier TEXT NOT NULL CHECK(tier IN ('ten','fifteen','twenty','twentyfive','audiobook')),state TEXT NOT NULL CHECK(state IN ('submitting','ready','review')),created INTEGER NOT NULL,expires INTEGER NOT NULL,email_cipher TEXT,proof_hash TEXT,proof_cipher TEXT,CHECK((tier='audiobook' AND email_cipher IS NOT NULL AND proof_hash IS NOT NULL AND proof_cipher IS NOT NULL) OR (tier!='audiobook' AND email_cipher IS NULL AND proof_hash IS NULL AND proof_cipher IS NULL)))",
 "CREATE INDEX IF NOT EXISTS mv47_draws_recent ON mv47_draws(ip_hash,created)",
 "CREATE TRIGGER IF NOT EXISTS mv47_free_entry AFTER UPDATE OF state ON mv47_draws WHEN OLD.state='submitting' AND NEW.state='ready' AND NEW.tier='audiobook' BEGIN INSERT INTO r27_entries(id,scope,sid,ip_hash,consent,email_cipher,proof_hash,proof_cipher,expires,created) VALUES(NEW.id,'live',NEW.sid,NEW.ip_hash,1,NEW.email_cipher,NEW.proof_hash,NEW.proof_cipher,NEW.expires,NEW.created); END"
];
export const enabled=env=>env.MV_INSTANT_SPIN==='1'&&Boolean(env.MV_DELIVERY);
export const availableStock=flag=>"(SELECT count(*) FROM r27_stock s WHERE s.scope='live' AND s.tier='audiobook' AND s.product='GejHn' AND NOT EXISTS(SELECT 1 FROM r27_awards a WHERE a.stock_id=s.id))"+(flag?"-(SELECT count(*) FROM mv47_draws d WHERE d.tier='audiobook' AND d.state IN ('submitting','ready') AND d.expires>unixepoch() AND NOT EXISTS(SELECT 1 FROM r27_awards a WHERE a.identity=d.id))":"");
const tierCodes=Object.freeze({ten:'JTBOOK10',fifteen:'JTBOOK15',twenty:'JTBOOK20',twentyfive:'JTBOOK25'});
export async function instantResult(db,row){
 if(row.state!=='ready')return null;
 const code=tierCodes[row.tier];
 const base={campaign:'MV-20261213',outcome:row.tier,recorded:true,storyIncluded:true};
 if(code)return {...base,delivery:'display',code};
 const a=await db.prepare("SELECT o.state FROM r27_awards a LEFT JOIN r27_outbox o ON o.id='reward:'||a.identity WHERE a.identity=?").bind(row.id).first();
 return {...base,delivery:a?.state==='sent'?'sent':'pending',requiresClaim:!a,claimExpired:!a&&row.expires<=Math.floor(Date.now()/1000)};
}
export async function instantSpin({db,env,request,b,sid,t,helpers}){
 const {check,mac,seal,token,couponTier,draw,effectiveHeartbeat}=helpers;
 check(Object.keys(b).length===3&&b.marketingConsent===true&&b.eligible===true&&typeof b.email==='string','CONSENT_REQUIRED');
 const email=b.email.trim().toLowerCase();
 check(email.length<=150&&/^[a-z0-9.!#$%&'*+/=?^_{}~-]{1,64}@[a-z0-9-]+(?:\.[a-z0-9-]+)+$/.test(email),'EMAIL');
 const id=await mac(env,'identity:live:'+email);
 const existing=await db.prepare('SELECT id,tier,state,expires FROM mv47_draws WHERE sid=?').bind(sid).first();
 if(existing){check(existing.id===id,'ENTRY_UNAVAILABLE');const result=await instantResult(db,existing);check(result,'ENTRY_UNAVAILABLE');return result}
 const ip=await mac(env,'ip:live:'+(request.headers.get('CF-Connecting-IP')||'unknown'));
 const tier=couponTier(draw()),expires=t+86400,free=tier==='audiobook';
 const proof=free?token():null;
 const encrypted=free?await seal(env,{email,identity:id}):null;
 const ph=free?await mac(env,'proof:'+proof):null;
 const cipher=free?await seal(env,{email,proof,expires,instant:true}):null;
 // One durable intent before any provider POST. No blind retry after an ambiguous provider response.
 // Fixed abuse bounds: 3 new intents/IP and 100 globally per rolling day.
 const row=await db.prepare("INSERT INTO mv47_draws(id,sid,ip_hash,tier,state,created,expires,email_cipher,proof_hash,proof_cipher) SELECT ?,?,?,?,'submitting',?,?,?,?,? WHERE NOT EXISTS(SELECT 1 FROM r27_entries WHERE id=? OR sid=?) AND (SELECT count(*) FROM mv47_draws WHERE ip_hash=? AND created>unixepoch()-86400)<3 AND (SELECT count(*) FROM mv47_draws WHERE created>unixepoch()-86400)<100 AND EXISTS(SELECT 1 FROM r27_gate WHERE id=1 AND open=1 AND rules_ready=1 AND "+effectiveHeartbeat(true)+">=? AND ("+availableStock(true)+")>0 AND NOT EXISTS(SELECT 1 FROM r27_outbox WHERE scope='live' AND state='uncertain')) ON CONFLICT DO NOTHING RETURNING id").bind(id,sid,ip,tier,t,expires,encrypted,ph,cipher,id,sid,ip,t-45).first();
 check(row?.id===id,'ENTRY_UNAVAILABLE');
 try{
  await signupKit({key:env.MV_KIT_API_KEY,formId:env.MV_KIT_FORM_ID,formName:env.MV_KIT_FORM_NAME,formUrl:env.MV_KIT_FORM_URL,email,consent:true});
  // Ready and free claim entry/outbox are atomic via the additive trigger.
  const ready=await db.prepare("UPDATE mv47_draws SET state='ready' WHERE id=? AND sid=? AND state='submitting' AND expires>unixepoch() RETURNING id,tier,state,expires").bind(id,sid).first();
  check(ready?.id===id,'ENTRY_UNAVAILABLE');
  return await instantResult(db,ready);
 }catch{
  await db.prepare("UPDATE mv47_draws SET state='review' WHERE id=? AND state='submitting'").bind(id).run();
  check(false,'SIGNUP_UNAVAILABLE');
 }
}
export async function claimInstant({db,env,b,t,helpers}){
 const {check,mac,valid,subscriber,effectiveHeartbeat}=helpers;
 check(Object.keys(b).length===2&&valid(b.proof)&&typeof b.email==='string','PROOF');
 const email=b.email.trim().toLowerCase(),id=await mac(env,'identity:live:'+email),ph=await mac(env,'proof:'+b.proof);
 const d=await db.prepare("SELECT d.id,d.tier,d.state,d.expires,e.consent FROM mv47_draws d JOIN r27_entries e ON e.id=d.id WHERE d.id=? AND d.tier='audiobook' AND d.state='ready' AND e.proof_hash=? AND d.expires>unixepoch()").bind(id,ph).first();
 check(d,'PROOF');
 const prior=await db.prepare("SELECT identity FROM r27_awards WHERE identity=?").bind(id).first();
 if(prior)return await instantResult(db,d);
 // A valid mailbox token plus active membership is required before releasing finite inventory.
 await subscriber(env,d,email);
 await db.prepare("INSERT INTO r27_awards(identity,scope,tier,stock_id,created) SELECT ?,'live','audiobook',(SELECT s.id FROM r27_stock s WHERE s.scope='live' AND s.tier='audiobook' AND s.product='GejHn' AND NOT EXISTS(SELECT 1 FROM r27_awards a WHERE a.stock_id=s.id) ORDER BY s.id LIMIT 1),? WHERE EXISTS(SELECT 1 FROM mv47_draws d JOIN r27_entries e ON e.id=d.id WHERE d.id=? AND d.tier='audiobook' AND d.state='ready' AND d.expires>unixepoch() AND e.proof_hash=?) AND EXISTS(SELECT 1 FROM r27_gate WHERE id=1 AND open=1 AND rules_ready=1 AND "+effectiveHeartbeat(true)+">=? AND NOT EXISTS(SELECT 1 FROM r27_outbox WHERE scope='live' AND state='uncertain')) ON CONFLICT(identity) DO NOTHING").bind(id,t,id,ph,t-45).run();
 const a=await db.prepare('SELECT identity FROM r27_awards WHERE identity=?').bind(id).first();check(a,'AWARD');
 await db.prepare('UPDATE r27_entries SET confirmed=1 WHERE id=? AND proof_hash=?').bind(id,ph).run();
 return await instantResult(db,d);
}

import {signupKit} from './kit_signup.mjs';
// Temporary owner-approved one-recipient test. No production DB, no coupon operations.
const email='jaytreebooks@gmail.com', formId='10338926';
const formName='JayTree Mystery Vault - Subscriber Rewards',formUrl='https://jaytree-books.kit.com/9053222398';
const base='https://api.kit.com/v4/';
const json=(o,status=200)=>Response.json(o,{status,headers:{'Cache-Control':'no-store','X-Robots-Tag':'noindex'}});
async function gate(req,env){
 const token=req.headers.get('Authorization')||'';
 if(!/^Bearer [a-f0-9]{64}$/.test(token)||!(Date.now()/1000<Number(env.TEST_EXPIRES)))return false;
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(token.slice(7)))),x=>x.toString(16).padStart(2,'0')).join('');
 return hash===env.TEST_HASH;
}
async function get(key,path){
 const res=await fetch(base+path,{headers:{'X-Kit-Api-Key':key,Accept:'application/json'},redirect:'manual',signal:AbortSignal.timeout(6000)});
 if(res.status!==200)throw Error('READ_REJECTED_'+res.status);
 return res.json();
}
async function inspect(key){
 const rows=await get(key,'forms?status=active&per_page=100');
 if(!Array.isArray(rows.forms)||rows.pagination?.has_next_page!==false)throw Error('FORM_LOOKUP_INCOMPLETE');
 const f={form:rows.forms.find(x=>String(x.id)===formId)};
 if(String(f.form?.id)!==formId||f.form.name!==formName||f.form.archived!==false||f.form.embed_url!==formUrl)throw Error('FORM_MISMATCH');
 const s=await get(key,'subscribers?'+new URLSearchParams({status:'all',email_address:email,per_page:'100'}));
 if(!Array.isArray(s.subscribers)||s.pagination?.has_next_page!==false)throw Error('SUBSCRIBER_LOOKUP_INCOMPLETE');
 const matches=s.subscribers.filter(x=>x.email_address?.toLowerCase()===email);
 if(matches.length>1)throw Error('AMBIGUOUS_SUBSCRIBER');
 return matches.length?String(matches[0].state):'absent';
}
export default {async fetch(req,env){
 try{
  if(!await gate(req,env)||new URL(req.url).pathname!=='/owner-kit-test')return json({error:'not_found'},404);
  const key=await env.MV_KIT_API_KEY.get();
  if(typeof key!=='string'||!key.trim())return json({error:'credential_unavailable'},503);
  const state=await inspect(key.trim());
  if(req.method==='GET')return json({formVerified:true,subscriberState:state});
  if(req.method!=='POST')return json({error:'method'},405);
  // Never reactivate, remove, alter or resend to a pre-existing subscriber for this test.
  if(state!=='absent')return json({error:'existing_subscriber',subscriberState:state},409);
  const row=await env.QA_DB.prepare("INSERT INTO mv47_owner_kit_test(id,state) VALUES('approved-owner-kit-test-20261215','attempted') ON CONFLICT DO NOTHING RETURNING id").first();
  if(!row)return json({error:'already_attempted'},409);
  try{
   await signupKit({key:key.trim(),formId,formName,formUrl,email,consent:true});
   await env.QA_DB.prepare("UPDATE mv47_owner_kit_test SET state='accepted' WHERE id='approved-owner-kit-test-20261215'").run();
   return json({accepted:true,subscriberState:await inspect(key.trim())});
  }catch{
   await env.QA_DB.prepare("UPDATE mv47_owner_kit_test SET state='uncertain' WHERE id='approved-owner-kit-test-20261215'").run();
   return json({error:'outcome_uncertain_no_retry'},502);
  }
 }catch(e){return json({error:/^[A-Z0-9_]+$/.test(e.message)?e.message:'blocked'},503)}
}};
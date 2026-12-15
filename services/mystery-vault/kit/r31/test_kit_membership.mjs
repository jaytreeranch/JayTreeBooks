import test from 'node:test';
import assert from 'node:assert/strict';
import {verifyMembership} from './kit_membership.mjs';
const config={key:'fixture-only',formId:'42',formName:'Vault fixture',verifiedEmail:'reader@example.invalid',proofVerified:true};
const member={id:123,email_address:'reader@example.invalid',state:'active'};
const response=(field,items,next=false,cursor=null)=>({ok:true,status:200,json:async()=>({[field]:items,pagination:{has_next_page:next,end_cursor:cursor}})});
function fixture(opts={}){
 const calls=[];
 const fetcher=async(url,req)=>{
  const u=new URL(url);calls.push(u.pathname);
  assert.equal(u.origin,'https://api.kit.com');assert.equal(req.method,'GET');assert.equal(req.redirect,'manual');assert.equal(req.headers['X-Kit-Api-Key'],'fixture-only');
  if(opts.network)throw Error('fixture offline');
  if(opts.http)return {ok:false,status:401};
  if(opts.badSchema)return {ok:true,json:async()=>({})};
  if(u.pathname==='/v4/forms')return response('forms',opts.wrongForm?[{id:42,name:'Other',archived:false}]:[{id:42,name:'Vault fixture',archived:false}]);
  if(u.pathname==='/v4/subscribers'){
   assert.equal(u.searchParams.get('email_address'),'reader@example.invalid');
   return response('subscribers',opts.duplicate?[member,member]:[opts.inactive?{...member,state:'inactive'}:opts.wrongEmail?{...member,email_address:'other@example.invalid'}:member]);
  }
  assert.equal(u.pathname,'/v4/forms/42/subscribers');assert.equal(u.searchParams.get('status'),'active');
  if(opts.cursorLoop)return response('subscribers',[],true,'same');
  if(opts.paginated&&!u.searchParams.has('after'))return response('subscribers',[],true,'next');
  return response('subscribers',opts.noMembership?[]:opts.memberMismatch?[{...member,id:124}]:opts.memberInactive?[{...member,state:'cancelled'}]:[member]);
 };
 return {fetcher,calls};
}
const check=async(opts={},c=config)=>{const f=fixture(opts);return verifyMembership(c,{fetcher:f.fetcher})};
test('exact active scoped membership',async()=>{const r=await check();assert.equal(r.verified,true);assert.deepEqual(Object.keys(r).sort(),['checkedAt','reason','verified']);});
test('second page membership',async()=>assert.equal((await check({paginated:true})).verified,true));
test('mailbox proof mandatory before network',async()=>{const f=fixture();await assert.rejects(verifyMembership({...config,proofVerified:false},{fetcher:f.fetcher}),/MAILBOX_PROOF_REQUIRED/);assert.equal(f.calls.length,0)});
test('missing credentials denied',async()=>assert.rejects(check({}, {...config,key:''}),/KIT_CREDENTIAL_NOT_ENROLLED/));
test('wrong form denied',async()=>assert.rejects(check({wrongForm:true}),/KIT_FORM_SCOPE_MISMATCH/));
test('inactive subscriber denied',async()=>assert.equal((await check({inactive:true})).verified,false));
test('wrong exact email denied',async()=>assert.equal((await check({wrongEmail:true})).verified,false));
test('ambiguous subscriber denied',async()=>assert.equal((await check({duplicate:true})).verified,false));
test('not a member of approved form denied',async()=>assert.equal((await check({noMembership:true})).verified,false));
test('member ID mismatch denied',async()=>assert.equal((await check({memberMismatch:true})).verified,false));
test('cancelled form member denied',async()=>assert.equal((await check({memberInactive:true})).verified,false));
test('repeated cursor denied',async()=>assert.rejects(check({cursorLoop:true}),/KIT_CURSOR/));
test('authentication failure denied',async()=>assert.rejects(check({http:true}),/KIT_HTTP_401/));
test('network failure denied',async()=>assert.rejects(check({network:true}),/KIT_UNAVAILABLE/));
test('invalid schema denied',async()=>assert.rejects(check({badSchema:true}),/KIT_SCHEMA/));

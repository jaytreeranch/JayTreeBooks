import test from 'node:test';
import assert from 'node:assert/strict';
import {signupKit} from './kit_signup.mjs';
const args={key:'fixture',formId:'123',formName:'Vault',formUrl:'https://fixture.kit.com/vault',email:'reader@example.invalid',consent:true};
const page=(k,v)=>Response.json({[k]:v,pagination:{has_next_page:false}});
function fixture({state=null,formName='Vault',failAdd=false,redirect=false,newState='active'}={}){
 const calls=[];
 const member={id:42,email_address:args.email,state:state||newState};
 const fetcher=async(url,opts)=>{
  const path=new URL(url).pathname;calls.push([path,opts.method,opts.body?JSON.parse(opts.body):null]);
  assert.equal(new URL(url).origin,'https://api.kit.com');assert.equal(opts.redirect,'manual');assert.equal(opts.headers['X-Kit-Api-Key'],'fixture');
  if(redirect)return new Response(null,{status:302,headers:{Location:'https://example.invalid'}});
  if(path==='/v4/forms')return page('forms',[{id:123,name:formName,archived:false,embed_url:args.formUrl}]);
  if(path==='/v4/subscribers'&&opts.method==='GET')return page('subscribers',state?[member]:[]);
  if(path==='/v4/subscribers'&&opts.method==='POST')return Response.json({subscriber:member},{status:201});
  if(path==='/v4/forms/123/subscribers/42')return failAdd?new Response(null,{status:503}):Response.json({subscriber:member},{status:state?200:201});
  throw Error('unexpected path');
 };
 return {calls,fetcher};
}
test('new consented signup starts active and adds exactly one configured form',async()=>{
 const f=fixture();assert.deepEqual(await signupKit(args,f),{accepted:true});
 assert.deepEqual(f.calls.filter(x=>x[1]==='POST'),[
 ['/v4/subscribers','POST',{email_address:args.email,state:'active'}],
 ['/v4/forms/123/subscribers/42','POST',{referrer:'https://www.jaytreebooks.com/mystery-vault.html'}]]);
});
test('existing active or inactive subscribers are not recreated or reactivated',async()=>{
 for(const state of ['active','inactive']){const f=fixture({state});await signupKit(args,f);assert.equal(f.calls.filter(x=>x[1]==='POST').length,1)}
});
test('consent, opt-outs, form mismatch, redirect and ambiguous provider results fail closed',async()=>{
 for(const state of ['cancelled','bounced','complained']){const f=fixture({state});await assert.rejects(signupKit(args,f));assert.equal(f.calls.filter(x=>x[1]==='POST').length,0)}
 for(const settings of [{formName:'Other'},{redirect:true},{failAdd:true}]){const f=fixture(settings);await assert.rejects(signupKit(args,f));assert.ok(f.calls.filter(x=>x[0].includes('/forms/123/')).length<=1)}
 const f=fixture();await assert.rejects(signupKit({...args,consent:false},f));assert.equal(f.calls.length,0);
});

test('new signup is not accepted when Kit returns inactive',async()=>{
 const f=fixture({newState:'inactive'});await assert.rejects(signupKit(args,f));
 assert.equal(f.calls.filter(x=>x[1]==='POST').length,1);
});
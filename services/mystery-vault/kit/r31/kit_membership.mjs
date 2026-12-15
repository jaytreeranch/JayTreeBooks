// Read-only Kit v4 membership check for the existing Vault worker.
// Caller MUST obtain email from a verified server-side mailbox/session proof,
// not from a browser field. This does not itself authorize a spin or subscribe anyone.
const base='https://api.kit.com/v4/';
const fail=code=>{throw new Error(code)};
const id=x=>typeof x==='string'&&/^[1-9]\d{0,14}$/.test(x);
const email=x=>typeof x==='string'&&x.length<=150&&/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(x)?x.trim().toLowerCase():null;
async function get(path,params,key,fetcher){
 const u=new URL(path,base);
 for(const [k,v] of Object.entries(params))u.searchParams.set(k,v);
 let r;
 try{r=await fetcher(u.href,{method:'GET',headers:{'X-Kit-Api-Key':key,Accept:'application/json'},redirect:'error',signal:AbortSignal.timeout(10000),cache:'no-store'})}catch{fail('KIT_UNAVAILABLE')}
 if(!r.ok)fail('KIT_HTTP_'+r.status);
 try{return await r.json()}catch{fail('KIT_INVALID_JSON')}
}
async function scan(path,params,field,key,fetcher,match,maxPages=10){
 let cursor=null;const seen=new Set(),found=[];
 for(let i=0;i<maxPages;i++){
  const p=await get(path,{...params,...(cursor?{after:cursor}:{})},key,fetcher);
  if(!Array.isArray(p?.[field])||typeof p?.pagination?.has_next_page!=='boolean')fail('KIT_SCHEMA');
  for(const x of p[field])if(match(x))found.push(x);
  if(!p.pagination.has_next_page)return found;
  cursor=p.pagination.end_cursor;
  if(typeof cursor!=='string'||!cursor||seen.has(cursor))fail('KIT_CURSOR');
  seen.add(cursor);
 }
 fail('KIT_PAGE_LIMIT');
}
export async function verifyMembership({key,formId,formName,formUrl,verifiedEmail,proofVerified},{fetcher=fetch}={}){
 if(proofVerified!==true||!email(verifiedEmail))fail('MAILBOX_PROOF_REQUIRED');
 if(typeof key!=='string'||!key.trim())fail('KIT_CREDENTIAL_NOT_ENROLLED');
 if(!id(formId)||typeof formName!=='string'||!formName.trim())fail('KIT_FORM_SCOPE_REQUIRED');
 const address=email(verifiedEmail);
 // Exact configured form, not a newsletter account-wide match.
 const forms=await scan('forms',{status:'active',per_page:'100'},'forms',key,fetcher,x=>String(x?.id)===formId);
 if(forms.length!==1||forms[0].name!==formName||forms[0].archived!==false||(formUrl!==undefined&&forms[0].embed_url!==formUrl))fail('KIT_FORM_SCOPE_MISMATCH');
 const rows=await scan('subscribers',{status:'all',email_address:address,per_page:'100'},'subscribers',key,fetcher,x=>email(x?.email_address)===address);
 if(rows.length!==1||rows[0].state!=='active'||!id(String(rows[0].id)))return {verified:false,reason:'NOT_ACTIVE'};
 const subscriberId=String(rows[0].id);
 const members=await scan('forms/'+formId+'/subscribers',{status:'active',slim:'true',per_page:'100'},'subscribers',key,fetcher,x=>String(x?.id)===subscriberId&&email(x?.email_address)===address);
 if(members.length!==1||members[0].state!=='active')return {verified:false,reason:'NOT_ACTIVE_IN_FORM'};
 // No recipient address, API key, subscriber ID or form responses in returned/logged proof.
 return {verified:true,reason:'ACTIVE_FORM_MEMBERSHIP',checkedAt:new Date().toISOString()};
}
// Explicit internal acceptance preflight only. No production issuance.
if(globalThis.process?.argv?.includes('--internal-preflight')){
 try{
  const r=await verifyMembership({key:process.env.MV_KIT_API_KEY,formId:process.env.MV_KIT_FORM_ID,formName:'JayTree Mystery Vault - Private QA',verifiedEmail:'jaytreebooks+vaultqa20261213@gmail.com',proofVerified:true});
  console.log(JSON.stringify({mode:'read_only_internal',...r,releaseAuthorized:false}));
  if(!r.verified)process.exitCode=1;
 }catch(e){console.log(JSON.stringify({mode:'read_only_internal',status:'BLOCKED',reason:/^[A-Z_0-9]+$/.test(e.message)?e.message:'KIT_UNAVAILABLE',releaseAuthorized:false}));process.exitCode=1;}
}

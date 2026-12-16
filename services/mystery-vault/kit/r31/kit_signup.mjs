// Server-only Kit signup for explicit customer consent. Never call this in QA against live Kit.
const base='https://api.kit.com/v4/';
const norm=x=>typeof x==='string'?x.trim().toLowerCase():'';
const validId=x=>/^[1-9]\d{0,14}$/.test(String(x));
const fail=()=>{throw Error('KIT_SIGNUP_UNCONFIRMED')};
async function request(path,key,fetcher,body){
 const url=new URL(path,base);
 if(url.origin!=='https://api.kit.com'||!url.pathname.startsWith('/v4/'))fail();
 const options={method:body===undefined?'GET':'POST',headers:{'X-Kit-Api-Key':key,Accept:'application/json'},redirect:'manual',signal:AbortSignal.timeout(6000)};
 if(body!==undefined){options.headers['Content-Type']='application/json';options.body=JSON.stringify(body)}
 const r=await fetcher(url.href,options);
 if(![200,201].includes(r.status))fail();
 try{return await r.json()}catch{fail()}
}
async function scan(path,params,field,key,fetcher,match){
 const result=[],seen=new Set();let after;
 for(let i=0;i<10;i++){
  const query=new URLSearchParams({...params,...(after?{after}:{})});
  const p=await request(path+'?'+query,key,fetcher);
  if(!Array.isArray(p?.[field])||typeof p?.pagination?.has_next_page!=='boolean')fail();
  result.push(...p[field].filter(match));
  if(!p.pagination.has_next_page)return result;
  after=p.pagination.end_cursor;if(typeof after!=='string'||!after||seen.has(after))fail();seen.add(after);
 }
 fail();
}
export async function signupKit({key,formId,formName,formUrl,email,consent},{fetcher=fetch}={}){
 if(consent!==true||!key?.trim()||!validId(formId)||!formName||!/^https:\/\/[a-z0-9-]+\.kit\.com\/[\w-]+$/.test(formUrl)||norm(email)!==email||!/^\S+@\S+\.\S+$/.test(email))fail();
 const forms=await scan('forms',{status:'active',per_page:'100'},'forms',key,fetcher,x=>String(x?.id)===formId);
 if(forms.length!==1||forms[0].name!==formName||forms[0].archived!==false||forms[0].embed_url!==formUrl)fail();
 const rows=await scan('subscribers',{status:'all',email_address:email,per_page:'100'},'subscribers',key,fetcher,x=>norm(x?.email_address)===email);
 if(rows.length>1)fail();
 let subscriber=rows[0]; const isNew=!subscriber;
 if(!subscriber){
  subscriber=(await request('subscribers',key,fetcher,{email_address:email,state:'active'})).subscriber;
 }
 // Explicit consent creates new subscribers active; never force-activate old or opted-out addresses.
 if(!subscriber||norm(subscriber.email_address)!==email||!validId(subscriber.id)||!['inactive','active'].includes(subscriber.state)||(isNew&&subscriber.state!=='active'))fail();
 // Kit documents this as idempotent: 200 when already added. New subscribers are active before form membership; the existing incentive email remains enabled.
 const added=(await request('forms/'+formId+'/subscribers/'+subscriber.id,key,fetcher,{referrer:'https://www.jaytreebooks.com/mystery-vault.html'})).subscriber;
 if(!added||String(added.id)!==String(subscriber.id)||norm(added.email_address)!==email||!['inactive','active'].includes(added.state)||(isNew&&added.state!=='active'))fail();
 return {accepted:true};
}

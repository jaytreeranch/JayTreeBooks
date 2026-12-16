import {pilot} from './pilot.mjs';
import {page,client,instantClient} from './subscriber-page.mjs';

const headers={
 'Cache-Control':'no-store',
 'Referrer-Policy':'no-referrer',
 'X-Content-Type-Options':'nosniff',
 'X-Robots-Tag':'noindex, nofollow',
 'Content-Security-Policy':"default-src 'none'; script-src 'self'; connect-src 'self'; style-src 'unsafe-inline'; img-src 'self' data:; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
};
const closed=()=>new Response('Rewards unavailable',{status:503,headers});
const json=body=>Response.json(body,{headers});
const offline=()=>json({open:false,fulfillmentReady:false,rulesReady:false});
const api='/api/mystery-vault/';
const methods=new Map([['status','GET'],['entry','POST'],['confirm','POST'],['spin','POST'],['instant','POST'],['claim','POST']]);
export async function route(request,env){
 const url=new URL(request.url),path=url.pathname;
 const health=path==='/health';
 try{
  if(url.protocol!=='https:'||url.origin!==env.MV_ORIGIN||url.search)return health?offline():closed();
  if(path.startsWith('/pilot-worker/')){
   if(request.method!=='POST')return closed();
   return await pilot(request,env);
  }
  const binding=env.MV_KIT_API_KEY;
  if(typeof binding?.get==='function'){
   const key=await binding.get();
   if(typeof key!=='string'||!key.trim())return health?offline():closed();
   env={...env,MV_KIT_API_KEY:key.trim()};
  }
  if(!env.VAULT_DB||!env.R27_ID_KEY||!env.R27_PUBLIC_KEY||!env.R27_WORKER_HASH||
    (!env.MV_DELIVERY && !(Number(env.R27_WORKER_EXPIRES)>Date.now()/1000))||!env.MV_KIT_API_KEY?.trim()||
    !/^[1-9]\d{0,14}$/.test(env.MV_KIT_FORM_ID)||!env.MV_KIT_FORM_NAME?.trim()||
    /\b(?:qa|test|private)\b/i.test(env.MV_KIT_FORM_NAME)||request.headers.has('X-Pilot-Test'))
    return health?offline():closed();
  const instant=Boolean(env.MV_DELIVERY)&&['1','drain'].includes(env.MV_INSTANT_SPIN);
  const html=page(env.MV_KIT_FORM_URL,env.MV_RULES_URL,instant);
  if(path.startsWith(api)){
   if(methods.get(path.slice(api.length))!==request.method)return closed();
   return await pilot(request,env);
  }
  if(request.method!=='GET')return closed();
  if(!health&&!['/','/mystery-vault.html','/mystery-vault.js'].includes(path))
   return new Response(null,{status:404,headers});
  const s=await pilot(new Request(url.origin+api+'status',{headers:{cookie:health?'':request.headers.get('cookie')||''}}),env);
  const state=await s.json();
  if(!s.ok||state.open!==true||state.rulesReady!==true||state.fulfillmentReady!==true)return health?offline():closed();
  if(health){
   const origin=request.headers.get('Origin');
   const live=env.MV_ORIGIN==='https://jaytree-mystery-vault.jaytreebooks.workers.dev' &&
    env.MV_KIT_FORM_ID==='10338926' && env.MV_KIT_FORM_URL==='https://jaytree-books.kit.com/9053222398' &&
    env.MV_KIT_FORM_NAME==='JayTree Mystery Vault - Subscriber Rewards';
   if(!live)return json({open:true,fulfillmentReady:true,rulesReady:true});
   const h={...headers,Vary:'Origin'};
   if(['https://www.jaytreebooks.com','https://jaytreebooks.com'].includes(origin))h['Access-Control-Allow-Origin']=origin;
   return Response.json({campaign:'MV-20261213',live,open:true,fulfillmentReady:true,rulesReady:true},{headers:h});
  }
  const script=path.endsWith('.js');
  return new Response(script?(instant?instantClient:client):html,{headers:{...headers,
   'Content-Type':(script?'application/javascript':'text/html')+'; charset=utf-8'}});
 }catch{return health?offline():closed()}
}
export default {async fetch(request,env,ctx){
 const response=await route(request,env);
 if(env.MV_DELIVERY && request.method==='POST' && response.ok &&
    [api+'entry',api+'spin',api+'instant',api+'claim'].includes(new URL(request.url).pathname)){
  // Only the private binding is called. Never forward caller data or authorization.
  ctx.waitUntil(env.MV_DELIVERY.fetch('https://delivery.internal/drain',{method:'POST'}).catch(()=>{}));
 }
 return response;
}};

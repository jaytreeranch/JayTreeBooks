// R19 infrastructure canary; intentionally no customer data or prize issuance.
const campaign='MV-20261213';
function reply(body,status=200){return Response.json(body,{status,headers:{'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Robots-Tag':'noindex, nofollow'}})}
export default {async fetch(request,env){
 const u=new URL(request.url);
 if(request.method!=='GET')return reply({error:'VAULT_CLOSED'},405);
 if(u.pathname!=='/health'&&u.pathname!=='/api/mystery-vault/status')return reply({error:'NOT_FOUND'},404);
 try{
 const r=await env.VAULT_DB.prepare("SELECT campaign,release_open,schema_version,(SELECT COUNT(*) FROM reward_weights) AS tiers,(SELECT SUM(weight) FROM reward_weights) AS total_weight FROM campaign_gate WHERE id=1").first();
 if(!r||r.campaign!==campaign||r.release_open!==0||r.schema_version!==1||r.tiers!==7||r.total_weight!==100)return reply({error:'GATE_INVALID',open:false},503);
 return reply({campaign,open:false,fulfillmentReady:false,rulesReady:false,state:'closed',databaseReady:true,qaOnly:true,version:'R19'});
 }catch{return reply({campaign,open:false,error:'DATABASE_UNAVAILABLE'},503)}
}};

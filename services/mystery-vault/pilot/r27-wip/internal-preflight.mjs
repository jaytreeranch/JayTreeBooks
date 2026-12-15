import {verifyMembership} from '../../kit/r31/kit_membership.mjs';
// Explicit internal acceptance preflight only. No production issuance.
if(globalThis.process?.argv?.includes('--internal-preflight')){
 try{
  const r=await verifyMembership({key:process.env.MV_KIT_API_KEY,formId:process.env.MV_KIT_FORM_ID,formName:'JayTree Mystery Vault - Private QA',verifiedEmail:'jaytreebooks+vaultqa20261213@gmail.com',proofVerified:true});
  console.log(JSON.stringify({mode:'read_only_internal',...r,releaseAuthorized:false}));
  if(!r.verified)process.exitCode=1;
 }catch(e){console.log(JSON.stringify({mode:'read_only_internal',status:'BLOCKED',reason:/^[A-Z_0-9]+$/.test(e.message)?e.message:'KIT_UNAVAILABLE',releaseAuthorized:false}));process.exitCode=1;}
}

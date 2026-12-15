import html from '../../cloudflare/r20/preview-html.mjs';
import js from '../../cloudflare/r20/preview-js.mjs';

function replace(source, pattern, value) {
 const result=source.replace(pattern,value);
 if(result===source)throw Error('Template changed');
 return result;
}
export function page(form,rules){
 if(!/^https:\/\/[a-z0-9-]+\.kit\.com\/[\w-]+$/.test(form) ||
    !/^https:\/\/www\.jaytreebooks\.com\/[\w-]+\.html$/.test(rules))throw Error('Missing signup or rules');
 let h=replace(html,/Every eligible entry.*?additional reward\./,
  'Join JayTree Case Files. Eligible subscribers receive The Last Checkout and a discount on the Second Draft audiobook.');
 h=replace(h,/<form id="entry".*?<\/form>/,
  `<div id="steps" hidden><a href="${form}" rel="noopener noreferrer" target="_blank">1. Subscribe and confirm your email in Kit</a>
  <form id="entry" hidden><label for="email">2. Enter the same email address</label>
  <input id="email" type="email" required autocomplete="email" maxlength="150">
  <label class="sound"><input id="consent" type="checkbox" required>I subscribed to JayTree Case Files and want to receive the newsletter.</label>
  <label class="sound"><input id="eligible" type="checkbox" required>I meet the <a href="${rules}" target="_blank" rel="noopener">eligibility rules</a>.</label>
  <button id="request" type="submit">EMAIL MY VAULT CODE</button></form>
  <form id="verify" hidden><label for="proof">3. Paste your Vault code from the second email</label>
  <input id="proof" type="text" required autocomplete="one-time-code" pattern="[a-f0-9]{64}" maxlength="64"><button>VERIFY EMAIL</button></form>
  <label id="again" hidden>Confirm your subscriber email<input id="repeat" type="email" maxlength="150" required></label></div>`);
 return h.replace('JayTree Mystery Vault - R9A Private Review','JayTree Books | Mystery Vault').replace('One eligible JayTree audiobook, free.','Second Draft, narrated by Vivian Arlow, free.')
  .replace('Newsletter consent is optional. One entry per eligible reader. Full terms must be available before entries open.',
  'One entry per eligible subscriber. All coupons apply to Second Draft only. Wheel sections are equal in size. Odds are listed above.')
  .replace('</style>','[hidden]{display:none!important} #steps{display:grid;gap:12px} #steps input:not([type=checkbox]){width:100%;padding:10px} #steps a{text-decoration:underline}</style>');
}
let client=replace(js,/const levels=.*;/,`const levels=[{id:'ten',label:'10% off',weight:59},{id:'fifteen',label:'15% off',weight:20},{id:'twenty',label:'20% off',weight:12},{id:'twentyfive',label:'25% off',weight:7},{id:'audiobook',label:'Free audiobook',weight:2}];`);
client=replace(client,/short=\[.*?\]/,"short=['10%','15%','20%','25%','FREE']");
client=replace(client,'start+l.weight*3.6','start+360/levels.length');
client=replace(client,'session=null;entry.hidden=true;', "session=null;$('steps').hidden=true;entry.hidden=true;");
client=replace(client,"['new','pending'","['new','expired','pending'");
client=replace(client,/function applyStatus.*?\nfunction revealAward/s,`function applyStatus(s){
 if(!validStatus(s)){close();return}
 session=s;
 $('steps').hidden=s.state==='awarded';
 entry.hidden=!['new','expired'].includes(s.state);
 $('verify').hidden=s.state!=='pending';
 $('again').hidden=s.state!=='confirmed'||!!$('email').value;
 btn.disabled=s.state!=='confirmed';
 btn.textContent=btn.disabled?'VAULT LOCKED':'SPIN THE VAULT';
 notice.textContent={new:'Start with the Kit signup below.',pending:'Check your inbox for the Vault code. It expires in 15 minutes.',expired:'Code expired. Request a new code if your previous email was never sent.',confirmed:'Use the same subscriber address to spin.',awarded:'Reward recorded. Check your email.'}[s.state]
}
async function refresh(){try{applyStatus(await api('status'))}catch{close()}}
for(const [form,action,state] of [[entry,'entry','pending'],[$('verify'),'confirm','confirmed']]){
 form.addEventListener('submit',async e=>{
  e.preventDefault();
  if(!session||running||form.hidden||!form.reportValidity())return;
  running=true;
  try{
   const body=action==='entry'?{email:$('email').value.trim(),eligible:$('eligible').checked,marketingConsent:$('consent').checked}:{proof:$('proof').value.trim()};
   const s=await api(action,body);
   if(s.state!==state)throw Error();
   applyStatus(s)
  }catch{await refresh();if(session)notice.textContent='We could not verify this step. Check your email and code.'}
  finally{running=false;$('proof').value=''}
 })
}
function revealAward`);
client=replace(client,"api('spin',{})","api('spin',{email:($('again').hidden?$('email'):$('repeat')).value.trim()})");
client=replace(client,"if(running||session?.state!=='confirmed')return;","if(running||session?.state!=='confirmed'||(!$('again').hidden&&!$('repeat').reportValidity()))return;");
client=replace(client,"session.state='awarded';","session.state='awarded';$('steps').hidden=true;$('email').value='';$('repeat').value='';");
export {client};


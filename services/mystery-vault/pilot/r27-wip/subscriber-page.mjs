import html from '../../cloudflare/r20/preview-html.mjs';
import js from '../../cloudflare/r20/preview-js.mjs';

function replace(source, pattern, value) {
 const result=source.replace(pattern,value);
 if(result===source)throw Error('Template changed');
 return result;
}
export function page(form,rules,instant=false){
 if(!/^https:\/\/[a-z0-9-]+\.kit\.com\/[\w-]+$/.test(form) ||
    !/^https:\/\/www\.jaytreebooks\.com\/[\w-]+\.html$/.test(rules))throw Error('Missing signup or rules');
 let h=replace(html,/Every eligible entry.*?additional reward\./,
  'Join JayTree Case Files. Eligible subscribers receive The Last Checkout and a discount on any of our six individual audiobooks or a free copy of Second Draft.');
 h=replace(h,/<form id="entry".*?<\/form>/,
  `<div id="steps" hidden><a href="${form}" rel="noopener noreferrer" target="_blank">1. Subscribe and confirm your email in Kit</a>
  <form id="entry" hidden><label for="email">2. Enter the same email address</label>
  <input id="email" type="email" required autocomplete="email" maxlength="150">
  <label class="sound"><input id="consent" type="checkbox" required>I subscribed to JayTree Case Files and want to receive the newsletter.</label>
  <label class="sound"><input id="eligible" type="checkbox" required>I am 18 or older, participation is permitted where I live, and I accept the <a href="${rules}" target="_blank" rel="noopener">eligibility rules</a>.</label>
  <button id="request" type="submit">EMAIL MY VAULT CODE</button></form>
  <form id="verify" hidden><label for="proof">3. Paste your Vault code from the second email</label>
  <input id="proof" type="text" required autocomplete="one-time-code" pattern="[a-f0-9]{64}" maxlength="64"><button>VERIFY EMAIL</button></form>
  <label id="again" hidden>Confirm your subscriber email<input id="repeat" type="email" maxlength="150" required></label></div>`);
 if(instant)h=h.replace('id="steps" hidden><a href=','id="steps" hidden><a id="kit-start" href=').replace('<label for="email">','<label id="email-label" for="email">').replace('I subscribed to JayTree Case Files and want to receive the newsletter.</label>','<span id="consent-text">I subscribed to JayTree Case Files and want to receive the newsletter.</span></label>').replace('<label id="again"','<form id="claim-form" hidden><label for="claim-email">Confirm your subscriber email</label><input id="claim-email" type="email" required autocomplete="email" maxlength="150"><button type="submit">CLAIM FREE AUDIOBOOK</button></form><label id="again"');
 return h.replace('JayTree Mystery Vault - R9A Private Review','JayTree Books | Mystery Vault').replace('One eligible JayTree audiobook, free.','Second Draft, narrated by Vivian Arlow, free.')
  .replace('Newsletter consent is optional. One entry per eligible reader. Full terms must be available before entries open.',
  'Open worldwide to adults 18+ where permitted. One entry per eligible subscriber. Discount codes are reusable and shareable. Free audiobook codes are emailed and work once. Percentage codes work on any of our six individual Payhip audiobooks. The bundle is excluded. The free prize is Second Draft only. Wheel sections are equal in size. Odds are listed above.')
  .replace('</style>','[hidden]{display:none!important} #steps{display:grid;gap:12px} #steps input:not([type=checkbox]){width:100%;padding:10px} #steps a{text-decoration:underline} #coupon-panel{display:grid;gap:12px;text-align:center;padding:16px} #coupon-panel strong{font:700 22px monospace;color:#ffdb93;user-select:all} #coupon-panel a{color:#ffdb93;text-decoration:underline}</style>');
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
 notice.textContent={new:'Start with the Kit signup below.',pending:'Check your inbox for the Vault code. It expires in 15 minutes.',expired:'Code expired. Request a new code using the same email address.',confirmed:'Use the same subscriber address to spin.',awarded:'Reward recorded. Check your email.'}[s.state]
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
client=replace(client,"!['pending','sent'].includes(a.delivery)","!acceptReward(a,l)");
client=replace(client,'function revealAward(l,target){',`function acceptReward(a,l){
 if(l.id==='audiobook')return !('code' in a)&&['pending','sent'].includes(a.delivery);
 if(a.delivery!=='display'||!/^JTBOOK(10|15|20|25)$/.test(a.code)||!l.label.startsWith(a.code.slice(6)+'%'))return false;
 l.code=a.code;
 return true;
}
function revealAward(l,target){`);
client=replace(client,/detail.textContent='Your reward is recorded[^;]+;/,`detail.textContent=l.code?'Use '+l.code+' at checkout. Share it with friends.':'Your single-use code will arrive by email. Please keep it private.';
 if(l.code){
  const panel=document.createElement('div');
  panel.id='coupon-panel';
  const code=document.createElement('strong');
  code.textContent=l.code;
  const copy=document.createElement('button');
  copy.textContent='Copy code';
  copy.onclick=async()=>{try{await navigator.clipboard.writeText(l.code);copy.textContent='Copied'}catch{copy.textContent='Select the code above to copy'}};
  const buy=document.createElement('a');
  buy.href='https://shop.jaytreebooks.com/collection/jaytree-audiobooks';
  buy.rel='noreferrer';
  buy.textContent='Choose your audiobook';
  panel.append(code,copy,buy);
  if(['JTBOOK10','JTBOOK15','JTBOOK20'].includes(l.code)){
   const rate=l.code.slice(6);
   const info=document.createElement('p');
   info.textContent='Same code for '+rate+'% off '+(rate==='10'?'all 14 Vault items':'Vault items except hoodies')+'. Shipping is extra.';
   const merch=document.createElement('a');
   merch.href='https://www.jaytreebooks.com/merch.html?vault='+rate;
   merch.rel='noreferrer';
   merch.textContent='Shop eligible merchandise';
   panel.append(info,merch);
  }
  reveal.after(panel);
  panel.scrollIntoView({block:'nearest'});
 }`);
client=replace(client,"notice.textContent='Reward recorded. If delivery is delayed, contact JayTree Books.'","notice.textContent=l.code?'Your discount is ready. Copy it below.':'Free audiobook won. Check your email for a one-time code.'");
client=replace(client,'session=s;',`session=s;
 if(s.state==='awarded'){
  const l=levels.find(x=>x.id===s.award?.outcome);
  if(!l||!acceptReward(s.award,l)){close();return}
  $('steps').hidden=true;
  revealAward(l,norm(360-l.mid));return;
 }`);
export {client};

// Feature-gated UI: normal signups use one action; legacy in-flight entries retain their original controls.
let fast=client;
fast=replace(fast,"const colors=","let instantAward=null;const claimToken=/^#claim=([a-f0-9]{64})$/.exec(location.hash)?.[1]||null;if(claimToken)history.replaceState(null,'',location.pathname);const colors=");
fast=replace(fast,"['new','expired','pending'","['new','pendingSignup','expired','pending'");
fast=replace(fast,"session=s;","session=s;\n if(claimToken){$('steps').hidden=false;entry.hidden=true;$('verify').hidden=true;$('again').hidden=true;$('kit-start').hidden=true;$('claim-form').hidden=false;btn.disabled=true;notice.textContent='Enter the email you used to subscribe to claim your free audiobook. If you previously joined but remained unconfirmed, use your earlier Kit confirmation link first.';return}\n if(s.state==='pendingSignup'){$('steps').hidden=true;btn.disabled=true;notice.textContent=s.signupReview?'Signup could not be confirmed. Please contact JayTree Books.':'Signup is being processed. Refresh shortly to see your recorded reward.';return}");
fast=replace(fast,"entry.hidden=!['new','expired'].includes(s.state);","entry.hidden=!['new','expired'].includes(s.state);\n const quick=s.instant&&!s.legacy; $('kit-start').hidden=quick; $('email-label').textContent=quick?'Email address':'Enter the same email address'; $('request').textContent=quick?'SUBSCRIBE & SPIN':'EMAIL MY VAULT CODE'; $('consent-text').textContent=quick?'I want to join JayTree Case Files and receive the newsletter.':'I subscribed to JayTree Case Files and want to receive the newsletter.';");
fast=replace(fast,"new:'Start with the Kit signup below.'","new:s.instant&&!s.legacy?'Enter your email, subscribe and spin. New subscribers are active immediately. Check your welcome email for the free story.':'Start with the Kit signup below.'");
fast=replace(fast,"const s=await api(action,body);","if(action==='entry'&&session.instant&&!session.legacy){const a=await api('instant',body);instantAward=a;entry.hidden=true;session.state='confirmed';running=false;btn.disabled=false;btn.click();return}\n   const s=await api(action,body);");
fast=replace(fast,"const a=await api('spin',{email:($('again').hidden?$('email'):$('repeat')).value.trim()});","const a=instantAward||await api('spin',{email:($('again').hidden?$('email'):$('repeat')).value.trim()});instantAward=null;");
fast=replace(fast,"if(l.id==='audiobook')return !('code' in a)&&['pending','sent'].includes(a.delivery);","if(l.id==='audiobook'){l.requiresClaim=a.requiresClaim===true;l.claimExpired=a.claimExpired===true;return !('code' in a)&&['pending','sent'].includes(a.delivery)}");
fast=replace(fast,"'Your single-use code will arrive by email. Please keep it private.'","(l.claimExpired?'Your free prize claim has expired. Contact JayTree Books.':l.requiresClaim?'Check your inbox and open the private prize claim link within 24 hours. No code to paste. If you had an earlier unconfirmed subscription, confirm that first.':'Your single-use code will arrive by email. Please keep it private.')");
fast=replace(fast,"'Free audiobook won. Check your email for a one-time code.'","(l.requiresClaim?'Free audiobook won. Check your email for the private claim link.':'Free audiobook won. Check your email for a one-time code.')");
fast=replace(fast,"controller.abort(),8000","controller.abort(),30000");
fast=replace(fast,"paint(0);close();refresh();","$('claim-form').addEventListener('submit',async e=>{e.preventDefault();if(!claimToken||!session||running||!e.currentTarget.reportValidity())return;running=true;try{const a=await api('claim',{email:$('claim-email').value.trim(),proof:claimToken});if(a.outcome!=='audiobook'||a.requiresClaim!==false)throw Error();$('claim-form').hidden=true;notice.textContent='Prize claimed. Check your email for the private audiobook coupon.'}catch{notice.textContent='Unable to claim. Check the email address and active subscription status, and try again before the link expires.'}finally{running=false}});paint(0);close();refresh();");
export {fast as instantClient};

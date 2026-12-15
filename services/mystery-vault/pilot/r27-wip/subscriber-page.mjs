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

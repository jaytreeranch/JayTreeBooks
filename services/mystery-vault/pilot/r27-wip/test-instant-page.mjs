import test from 'node:test';
import assert from 'node:assert/strict';
import {page,instantClient} from './subscriber-page.mjs';
import {execFileSync} from 'node:child_process';
import {mkdtempSync,writeFileSync,rmSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {pathToFileURL} from 'node:url';
const html=page('https://fixture.kit.com/test','https://www.jaytreebooks.com/rules.html',true);
for(const outcome of ['ten','fifteen','twenty','twentyfive','audiobook','claim']){
 test('instant browser '+outcome,()=>{
 const dir=mkdtempSync(join(tmpdir(),'vault-instant-'));
 try{
 const mock=`
 window.onerror=message=>document.body.dataset.error=message;
 const expected='${outcome}';
 const calls=[];
 const base={campaign:'MV-20261213',csrf:'x'.repeat(64),open:true,rulesReady:true,fulfillmentReady:true};
 window.fetch=async(url,options)=>{
  const action=url.split('/').pop(),body=JSON.parse(options.body||'{}');calls.push(action);
  if(action!=='status'&&options.headers['X-Vault-CSRF']!==base.csrf)throw Error();
  if(action==='status')return Response.json({...base,state:'new',instant:true,legacy:false});
  if(action==='instant'){
   if(!body.eligible||!body.marketingConsent||body.email!=='test@example.invalid')throw Error();
   const pct={ten:10,fifteen:15,twenty:20,twentyfive:25}[expected];
   return Response.json({...base,outcome:expected,recorded:true,storyIncluded:true,...(pct?{delivery:'display',code:'JTBOOK'+pct}:{delivery:'pending',requiresClaim:true})});
  }
  if(action==='claim'){if(body.email!=='test@example.invalid'||body.proof!=='a'.repeat(64))throw Error();return Response.json({...base,outcome:'audiobook',recorded:true,storyIncluded:true,delivery:'pending',requiresClaim:false})}
  throw Error('Unexpected action '+action);
 };
 `;
 const run=`
 setTimeout(()=>{
  if(expected==='claim'){
   $('claim-email').value='test@example.invalid';$('claim-form').requestSubmit();
   setTimeout(()=>{if($('claim-form').hidden&&notice.textContent.includes('Prize claimed')&&calls.join(',')==='status,claim')document.body.dataset.pass='yes'},200);return;
  }
  if($('request').textContent!=='SUBSCRIBE & SPIN'||!$('kit-start').hidden||!$('verify').hidden)throw Error('old steps visible');
  $('email').value='test@example.invalid';$('consent').checked=$('eligible').checked=true;motion.checked=true;entry.requestSubmit();
  setTimeout(()=>{if((expected==='audiobook'?(!$('coupon-panel')&&detail.textContent.includes('private prize claim link')):$('coupon-panel')?.textContent.includes('JTBOOK'))&&wheel.dataset.outcome===expected&&calls.join(',')==='status,instant'&&btn.disabled)document.body.dataset.pass='yes'},250);
 },150);
 `;
 const file=join(dir,'index.html');
 writeFileSync(file,html.replace('<script src="mystery-vault.js" defer></script>',()=>'<script>'+mock+'</script><script>'+instantClient+'</script><script>'+run+'</script>'));
 const url=pathToFileURL(file).href+(outcome==='claim'?'#claim='+'a'.repeat(64):'');
 const out=execFileSync(process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',['--headless','--no-first-run','--disable-background-networking','--user-data-dir='+join(dir,'profile'),'--virtual-time-budget=2000','--dump-dom',url],{encoding:'utf8',timeout:15000,stdio:['ignore','pipe','ignore']});
 const pct={ten:10,fifteen:15,twenty:20}[outcome];
 const links=out.match(/<a [^>]*href="https:\/\/www\.jaytreebooks\.com\/merch\.html\?vault=\d+"[^>]*>/g)||[];
 assert.equal(links.length,pct?1:0);
 if(pct)assert.ok(links[0].includes('vault='+pct+'"'));
 assert.ok(out.includes('data-pass="yes"'),out.match(/<body[^>]*>/)?.[0]+' '+out.match(/id="serviceStatus"[^>]*>[^<]+/)?.[0]);
 }finally{rmSync(dir,{recursive:true,force:true,maxRetries:5})}
 });
}

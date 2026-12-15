import {page,client} from './subscriber-page.mjs';
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdtempSync,writeFileSync,rmSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {pathToFileURL} from 'node:url';

const html=page('https://fixture.kit.com/test','https://www.jaytreebooks.com/rules.html');
test('no unconfigured or injected signup',()=>{
 assert.throws(()=>page('', ''));
 assert.throws(()=>page('https://x.kit.com/x"','https://www.jaytreebooks.com/rules.html'));
 assert.ok(!html.includes('optional'));
});
for(const outcome of ['closed','ten','fifteen','twenty','twentyfive','audiobook']){
 test('browser '+outcome,()=>{
 const dir=mkdtempSync(join(tmpdir(),'vault-test-'));
 try{
 const mock=`
 window.onerror=message=>document.body.dataset.error=message;
 const expected='${outcome}';
 const calls=[];
 window.fetch=async(url,options)=>{
 const action=url.split('/').pop();
 const body=JSON.parse(options.body||'{}');
 calls.push(action);
 const base={campaign:'MV-20261213',csrf:'x'.repeat(64),open:expected!=='closed',rulesReady:true,fulfillmentReady:true};
 if(action!=='status'&&options.headers['X-Vault-CSRF']!==base.csrf)throw Error();
 if(action==='entry'&&(!body.eligible||!body.marketingConsent||body.email!=='test@example.invalid'))throw Error();
 if(action==='confirm'&&body.proof!=='a'.repeat(64))throw Error();
 if(action==='spin'){
 if(body.email!=='test@example.invalid'||Object.keys(body).length!==1)throw Error();
 const pct={ten:10,fifteen:15,twenty:20,twentyfive:25}[expected];
 return Response.json({...base,outcome:expected,recorded:true,storyIncluded:true,...(pct?{delivery:'display',code:'JTREAD'+pct}:{delivery:'pending'})});
 }
 return Response.json({...base,state:{status:'new',entry:'pending',confirm:'confirmed'}[action]})
 };
 `;
 const run=`
 setTimeout(()=>{
 if(expected==='closed'){if(btn.disabled&&$('steps').hidden)document.body.dataset.pass='yes';return}
 $('email').value='test@example.invalid';$('consent').checked=$('eligible').checked=true;
 entry.requestSubmit();
 setTimeout(()=>{$('proof').value='a'.repeat(64);$('verify').requestSubmit();
 setTimeout(()=>{motion.checked=true;btn.click();btn.click();
 setTimeout(()=>{if((expected==='audiobook'?(!$('coupon-panel')&&detail.textContent.includes('single-use')):$('coupon-panel')?.textContent.includes('JTREAD'))&&wheel.dataset.outcome===expected&&calls.join(',')==='status,entry,confirm,spin'&&btn.disabled)document.body.dataset.pass='yes'},100)
 },100)},100)},100);
 `;
 const file=join(dir,'index.html');
 writeFileSync(file,html.replace('<script src="mystery-vault.js" defer></script>',()=>'<script>'+mock+'</script><script>'+client+'</script><script>'+run+'</script>'));
 const out=execFileSync(process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',['--headless','--no-first-run','--disable-background-networking','--user-data-dir='+join(dir,'profile'),'--virtual-time-budget=2000','--dump-dom',pathToFileURL(file).href],{encoding:'utf8',timeout:15000,stdio:['ignore','pipe','ignore']});
 assert.ok(out.includes('data-pass="yes"'),out.match(/<body[^>]*>/)?.[0]+' '+out.match(/id="serviceStatus"[^>]*>[^<]+/)?.[0]);
 }finally{rmSync(dir,{recursive:true,force:true,maxRetries:5})}
 });
}

import {execFileSync} from 'node:child_process';
import {mkdtempSync,rmSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
const url='https://jaytree-mystery-vault.jaytreebooks.workers.dev/mystery-vault.html';
const chrome='C:/Program Files/Google/Chrome/Application/chrome.exe';
const tag=(s,id)=>s.match(new RegExp('<[^>]+id="'+id+'"[^>]*>'))?.[0]||'';
const isHidden=(s,id)=>/\bhidden(?:="[^"]*")?(?:\s|>)/.test(tag(s,id));
for(const size of ['390,844','1280,900']){
 const profile=mkdtempSync(join(tmpdir(),'r47-live-readonly-'));
 try{
  const dom=execFileSync(chrome,['--headless','--disable-gpu','--no-first-run','--disable-sync','--disable-default-apps','--disable-background-networking','--user-data-dir='+profile,'--window-size='+size,'--virtual-time-budget=7000','--dump-dom',url],{encoding:'utf8',timeout:18000,stdio:['ignore','pipe','ignore']});
  const request=dom.match(/<button[^>]+id="request"[^>]*>([^<]+)<\/button>/)?.[1]||'';
  const result={size,request,entryVisible:!!tag(dom,'entry')&&!isHidden(dom,'entry'),legacyLinkHidden:!!tag(dom,'kit-start')&&isHidden(dom,'kit-start'),verificationHidden:!!tag(dom,'verify')&&isHidden(dom,'verify'),noSubmission:true};
  result.pass=request==='SUBSCRIBE &amp; SPIN'&&result.entryVisible&&result.legacyLinkHidden&&result.verificationHidden;
  console.log(JSON.stringify(result));if(!result.pass)process.exitCode=1;
 }finally{rmSync(profile,{recursive:true,force:true,maxRetries:5})}
}
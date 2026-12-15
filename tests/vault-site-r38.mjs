import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdtempSync,rmSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
const src=readFileSync(new URL('../mystery-vault-popup.js',import.meta.url),'utf8');
for(const mode of ['desktop','mobile','returning','audio','offline','qa','privacy']){
 test(mode,()=>{
 const dir=mkdtempSync(join(tmpdir(),'jt-r38-'));
 try{
 const path=mode==='audio'?'/audiobooks.html':mode==='privacy'?'/privacy.html':'/';
 const fixture=src.replace('location.origin','"https://www.jaytreebooks.com"').replaceAll('location.pathname',JSON.stringify(path));
 const html=`<!doctype html><meta charset="utf-8"><body><section id="collection"></section><script>
 const mode='${mode}';
 window.fetch=async()=>Response.json({campaign:'MV-20261213',open:mode!=='offline',live:mode!=='qa',rulesReady:true,fulfillmentReady:true});
 if(mode==='returning')localStorage.setItem('jt-vault-visited-1','1');
 ${fixture}
 let early=false;
 setTimeout(()=>early=!!document.querySelector('dialog[open]'),4700);
 setTimeout(async()=>{
 const d=document.querySelector('dialog'),b=document.querySelector('#jt-r-open');
 let ok=!early;
 if(['offline','qa','privacy'].includes(mode))ok=ok&&!d&&!b;
 else{
 ok=ok&&b&&d&&d.open===(mode!=='returning');
 if(mode==='audio')ok=ok&&b.nextElementSibling.id==='collection';
 if(d.open){ok=ok&&d.getBoundingClientRect().width<=innerWidth&&d.scrollWidth<=d.clientWidth+1;d.querySelector('button').click();ok=ok&&!d.open}
 b.click();setTimeout(()=>{if(ok&&d.open&&d.querySelector('a').href==='https://jaytree-mystery-vault.jaytreebooks.workers.dev/mystery-vault.html')document.body.dataset.pass='yes'},150);return
 }
 if(ok)document.body.dataset.pass='yes'
 },5500);
 </script></body>`;
 const f=join(dir,'test.html');writeFileSync(f,html);
 const result=execFileSync(process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',
 ['--headless','--no-first-run','--disable-background-networking','--user-data-dir='+join(dir,'profile'),'--virtual-time-budget=6500','--window-size='+(mode==='mobile'?'390,844':'1366,768'),'--dump-dom',pathToFileURL(f).href],{encoding:'utf8',timeout:12000,stdio:['ignore','pipe','ignore']});
 assert.ok(result.includes('<body data-pass="yes"'));
 }finally{rmSync(dir,{recursive:true,force:true,maxRetries:5})}
 });
}

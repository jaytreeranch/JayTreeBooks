const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
function setup(host='jaytreebooks.com'){
 const events=[],listeners=[];
 const window={location:{hostname:host,pathname:'/audiobooks/second-draft.html',search:''},gtag:(...a)=>events.push(a)};
 const document={title:'Audio',body:{dataset:{}},addEventListener:(n,f,c)=>listeners.push({n,f,c})};
 vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../tracking.js'),'utf8'),{window,document,URLSearchParams,sessionStorage:{getItem:()=>null,setItem:()=>{}}});
 return {window,events,listeners,click:(href='https://payhip.com/b/GejHn',book='second-draft')=>listeners.filter(x=>x.n==='click').forEach(x=>x.f({target:{closest:()=>({dataset:{book},getAttribute:()=>href})}}))};
}
test('single checkout intent with correct book and no purchase or revenue',()=>{
 const x=setup();x.click();x.window.gtag('event','audiobook_payhip',{book:'second-draft'});x.window.gtag('event','audiobook_payhip',{book:'second-draft'});
 const intents=x.events.filter(e=>e[1]==='audiobook_checkout_click');
 assert.equal(intents.length,1);assert.equal(intents[0][2].placement,'audiobook_detail');assert.equal(intents[0][2].book,'second-draft');
 assert.ok(x.events.every(e=>e[1]!=='purchase'&&!('value' in e[2])));
});
test('reject unrelated links, unknown titles and preview hosts',()=>{
 const x=setup();x.click('https://example.com/b/GejHn');x.click('https://payhip.com/b/GejHn','unknown');assert.equal(x.events.length,0);
 const y=setup('localhost');y.click();assert.equal(y.events.length,0);
});

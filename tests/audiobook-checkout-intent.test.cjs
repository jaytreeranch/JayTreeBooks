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

test('each verified catalog product retains checkout intent with linker and campaign parameters',()=>{
 const catalog=JSON.parse(fs.readFileSync(path.join(__dirname,'../data/storefront-catalog.json'),'utf8'));
 for(const b of catalog.books.filter(b=>b.audiobook_status==='available')){
  const x=setup();
  x.click(b.payhip_url+'?_gl=synthetic-test-only&utm_source=qa',b.slug);
  const events=x.events.filter(e=>e[1]==='audiobook_checkout_click');
  assert.equal(events.length,1,b.slug);
  assert.equal(events[0][2].book,b.slug);
  assert.equal(events[0][2].checkout_provider,'payhip');
  assert.ok(!JSON.stringify(events).includes('synthetic-test-only'));
  assert.ok(!JSON.stringify(events).includes('https://payhip.com'));
 }
});
test('reject mismatched product, deceptive URLs, unapproved parameters and fragments',()=>{
 const x=setup();
 for(const href of [
  'https://payhip.com/b/Zf7tv?_gl=qa',
  'https://payhip.com.evil.example/b/GejHn?_gl=qa',
  'https://payhip.com@evil.example/b/GejHn',
  'https://payhip.com/b/GejHn/extra',
  'http://payhip.com/b/GejHn',
  'https://payhip.com/b/GejHn?redirect=elsewhere',
  'https://payhip.com/b/GejHn#other',
 ]) x.click(href);
 assert.equal(x.events.length,0);
});

const {chromium}=require('playwright-core'),assert=require('node:assert/strict'),fs=require('fs');
const books=JSON.parse(fs.readFileSync('data/storefront-catalog.json')).books;
(async()=>{
 const browser=await chromium.launch({channel:process.env.CHROME_CHANNEL || 'chrome',headless:true});
 try {
 for(const width of [390,1366]){
 const p=await browser.newPage({viewport:{width,height:860},timezoneId:'Asia/Tokyo'});
 p.on('pageerror',e=>console.log(e.message.slice(0,120)));
 const live=process.argv[2];
 await p.route('**/*',r=>/^(file:|https:\/\/(www\.)?jaytreebooks\.com\/)/.test(r.request().url())?r.continue():r.abort());
 await p.clock.setFixedTime(new Date('2026-12-30T15:00Z'));
 await p.goto(live||require('url').pathToFileURL(process.cwd()+'/home-v2.html').href,{waitUntil:'domcontentloaded'});
 const hero=p.locator('.jt-hero').first();
 for(const [date,slug] of [['2026-12-30T15:00','the-absconding'],['2027-01-04T05:59','the-absconding'],['2027-01-04T06:00','the-hollow-year'],['2027-01-11T06:00','the-hollow-bell'],['2027-01-18T06:00','the-correction'],['2027-01-25T06:00','second-draft'],['2027-03-15T05:00','the-hollow-year']]){
 await p.clock.setFixedTime(new Date(date+'Z'));
 await p.evaluate(()=>window.dispatchEvent(new Event('pageshow')));
 const b=books.find(x=>x.slug===slug);
 assert.equal(await hero.getAttribute('data-novel'),slug);
 for(const [sel,key,col] of [['.jt-hero-art a','href','book_page'],['img','src','cover'],['.jt-text-link','href','chapter_page'],['[data-track=featured_amazon]','href','amazon_url']])assert.equal(await hero.locator(sel).first().getAttribute(key),b[col]);
 assert.equal(await hero.locator('h1').textContent(),b.tagline);
 assert.equal(await hero.locator('.jt-opening p').textContent(),b.description);
 assert.ok(await hero.evaluate(h=>h.scrollWidth<=innerWidth+1));
 }
 console.log(width,'PASS',p.url());await p.close();
 }
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,300));process.exitCode=1})
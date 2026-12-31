/* R38. No reward is drawn on the storefront. */
(() => {
  "use strict";
  const origin = "https://jaytree-mystery-vault.jaytreebooks.workers.dev";
  const seen = "jt-vault-visited-1";
  if (window.__jtRewards || !/^https:\/\/(www\.)?jaytreebooks\.com$/.test(location.origin) ||
      /(?:privacy|terms|rules|404|mystery-vault|checkout|unsubscribe|thank-you|admin|preview)/i.test(location.pathname)) return;
  window.__jtRewards = true;
  const audio = /^\/audiobooks(?:\.html)?\/?$/i.test(location.pathname);
  const make = (tag, text) => {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    return node;
  };
  const available = async () => {
    try {
      const r = await fetch(origin + "/health", {credentials:"omit",cache:"no-store",redirect:"error",
        referrerPolicy:"no-referrer",signal:AbortSignal.timeout(4000)});
      if (!r.ok) return false;
      const s = await r.json();
      return s.campaign === "MV-20261213" && s.open === true && s.rulesReady === true &&
        s.fulfillmentReady === true && s.live === true;
    } catch { return false; }
  };
  async function mount() {
    if (!await available()) return;
    const dialog = make("dialog");
    dialog.id = "jt-rewards";
    dialog.setAttribute("aria-labelledby","jt-r-title");
    const css = make("style", `
#jt-rewards,#jt-r-open{font:600 16px/1.45 system-ui,sans-serif;color:#fff4db;background:#10252a;border:1px solid #cca96c;box-shadow:0 12px 48px #0006;box-sizing:border-box}
#jt-r-open{border-radius:28px;cursor:pointer;padding:12px 20px;position:fixed;bottom:max(22px,env(safe-area-inset-bottom));right:16px;z-index:1000}
#jt-r-open.jt-inline{display:block;position:static;margin:20px auto;width:min(94%,630px);border-radius:10px;background:#f1cc83;color:#14262a}
#jt-rewards{position:fixed;inset:0;margin:auto;width:min(92vw,430px);max-height:91dvh;overflow:auto;border-radius:18px;text-align:center;padding:24px}
#jt-rewards::backdrop{background:#020d12cc}
#jt-rewards h2{color:#ffe5ad;font:normal 32px Georgia,serif;margin:12px 0}
#jt-rewards p{font:400 16px/1.45 system-ui;color:#fffcf0;margin:12px 0}
#jt-rewards small{display:block;color:#cecec3;margin:10px auto;font-size:13px}
#jt-rewards button{cursor:pointer;background:transparent;color:#ffeaca;border:0;font:inherit;min-height:44px}
#jt-rewards a{display:block;background:#f1cc83;color:#10252a;font-weight:700;border-radius:8px;padding:13px;text-decoration:none}
#jt-rewards .dial{margin:5px auto;width:min(48vw,24vh,200px);aspect-ratio:1;border:5px double #f4ca77;border-radius:50%;position:relative;background:conic-gradient(from -36deg,#26545d 20%,#815c39 0 40%,#24505a 0 60%,#755232 0 80%,#326061 0);box-shadow:0 0 20px #ffd88422}
#jt-rewards .dial span{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);font:700 clamp(12px,3.3vw,16px) system-ui;color:white}
#jt-rewards .dial::after{content:"JT";position:absolute;inset:35%;background:#0d2125;border-radius:50%;display:grid;place-items:center;border:2px solid #ddba7a;color:#ffe2ab}
`);
    const title = make("h2","Spin the Mystery Vault");
    title.id = "jt-r-title";
    const dial = make("div");
    dial.className = "dial";
    dial.setAttribute("aria-hidden","true");
    ["10%","15%","20%","25%","Free"].forEach((text,i)=>{
      const label=make("span",text), angle=i*2*Math.PI/5;
      label.style.left=(50+34*Math.sin(angle))+"%";
      label.style.top=(50-34*Math.cos(angle))+"%";
      dial.append(label);
    });
    const go=make("a","Subscribe & spin");
    go.href=origin+"/mystery-vault.html";
    go.rel="noreferrer";
    const rules=make("a","Eligibility and prize rules");
    rules.href="/mystery-vault-rules.html";
    rules.style.cssText="background:none;color:inherit;text-decoration:underline;font-size:14px";
    const close=make("button","Close");
    close.type="button";
    close.onclick=()=>dialog.close();
    dialog.append(title,dial,make("p","Join JayTree Case Files for The Last Checkout. Win a discount on any of our six individual audiobooks or a free copy of Second Draft. Codes for 10%, 15% and 20% also work on eligible merchandise."),
      make("small","Prize odds: 10% off (59%), 15% (20%), 20% (12%), 25% (7%), free (2%)."),
      go,rules,make("small","Worldwide, 18+ where permitted. Enter your email to get started. One entry per eligible subscriber. No purchase required."),close);
    const open=make("button",audio?"Spin to Win · Audiobooks":"Mystery Vault");
    open.id="jt-r-open";
    open.type="button";
    open.setAttribute("aria-haspopup","dialog");
    const catalog=audio && document.querySelector("#collection");
    if(audio&&!catalog)return;
    document.head.append(css);
    document.body.append(dialog);
    if(catalog){open.className="jt-inline";catalog.before(open)}else document.body.append(open);
    function retire(){dialog.close();open.remove();dialog.remove();css.remove()}
    async function show(auto){
      if(!await available()){retire();return}
      if(!open.isConnected||dialog.open||document.hidden||document.querySelector("dialog[open]"))return;
      try{
        if(auto&&(localStorage.getItem(seen)||document.activeElement!==document.body))return;
        localStorage.setItem(seen,"1");
      }catch{if(auto)return}
      dialog.showModal();
    }
    go.onclick=async e=>{
      e.preventDefault();
      if(!await available()){retire();return}
      if(dialog.open)location.assign(go.href);
    };
    open.onclick=()=>show(false);
    window.addEventListener("pageshow",async e=>{if(e.persisted&&!await available())retire()});
    if (!(location.pathname.endsWith('/merch.html') && ['10','15','20'].includes(new URLSearchParams(location.search).get('vault')))) setTimeout(()=>show(true),5000);
  }
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",mount,{once:true});
  else mount();
})();

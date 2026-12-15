/* Mystery Vault sitewide preview. No entry, prize, email, tracking or network calls. */
(() => {
  "use strict";
  if (window.__jaytreeVaultPreview) return;
  window.__jaytreeVaultPreview = true;
  const init = () => {
    const mount = document.querySelector("[data-jtv-preview]");
    const path = location.pathname.replace(/\/+$/, "");
    if (!mount && /\/(?:mystery-vault|404)\.html$/i.test(path)) return;
    const audio = /\/audiobooks\.html$/i.test(path);
    const storageKey = "jaytree-mystery-vault-preview-seen-v1";
    const tiers = [
      ["Complete mystery story", "STORY", 25, "#3e5153"],
      ["10% off", "10%", 30, "#82613a"],
      ["15% off", "15%", 20, "#3b555c"],
      ["20% off", "20%", 12, "#705340"],
      ["25% off", "25%", 7, "#3e6260"],
      ["Bonus mystery dossier", "6", 4, "#78564a"],
      ["Free audiobook", "7", 2, "#b68b3e"]
    ];
    const el = (tag, cls, text) => {
      const n = document.createElement(tag);
      if (cls) n.className = cls;
      if (text) n.textContent = text;
      return n;
    };
    const svgEl = (tag, attrs) => {
      const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
      for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
      return n;
    };
    const btn = (label, cls) => {const b=el("button",cls,label);b.type="button";return b;};
    const css = el("style");
    css.textContent = [
      '.jtv-shell,.jtv-shell *,.jtv-promo,.jtv-float{box-sizing:border-box}',
      '.jtv-shell{font:16px/1.45 system-ui,sans-serif;color:#eee5d4;background:linear-gradient(145deg,#293436,#131b20 75%);border:1px solid #a48755;border-radius:16px;padding:20px;max-width:760px;margin:auto;text-align:center}',
      '.jtv-shell h2{font:700 clamp(1.5rem,4vw,2.4rem)/1.1 Georgia,serif;color:#f1d6a0;margin:8px 0}.jtv-kicker{font-size:.72rem;letter-spacing:.13em;color:#e5c68a;font-weight:800}.jtv-note{font-size:.86rem;color:#e2d5bb;margin:8px 0;line-height:1.45}',
      '.jtv-dialog{border:0;padding:0;background:transparent;width:min(740px,calc(100% - 24px));max-width:none;max-height:calc(100vh - 24px);max-height:calc(100dvh - 24px);overflow:auto;color:#eee5d4;overscroll-behavior:contain}.jtv-dialog::backdrop{background:#05090dd9}.jtv-dialog .jtv-shell{position:relative;padding-top:48px}.jtv-close{position:absolute;right:10px;top:9px;width:40px;height:40px;border:1px solid #a48755;border-radius:50%;background:#172025;color:#eee5d4;font-size:26px;cursor:pointer;line-height:1}',
      '.jtv-layout{display:grid;grid-template-columns:minmax(0,1.08fr) minmax(0,1fr);gap:18px;align-items:center;margin-top:14px}.jtv-rim{position:relative;max-width:340px;aspect-ratio:1;margin:15px auto 8px;border:7px solid #6b6659;border-radius:50%;box-shadow:0 0 0 2px #d0ad69,0 6px 26px #000;background:#0c1418}.jtv-wheel{width:100%;height:100%;display:block;border-radius:50%;transform-origin:50% 50%}.jtv-pointer{position:absolute;z-index:1;top:-10px;left:calc(50% - 12px);width:24px;height:34px;background:#f2d69b;clip-path:polygon(0 0,100% 0,50% 100%)}',
      '.jtv-gold,.jtv-float{font:800 .83rem/1.2 system-ui,sans-serif;letter-spacing:.04em;border:1px solid #e4c284;border-radius:7px;color:#17150f;background:linear-gradient(#f2d8a3,#bd9555);padding:12px 17px;min-height:44px;cursor:pointer;box-shadow:0 3px 10px #0003}.jtv-gold:disabled{opacity:.65;cursor:wait}.jtv-shell button:focus-visible,.jtv-float:focus-visible,.jtv-promo button:focus-visible{outline:3px solid white;outline-offset:3px}',
      '.jtv-legend{margin:0;padding:0;list-style:none;text-align:left}.jtv-legend li{display:flex;gap:8px;align-items:center;justify-content:space-between;font-size:.82rem;margin:0;padding:8px 0;border-bottom:1px solid #ffffff1f}.jtv-key{display:inline-block;width:19px;height:19px;border:1px solid #af9a70;border-radius:3px;flex:none}.jtv-label{flex:1}.jtv-odds{font-variant-numeric:tabular-nums;color:#e5c68a;white-space:nowrap}',
      '.jtv-float{position:fixed;bottom:calc(16px + env(safe-area-inset-bottom,0px));right:calc(16px + env(safe-area-inset-right,0px));z-index:80;max-width:calc(100vw - 32px);font-size:.78rem;padding:11px 13px}.jtv-promo{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:14px clamp(16px,4vw,44px);background:#1b2529;border-block:1px solid #a48755;color:#eee5d4;font:16px/1.45 system-ui,sans-serif}.jtv-promo strong{display:block;color:#efd39a}.jtv-promo span{font-size:.85rem}.jtv-promo .jtv-gold{flex:none}',
      '@media(max-width:560px){.jtv-layout{grid-template-columns:1fr;gap:6px}.jtv-rim{max-width:min(220px,80vw)}.jtv-shell{padding:12px}.jtv-dialog .jtv-shell{padding-top:48px}.jtv-legend li{padding:5px 0}.jtv-promo{flex-wrap:wrap}.jtv-promo .jtv-gold{width:100%}.jtv-float{bottom:calc(10px + env(safe-area-inset-bottom,0px));right:10px}.jtv-dialog{width:calc(100% - 16px);max-height:calc(100dvh - 16px)}}'
    ].join("\n");
    document.head.append(css);
    function wheelPanel() {
      const shell = el("section","jtv-shell");
      shell.append(el("div","jtv-kicker","JAYTREE BOOKS / MYSTERY VAULT"),el("h2","","Fortune favors the curious"),el("p","jtv-note","PREVIEW — Entries are closed. Explore the planned reader rewards; this demo awards no prizes and collects no email addresses."));
      const layout=el("div","jtv-layout"), machine=el("div"), rim=el("div","jtv-rim");
      const pointer=el("span","jtv-pointer");pointer.setAttribute("aria-hidden","true");
      const wheel=svgEl("svg",{viewBox:"0 0 400 400",class:"jtv-wheel","aria-hidden":"true"});
      let a=0;const point=(d,r)=>[200+r*Math.sin(d*Math.PI/180),200-r*Math.cos(d*Math.PI/180)];
      const legend=el("ul","jtv-legend");
      for (const [i,t] of tiers.entries()) {
        const b=a+t[2]*3.6,m=(a+b)/2,p=point(a,194),q=point(b,194),xy=point(m,i>=5?171:131);
        wheel.append(svgEl("path",{d:"M200 200 L"+p.join(" ")+" A194 194 0 0 1 "+q.join(" ")+" Z",fill:t[3],stroke:"#d8bd89","stroke-width":"1.4"}));
        const text=svgEl("text",{x:xy[0],y:xy[1],"text-anchor":"middle","dominant-baseline":"central",transform:"rotate("+m+" "+xy.join(" ")+")",fill:"#fff0d0","font-size":i>=5?12:19,"font-weight":"800"});text.textContent=t[1];wheel.append(text);
        const li=el("li"),key=el("span","jtv-key");key.style.background=t[3];li.append(key,el("span","jtv-label",t[0]),el("span","jtv-odds",t[2]+"%"));legend.append(li);a=b;
      }
      wheel.append(svgEl("circle",{cx:200,cy:200,r:66,fill:"#172125",stroke:"#d6b26c","stroke-width":5}));
      const hub=svgEl("text",{x:200,y:196,"text-anchor":"middle",fill:"#e9c887","font-size":18,"font-weight":"bold"});hub.textContent="JAYTREE";wheel.append(hub);
      const sub=svgEl("text",{x:200,y:218,"text-anchor":"middle",fill:"#e9c887","font-size":14,"letter-spacing":3});sub.textContent="VAULT";wheel.append(sub);
      rim.append(pointer,wheel);const spin=btn("PREVIEW SPIN · NO PRIZE","jtv-gold");spin.id="jtv-demo-spin";
      const msg=el("p","jtv-note","Animation demonstration only.");msg.setAttribute("role","status");msg.id="jtv-demo-status";
      let angle=0;
      spin.addEventListener("click",()=>{
        if(spin.disabled)return;spin.disabled=true;msg.textContent="Preview spinning — no prize is being awarded.";
        const reduce=matchMedia("(prefers-reduced-motion: reduce)").matches;
        wheel.style.transition=reduce?"none":"transform 7.6s cubic-bezier(.12,.7,.17,1)";
        angle+=1523;wheel.style.transform="rotate("+angle+"deg)";
        setTimeout(()=>{spin.disabled=false;msg.textContent="Preview complete. No entry or prize was recorded.";},reduce?0:7600);
      });
      machine.append(rim,spin,msg);const rewards=el("div");rewards.append(el("p","jtv-kicker","PLANNED REWARD DISTRIBUTION"),legend,el("p","jtv-note","Planned: the complete short mystery for each eligible entry. Official rules will be available before the promotion opens."));
      layout.append(machine,rewards);shell.append(layout);return shell;
    }
    if(mount){mount.replaceChildren(wheelPanel());return;}
    let store;
    try{store=localStorage;store.getItem(storageKey);const k=storageKey+"-check";store.setItem(k,"1");store.removeItem(k);}catch{store=null;}
    const seen=()=>{try{return !store||store.getItem(storageKey)==="1";}catch{return true;}};
    const mark=()=>{try{store?.setItem(storageKey,"1");}catch{}};
    const dialog=el("dialog","jtv-dialog");dialog.id="jtv-popup";dialog.setAttribute("aria-label","Mystery Vault preview");
    const panel=wheelPanel(),close=btn("×","jtv-close");close.setAttribute("aria-label","Close Mystery Vault");panel.prepend(close);dialog.append(panel);document.body.append(dialog);
    let opener=null,oldOverflow="";
    function show(){
      if(dialog.open)return;mark();opener=document.activeElement;oldOverflow=document.body.style.overflow;
      if(typeof dialog.showModal!=="function"){location.href="/mystery-vault.html";return;}
      dialog.showModal();document.body.style.overflow="hidden";close.focus();
    }
    close.addEventListener("click",()=>dialog.close());
    dialog.addEventListener("click",e=>{if(e.target===dialog)dialog.close();});
    dialog.addEventListener("close",()=>{document.body.style.overflow=oldOverflow;opener?.focus?.();});
    if(audio){
      const bar=el("section","jtv-promo");bar.id="jtv-audiobook-promo";bar.setAttribute("aria-label","Mystery Vault preview");
      const copy=el("div");copy.append(el("strong","","Spin to Win — coming soon"),el("span","","Preview the Mystery Vault and planned audiobook rewards."));
      const b=btn("Spin to Win · Preview","jtv-gold");b.addEventListener("click",show);bar.append(copy,b);
      const catalog=document.querySelector("#collection");if(catalog)catalog.before(bar);else(document.querySelector("main")||document.body).prepend(bar);
    }else{
      const b=btn("Mystery Vault · Preview","jtv-float");b.id="jtv-floating";b.addEventListener("click",show);document.body.append(b);
    }
    // Once per browser storage, not per page or visit. Do not interrupt forms or other dialogs.
    if(!seen())setTimeout(()=>{if(!seen()&&!document.hidden&&!document.querySelector("dialog[open]")&&!document.activeElement?.matches("input,textarea,select,[contenteditable],button,a") )show();},5000);
  };
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init,{once:true});else init();
})();
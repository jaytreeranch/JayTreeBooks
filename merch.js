(() => {
  const design = document.querySelector('#merch-design'), kind = document.querySelector('#merch-kind');
  if (!design || !kind) return;
  const store = 'https://merch.jaytreebooks.com';
  // Accept the previous signed-off snapshot during the producer transition.
  const snapshotStores = new Set([store, 'https://jaytree-marketplace-shop.fourthwall.com']);
  const groups = {'Apparel':['T-shirt','Hoodie'],'Coffee mugs':['Mug'],'Collectible stickers':['Sticker'],'Notebooks & totes':['Notebook','Tote']};
  const kinds = Object.values(groups).flat();
  const rate = new URLSearchParams(location.search).get('vault');
  const vault = ['10','15','20'].includes(rate);
  const eligible = new Set([
    "second-draft-literary-writers-notebook",
    "read-between-the-clues-literary-book-tote",
    "the-hollow-bell-millbrook-falls-t-shirt",
    "jaytree-universe-literary-crest-hoodie",
    "millbrook-falls-literary-coffee-mug",
    "the-hollow-bell-literary-coffee-mug",
    "second-draft-literary-coffee-mug",
    "jaytree-universe-literary-coffee-mug",
    "read-between-the-clues-literary-coffee-mug",
    "second-draft-collectible-vinyl-sticker",
    "read-between-the-clues-collectible-vinyl-sticker",
    "jaytree-universe-collectible-vinyl-sticker",
    "millbrook-falls-collectible-vinyl-sticker",
    "the-hollow-bell-collectible-vinyl-sticker"
]);
  if (vault) {
    if (rate !== '10') eligible.delete('jaytree-universe-literary-crest-hoodie');
    const note = document.createElement('p');
    note.textContent = 'Mystery Vault | Copy your winning code and enter it at checkout for ' + rate + '% off the items shown. Shipping is extra. ';
    const reset = document.createElement('a');
    reset.href = '/merch.html';
    reset.textContent = 'Show all merchandise';
    note.append(reset);
    document.querySelector('#merch-result').before(note);
  }
  function filter() {
    let count = 0;
    for (const card of document.querySelectorAll('.merch-card')) {
      const slug = card.querySelector('a[href*="/products/"]')?.getAttribute('href').split('/products/')[1]?.split(/[?#]/)[0];
      card.hidden = Boolean((vault && !eligible.has(slug)) || (design.value && card.dataset.design !== design.value) || (kind.value && card.dataset.kind !== kind.value));
      if (!card.hidden) count++;
    }
    for (const section of document.querySelectorAll('section[aria-label]')) {
      const products = [...section.querySelectorAll('.merch-card')];
      if (products.length) section.hidden = products.every(card => card.hidden);
    }
    document.querySelector('#merch-result').textContent = count ? count + ' available product' + (count === 1 ? '' : 's') : 'This combination is not yet available. Try another artwork or product.';
  }
  function validate(data) {
    if (!data || data.schema !== 1 || !snapshotStores.has(data.store) || !/^\d{4}-\d{2}-\d{2}$/.test(data.checked)) throw Error('Invalid snapshot');
    if (!Array.isArray(data.products) || !data.products.length || data.products.length > 50) throw Error('Invalid product count');
    const seen = new Set();
    for (const p of data.products) {
      if (!p || typeof p.slug !== 'string' || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(p.slug) || seen.has(p.slug)) throw Error('Invalid slug');
      seen.add(p.slug);
      if (typeof p.name !== 'string' || !p.name.trim() || p.name.length > 180 || typeof p.design !== 'string' || !p.design.trim() || p.design.length > 100 || !kinds.includes(p.category) || !/^(?:From )?\$[1-9]\d*\.\d{2}$/.test(p.price)) throw Error('Invalid merchandise metadata');
      const image = new URL(p.image);
      if (image.protocol !== 'https:' || image.hostname !== 'imgproxy.fourthwall.dev' || image.port || image.username || image.password || !image.pathname.includes('/enc/') || !image.pathname.endsWith('.jpg')) throw Error('Invalid image');
    }
    return data.products;
  }
  function make(tag, cls, content) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (content !== undefined) e.textContent = content;
    return e;
  }
  function card(p) {
    const e=make('article','merch-card'); e.dataset.design=p.design; e.dataset.kind=p.category;
    const image=make('img'); image.src=p.image; image.alt=p.name; image.loading='lazy'; image.decoding='async'; image.width=480; image.height=480;
    const copy=make('div','merch-copy');
    const a=make('a','jt-btn primary','View product'); a.href=store+'/products/'+p.slug; a.dataset.track='storefront_merchandise'; a.dataset.placement='merch_catalog'; a.setAttribute('aria-label','Find '+p.name+' on Fourthwall');
    copy.append(make('h3','',p.name),make('p','merch-price',p.price),make('p','','Made to order · Fourthwall'),a);
    e.append(image,copy); return e;
  }
  function selectOptions(select, values, label) {
    const current=select.value; const opts=[new Option(label,'')];
    for (const v of [...new Set(values)].sort()) opts.push(new Option(v,v));
    select.replaceChildren(...opts); if(values.includes(current))select.value=current;
  }
  function apply(data) {
    const products=validate(data);
    const old=[...document.querySelectorAll('section[aria-label]')].filter(s=>s.querySelector('.merch-card'));
    if (!old.length) throw Error('Missing fallback');
    const fragment=document.createDocumentFragment();
    for (const [name,types] of Object.entries(groups)) {
      const rows=products.filter(p=>types.includes(p.category)); if(!rows.length)continue;
      const section=make('section','jt-section'); section.setAttribute('aria-label',name);
      const wrap=make('div','jt-wrap'); const grid=make('div','merch-grid');
      for(const p of rows)grid.append(card(p));
      wrap.append(make('h2','',name),grid); section.append(wrap); fragment.append(section);
    }
    old[0].before(fragment); old.forEach(s=>s.remove());
    selectOptions(design,products.map(p=>p.design),'All artwork'); selectOptions(kind,products.map(p=>p.category),'All products');
    const stamp=document.querySelector('#merch-catalog-date'); if(stamp) stamp.textContent='Live inventory snapshot: '+data.checked+'. Prices in USD before shipping and tax; final availability and pricing appear at the storefront.';
    filter();
  }
  design.addEventListener('change', filter);
  kind.addEventListener('change', filter);
  filter();
  // Public JSON only, not remote executable code. Leave the static page intact on error.
  if (location.hostname === 'jaytreebooks.com' || location.hostname === 'www.jaytreebooks.com') {
    fetch('https://raw.githubusercontent.com/jaytreeranch/JayTreeBooks/catalog/merch-live/merch-live.json',{credentials:'omit',cache:'no-cache',signal:AbortSignal.timeout(5000)})
      .then(r=>{if(!r.ok)throw Error('Inventory unavailable');return r.json();})
      .then(apply).catch(()=>{});
  }
})();

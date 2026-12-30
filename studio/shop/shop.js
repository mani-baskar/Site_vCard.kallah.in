// Studio DEV shop. The server calculates prices and verifies the Admin challenge.
;(() => {
  'use strict';
  if (launch.screen !== 'home') return;
  const {categories, items, plans, delivery} = JSON.parse($('#ks-data').textContent);
  const defaults = new Map(items.map(p=>[p.id,p.image]));
  const designs = new Map(), shots = new Map();
  const routes = new Map([['stands','#shop/stands'],['keys','#shop/keychains']]);
  const pathGroup = () => [...routes].find(([,url])=>location.hash===url)?.[0];
  const shopHash = () => location.hash==='#shop' || !!pathGroup();
  const collection = key => items.find(p=>p.category===key && routes.has(key));
  let lighting='L', category='', query='', page=0, selected='', editing='';
  const pageSize = 12;
  let catalogRequest = 0, catalogReady = false;
  async function refreshCatalog() {
    const seq = ++catalogRequest;
    try {
      const data = await api('shop-catalog');
      if (seq!==catalogRequest || shop.hidden) return;
      const next = data.items.map(p=>({
        ...p,image:p.image||defaults.get(p.id),
        gallery:(p.gallery||[]).map(src=>src||defaults.get(p.id)).filter(Boolean),
        youtube:(p.youtube||[]).filter(id=>/^[A-Za-z0-9_-]{11}$/.test(id))
      }));
      if (next.some(p=>!routes.has(p.category) && !p.image)) throw Error('CATALOG');
      designs.clear();
      for (const d of data.designs || []) if (/^[0-9]{3}$/.test(d.id)) designs.set(d.id,d);
      if (next.some(p=>routes.has(p.category)) && !designs.size) throw Error('CATALOG');
      items.splice(0,items.length,...next);
      catalogReady=true;
      let removed=false;
      if (!ready) {removed=restore()||false; ready=true}
      for (const sku of list.keys()) if (!find(sku)) {list.delete(sku);removed=true}
      group=pathGroup() || group;
      if (!items.some(p=>p.category===group)) group='all';
      storefront();
      update();openPick();
      if (removed) tell('Unavailable products were removed from your cart.');
    } catch {
      if (seq!==catalogRequest || shop.hidden) return;
      $('#ks-grid').innerHTML='<p role="alert">Products are unavailable. <button class="ks-text" data-ks="retry">Try again</button></p>';
    }
  }
  function find(key) {
    const [sku,code,...rest]=key.split(':');
    const p=items.find(p=>p.id===sku);
    if (code===undefined) return p && !routes.has(p.category) ? p : undefined;
    const design=designs.get(code);
    if (routes.has(p?.category) && design && !rest.length)
      return {...p,id:key,design,name:p.name+' · #'+code+' '+design.name};
  }
  function productCount(id) {
    const sku=id.split(':')[0];
    let n=0;
    for (const [key,count] of list) if (key.split(':')[0]===sku) n+=count;
    return n;
  }
  const storageKey = 'kallah-shop-v1';
  const bag = '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M4 7h16l1 14H3L4 7ZM8 10V6a4 4 0 0 1 8 0v4"/></svg>';
  const price = n => money(n * 100);
  const planPrice = p => plans[p.plan][p.years];
  const years = n => n === 1 ? '1 year' : n+' years';
  const shop = document.createElement('section');
  shop.id = 'ks-shop';
  shop.hidden = true;
  shop.setAttribute('aria-label','QR shop');
  stage.after(shop);
  const dialog = document.createElement('dialog');
  dialog.id = 'ks-dialog';
  dialog.setAttribute('aria-labelledby','ks-title');
  document.body.append(dialog);
  const list = new Map();
  let website = null, group = 'all', viewed = '', savedScroll = 0;
  let sort = 'featured', ready = false, origin = null;

  function restore() {
    // Never trust stored prices, images, text, or unknown SKUs.
    try {
      const data = JSON.parse(sessionStorage.getItem(storageKey));
      if (!data) return;
      let removed=false;
      for (const [key,n] of Object.entries(data.items||{})) {
        if (Number.isInteger(n) && n > 0 && find(key) && productCount(key)+n<=99) list.set(key,n);
        else removed=true;
      }
      const w = data.website;
      if (w && Number.isInteger(w.years) && ['connect','showcase','business'].includes(w.plan) && plans[w.plan][w.years] && theme(w.id))
        website = {id:w.id, years:w.years, plan:w.plan};
      return removed;
    } catch { /* An in-memory bag still works with storage disabled. */ }
  }
  function update() {
    try {
      sessionStorage.setItem(storageKey,JSON.stringify({items:Object.fromEntries(list),website}));
    } catch { /* Keep the bag in this document. */ }
    const count = [...list.values()].reduce((a,b) => a+b, website ? 1 : 0);
    for (const el of document.querySelectorAll('[data-ks-count]')) {
      el.textContent = count;
      el.hidden = !count;
    }
    if (!shop.hidden) {
      const selected = $('#ks-selected');
      selected.textContent = website ? 'Edit website' : 'Add website';
      $('#ks-plan-info').textContent = website
        ? theme(website.id).title[0]+' · '+cap(website.plan)+' · '+years(website.years)+' · '+price(planPrice(website))
        : 'Pair a VCard website with any QR accessory.';
      $('#ks-status').textContent = count+' '+(count === 1 ? 'item' : 'items')+' in cart';
    }
  }
  function stepper(p) {
    const n = list.get(p.id) || 0;
    if (!n) return `<button class="ks-add" data-ks="plus" data-id="${p.id}" aria-label="Add ${esc(p.name)} to cart">${icon('plus')} Add to cart</button>`;
    return `<div class="ks-step">
      <button aria-label="Decrease ${esc(p.name)}" data-ks="minus" data-id="${p.id}">−</button>
      <strong>${n}</strong>
      <button aria-label="Increase ${esc(p.name)}" data-ks="plus" data-id="${p.id}" ${productCount(p.id)>=99?'disabled':''}>+</button>
    </div>`;
  }
  // Keep the original files off the web tier. This cache only holds small,
  // flattened product photos for the pages visited in this tab.
  function thumbnail(d,kind=group) {
    const label=kind==='keys'?'keychain':'stand';
    return `<span class="ks-shot" data-shot="${d.id}" data-kind="${kind}" data-light="${lighting}">
      <img width="416" height="520" alt="${esc(d.name)} ${label} in ${lighting==='L'?'light':'dark'} surroundings"
        draggable="false" hidden></span>`;
  }
  const loading = new Map();
  async function loadPhotos(root) {
    const nodes=[...root.querySelectorAll('[data-shot]')];
    const error=root.querySelector('[data-photo-error]');
    if (error) error.hidden=true;
    const batches=new Map();
    for (const node of nodes) {
      const {kind,light,shot}=node.dataset;
      const prefix=kind+':'+light;
      if (!batches.has(prefix)) batches.set(prefix,{kind,light,ids:new Set()});
      batches.get(prefix).ids.add(shot);
    }
    function paint() {
      for (const node of nodes) {
        if (!node.isConnected) continue;
        const {kind,light,shot}=node.dataset;
        const photo=shots.get(kind+':'+light+shot);
        const img=node.querySelector('img');
        if (photo && img.hidden) {img.src=photo;img.hidden=false}
      }
    }
    paint();
    await Promise.all([...batches].map(async ([prefix,batch])=>{
      const pending=[...batch.ids];
      try {
        while (pending.length && nodes.some(n=>n.isConnected)) {
          const ids=pending.splice(0,pageSize);
          const fresh=ids.filter(id=>!shots.has(prefix+id) && !loading.has(prefix+id));
          if (fresh.length) {
            const req=api('shop-previews',{category:batch.kind,light:batch.light,ids:fresh}).then(({previews})=>{
              for (const id of fresh) {
                const url=previews[id];
                if (!url?.startsWith('data:image/webp;base64,')) throw Error('DESIGN');
                shots.set(prefix+id,url);
              }
            }).finally(()=>fresh.forEach(id=>loading.delete(prefix+id)));
            fresh.forEach(id=>loading.set(prefix+id,req));
          }
          await Promise.all(ids.map(id=>loading.get(prefix+id)));
          paint();
        }
      } catch {
        if (error?.isConnected && nodes.some(n=>n.isConnected)) error.hidden=false;
      }
    }));
  }
  const retryPhotos='<p data-photo-error hidden role="alert">Could not load previews. <button class="ks-text" data-ks="reload-photo">Try again</button></p>';
  const lights=()=>`<div class="ks-lights" role="group" aria-label="Preview lighting">
    ${['L','D'].map(k=>`<button data-ks="light" data-id="${k}" aria-pressed="${lighting===k}">${k==='L'?'Light':'Dark'}</button>`).join('')}
  </div>`;
  function galleryTop() {
    const target=$('#ks-collection');
    target.querySelector('h2')?.focus({preventScroll:true});
    target.scrollIntoView({block:'start'});
  }
  function browseDesigns(kind,key='') {
    if (!collection(kind)) return;
    if (dialog.open) dialog.close();
    editing=key;
    if (group!==kind) {query='';category='';page=0}
    group=kind;
    const hash=routes.get(group);
    if (location.hash!==hash) history.pushState(null,'',hash);
    grid();
    galleryTop();
  }
  function collectionCard(p) {
    const key=p.category==='keys';
    const picks=(key?['086','027','002']:['051','001','129']).map(id=>designs.get(id)).filter(Boolean);
    return `<article class="ks-card ks-collection-card">
        <button class="ks-showcase" data-ks="choose" data-id="${p.category}" aria-label="Explore ${esc(p.name)} designs">
          <span class="ks-fan" aria-hidden="true">${picks.map(d=>thumbnail(d,p.category)).join('')}</span>
          <span class="ks-editions">${designs.size} designs</span>
        </button>
        <div class="ks-info"><h3>${esc(p.name)}</h3>
          <p>${key?'3 mm clear acrylic · Rectangle':'Personalised desk display'}</p>
          <div class="ks-buy"><strong>${price(p.price)}</strong>
            <button class="ks-add" data-ks="choose" data-id="${p.category}">Choose design ${icon('next')}</button>
          </div>
        </div>
      </article>`;
  }
  function showGallery() {
    const panel=$('#ks-collection'), item=collection(group);
    panel.replaceChildren();
    shop.classList.toggle('ks-designs',!!item);
    if (!item) return;
    const title=group==='keys'?'QR keychain designs':'QR stand designs';
    const all=[...designs.values()], groups=[...new Set(all.map(d=>d.group))].sort();
    panel.innerHTML=`<div class="ks-dhead"><h2 tabindex="-1">${title}</h2>${lights()}</div>
      <p class="ks-intro">${price(item.price)} each · ${group==='keys'?'3 mm clear acrylic rectangle':'Personalised with your QR code'}</p>
      <div class="ks-tools">
        <select aria-label="Design category" id="ks-category">
          <option value="">All categories (${all.length})</option>
          ${groups.map(g=>`<option value="${esc(g)}">${esc(g)} (${all.filter(d=>d.group===g).length})</option>`).join('')}
        </select>
        <input type="search" id="ks-query" maxlength="80" aria-label="Find a design" placeholder="Search by name or number">
      </div>
      ${editing?`<p class="ks-editing">Changing ${esc(find(editing).name)} <button class="ks-text" data-ks="cancel-change">Cancel</button></p>`:''}
      <div class="ks-dmeta"><span role="status" id="ks-found"></span><button class="ks-text" data-ks="clear">Reset</button></div>
      <div id="ks-shots"></div>${retryPhotos}<div id="ks-turn"></div>`;
    const filter=$('#ks-category'), search=$('#ks-query');
    filter.value=category;search.value=query;
    filter.onchange=()=>{category=filter.value;page=0;renderPage()};
    search.oninput=()=>{query=search.value;page=0;renderPage()};
    renderPage();
  }
  function renderPage() {
    const panel=$('#ks-collection');
    if (!panel?.querySelector('#ks-shots')) return;
    const term=query.trim().toLowerCase().replace(/^#/,'');
    const rows=[...designs.values()].filter(d=>(!category || category===d.group) &&
      (/^\d{1,3}$/.test(term) ? d.id.includes(term) : term.split(/\s+/).every(w=>d.search.includes(w))));
    const pages=Math.ceil(rows.length/pageSize);
    page=Math.min(page,Math.max(0,pages-1));
    const start=page*pageSize, batch=rows.slice(start,start+pageSize);
    for (const b of panel.querySelectorAll('[data-ks="light"]')) b.setAttribute('aria-pressed',b.dataset.id===lighting);
    $('#ks-found').textContent=rows.length?`${start+1}–${start+batch.length} of ${rows.length} · ${category||'All categories'}`:'No designs found';
    $('#ks-shots').innerHTML=batch.map(d=>`<button class="ks-look" data-ks="preview" data-id="${d.id}" aria-label="Preview #${d.id} ${esc(d.name)}">
        ${thumbnail(d)}<span class="ks-caption"><span>#${d.id} · ${esc(d.group)}</span><b>${esc(d.name)}</b>${icon('arrow')}</span>
      </button>`).join('') || '<p>Try a different name or reset your filters.</p>';
    $('#ks-turn').innerHTML=pages<=1?'':`<button data-ks="turn" data-id="-1" ${page===0?'disabled':''}>Previous</button>
      <span>Page ${page+1} of ${pages}</span>
      <button data-ks="turn" data-id="1" ${page===pages-1?'disabled':''}>Next</button>`;
    loadPhotos(panel);
  }
  function showDesign(code) {
    const d=designs.get(code), item=collection(group);
    selected=code;
    openPanel('#'+code+' '+d.name,`<div class="ks-detail"><div id="ks-single"></div>
      <div class="ks-config"><div>${lights()}${retryPhotos}</div>
        <div><b>${esc(item.name)}</b> · ${esc(d.group)}
          ${group==='keys'?'<p>3 mm clear acrylic · Rectangle</p>':''}</div>
        <p>Compare the lighting, then choose your design. We’ll replace the sample QR code with yours.</p>
        ${notice}<button class="ks-dark ks-wide" data-ks="pick"></button>
        <button class="ks-wide" data-ks="close">Back to designs</button>
      </div></div>`,'design');
    paintDetail();
  }
  function paintDetail() {
    const p=collection(group);
    $('#ks-single').innerHTML=thumbnail(designs.get(selected));
    for (const b of dialog.querySelectorAll('[data-ks="light"]')) b.setAttribute('aria-pressed',b.dataset.id===lighting);
    dialog.querySelector('[data-ks="pick"]').textContent=(editing?'Update cart':'Add to cart')+' · '+price(p.price*(list.get(editing)||1));
    loadPhotos(dialog);
  }
  function pickDesign() {
    const sku=collection(group).id;
    const key=sku+':'+selected;
    const count=list.get(editing)||1;
    if (!editing && productCount(sku)+count>99) {
      const alert=dialog.querySelector('.ks-error');
      alert.textContent='You can order up to 99 of this product. Reduce the quantity in your cart.';
      alert.hidden=false;return;
    }
    if (editing) list.delete(editing);
    list.set(key,(list.get(key)||0)+count);
    editing='';update();
    cart();
  }

  function grid() {
    const products = items.filter(p => group === 'all' || (!routes.has(group) && p.category === group));
    if (sort !== 'featured') products.sort((a,b) => (a.price-b.price)*(sort==='asc'?1:-1));
    $('#ks-grid').innerHTML = products.map(p => routes.has(p.category) ? collectionCard(p) : `
      <article class="ks-card">
        <button class="ks-photo" data-ks="details" data-id="${p.id}" aria-label="View ${esc(p.name)}">
          <img width="508" height="508" loading="lazy" alt="${esc(p.name)}" src="${esc(p.image)}">
          <span>${icon('arrow')}</span>
          ${p.gallery.length||p.youtube.length?`<small class="ks-media-count">${1+p.gallery.length} photo${p.gallery.length?'s':''}${p.youtube.length?' · '+p.youtube.length+' video'+(p.youtube.length>1?'s':''):''}</small>`:''}
        </button>
        <div class="ks-info"><h3>${esc(p.name)}</h3><p>${esc(p.finish)}</p>
          <div class="ks-buy"><strong>${price(p.price)}</strong>
            <div data-ks-qty="${p.id}">${stepper(p)}</div>
          </div>
        </div>
      </article>`).join('');
    for (const b of shop.querySelectorAll('[data-ks="filter"]'))
      b.setAttribute('aria-pressed',b.dataset.id===group);
    $('#ks-results').textContent = products.length+(products.length===1?' product':' products');
    showGallery();
    if (group==='all') loadPhotos($('#ks-products'));
  }
  function storefront() {
    const filters = [{id:'all',name:'All'},...categories.filter(c=>items.some(p=>p.category===c.id))];
    shop.innerHTML = `
      <div class="ks-head"><div class="ks-wrap">
        <button class="ks-back" data-ks="back" aria-label="Back to ${currentScreen==='dashboard'?'my cards':'designs'}">${icon('back')}<span>${currentScreen==='dashboard'?'My cards':'Designs'}</span></button>
        <div class="ks-wordmark">KALLAH <span>Shop</span></div>
        <div class="ks-shop-links">${me.logged?'<button class="ks-orders-link" data-ks="orders">Orders</button>':''}
        <button class="ks-bag" data-ks="cart">${bag} Cart <b data-ks-count hidden></b></button></div>
      </div></div>
      <div class="ks-wrap">
        ${notice}
        <div class="ks-heading"><h2>QR accessories</h2>
          <label><span class="ks-sr">Sort products</span>
          <select id="ks-sort"><option value="featured">Featured</option><option value="asc">Price low to high</option><option value="desc">Price high to low</option></select></label>
        </div>
        <div class="ks-filter">
          <div role="group" aria-label="Product categories">${filters.map(c=>`<button data-ks="filter" data-id="${c.id}">${esc(c.name)}</button>`).join('')}</div>
          <small id="ks-results" aria-live="polite"></small>
        </div>
        <div id="ks-collection"></div>
        <div id="ks-products"><div id="ks-grid"></div>${retryPhotos}</div>
        <div class="ks-plan-strip"><p id="ks-plan-info"></p>
          <button class="ks-dark" data-ks="plan">${icon('theme')}<span id="ks-selected"></span>${icon('next')}</button>
        </div>
        <p class="ks-note">Sample products and prices. QR artwork is illustrative. Website prices include GST. Accessory prices exclude GST. Delivery ${price(delivery.flatRupees)} · Free from ${price(delivery.freeFromRupees)} in accessories.</p>
        <div id="ks-status" class="ks-sr" role="status"></div>
      </div>`;
    $('#ks-sort').value = sort;
    $('#ks-sort').onchange = e => {sort = e.target.value;grid()};
    if (catalogReady) {
      grid();
      if (!items.length) $('#ks-grid').innerHTML='<p>No accessories available right now.</p>';
    } else {
      $('#ks-grid').innerHTML='<p role="status">Loading products…</p>';
      shop.querySelectorAll('[data-ks]:not([data-ks="back"]),select').forEach(el=>el.disabled=true);
    }
  }

  function openPanel(title, html, view) {
    if (!dialog.open) origin = document.activeElement;
    dialog.dataset.view = view;
    dialog.innerHTML = `<div class="ks-top"><h2 id="ks-title">${esc(title)}</h2>
      <button class="ks-close" data-ks="close" aria-label="Close">${icon('close')}</button></div>${html}`;
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    dialog.querySelector('.ks-close').focus({preventScroll:true});
  }
  dialog.addEventListener('close',()=>{
    if (origin?.isConnected) origin.focus({preventScroll:true});
    dialog.replaceChildren();
  });
  function details(p) {
    const photos=[p.image,...p.gallery];
    const clips=p.youtube;
    const total=photos.length+clips.length;
    openPanel(p.name,`<div class="ks-media"></div>
      ${total>1?`<div class="ks-thumbs" role="group" aria-label="Product photos and videos">
        ${photos.map((src,i)=>`<button aria-label="View photo ${i+1}"><img src="${esc(src)}" alt=""></button>`).join('')}
        ${clips.map((id,i)=>`<button aria-label="Play YouTube video ${i+1}"><b aria-hidden="true"></b> Video${clips.length>1?' '+(i+1):''}</button>`).join('')}
      </div>`:''}
      <div class="ks-line"><b>${esc(p.finish)}</b><strong>${price(p.price)}</strong></div>
      <p>${esc(p.detail)}</p><small>Sample design and price · Website plan sold separately</small>
      <div class="ks-actions"><div data-ks-qty="${p.id}">${stepper(p)}</div>
      <button data-ks="cart" class="ks-dark">${bag} View cart</button></div>`,'product');
    const media=dialog.querySelector('.ks-media');
    const thumbnails=[...dialog.querySelectorAll('.ks-thumbs button')];
    let current=0, start;
    function show(i){
      current=i;
      const id=clips[i-photos.length];
      media.innerHTML=id
        ? `<iframe title="${esc(p.name)} · YouTube" src="https://www.youtube-nocookie.com/embed/${id}?autoplay=1&amp;playsinline=1" allow="autoplay; encrypted-media; picture-in-picture" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
           <a href="https://youtu.be/${id}" target="_blank" rel="noopener noreferrer">Watch on YouTube ↗</a>`
        : `<img class="ks-large" src="${esc(photos[i])}" alt="${esc(p.name)} · Photo ${i+1} of ${photos.length}">`;
      thumbnails.forEach((button,j)=>button.setAttribute('aria-pressed',String(i===j)));
    }
    thumbnails.forEach((button,i)=>button.onclick=()=>show(i));
    if(photos.length>1){
      media.ontouchstart=e=>{start=e.touches.length===1?e.touches[0]:null};
      media.ontouchend=e=>{
        if(!start||current>=photos.length)return;
        const dx=e.changedTouches[0].clientX-start.clientX,dy=e.changedTouches[0].clientY-start.clientY;
        start=null;
        if(Math.abs(dx)>45&&Math.abs(dx)>Math.abs(dy)*1.5){
          const next=(current+(dx<0?1:-1)+photos.length)%photos.length;
          show(next);
          thumbnails[next].scrollIntoView({block:'nearest',inline:'nearest'});
        }
      };
    }
    show(0);
  }

  function plan(fromCart) {
    const first = theme(viewed) || theme(kind==='business'?'t001':'t007') || catalogue.cards[0];
    const choice = website || {id:first.id,plan:first.type==='business'?'business':'connect'};
    const options = catalogue.cards.map(c=>`<option value="${esc(c.id)}" ${c.id===choice.id?'selected':''}>${esc(c.title[0])} · ${esc(c.name[0])}</option>`);
    openPanel(website?'Edit website':'Add a website',`
      <div class="ks-website"><img id="ks-sample" alt=""><label>VCard design<select id="ks-theme">${options.join('')}</select></label></div>
      <div class="ks-options"><label>Plan<select id="ks-plan">
        <option value="connect">Connect</option><option value="showcase">Showcase</option><option value="business">Business</option>
      </select></label><label>Duration<select id="ks-term" disabled>
      </select></label></div>
      <p id="ks-description"></p>
      <div class="ks-line"><b>Website · GST included</b><strong id="ks-amount" aria-live="polite"></strong></div>
      <button class="ks-dark ks-wide" data-ks="save">${website?'Update website':'Add website to cart'} ${icon('next')}</button>`,'plan');
    $('#ks-plan').value=choice.plan;
    function refresh() {
      const term=launch.plans[$('#ks-plan').value].years;
      $('#ks-term').replaceChildren(new Option(years(term),term));
      const pick = selection();
      $('#ks-sample').src=theme(pick.id).preview;
      $('#ks-amount').textContent=price(planPrice(pick));
      $('#ks-description').textContent=launch.plans[pick.plan].copy;
    }
    for (const el of dialog.querySelectorAll('select')) el.onchange = refresh;
    refresh();
    dialog.querySelector('[data-ks="save"]').onclick=()=>{
      website=selection();
      update();
      if (fromCart) cart(); else dialog.close();
    };
  }
  function selection() {
    return {id:$('#ks-theme').value,plan:$('#ks-plan').value,years:Number($('#ks-term').value)};
  }

  function cart() {
    editing='';
    shop.querySelector('.ks-editing')?.remove();
    if (!website && !list.size) {
      openPanel('Your cart',`<div class="ks-empty">${bag}<h3>Your cart is empty</h3>
          <p>Choose a QR accessory or start with a VCard website.</p></div>
          <div class="ks-actions"><button data-ks="plan">Add website</button>
          <button class="ks-dark" data-ks="close">Browse shop</button></div>`,'cart');
      return;
    }
    let total = 0, lines = '';
    if (website) {
      const design = theme(website.id);
      total += planPrice(website);
      lines += `<div class="ks-item">
        <img alt="" src="${design.preview}"><div><b>${esc(design.title[0])}</b>
        <p>${cap(website.plan)} · ${years(website.years)}</p>
        <button class="ks-text" data-ks="plan">Edit</button>
        <button class="ks-text" data-ks="remove-plan">Remove</button></div><b>${price(total)}</b></div>`;
    }
    for (const [id,n] of list) {
      const p = find(id);
      total += p.price*n;
      lines += `<div class="ks-item">
        ${p.design ? thumbnail(p.design,p.category) : `<img alt="" src="${esc(p.image)}">`}
        <div><b>${esc(p.name)}</b>
        ${p.design?`<button class="ks-text" data-ks="change" data-id="${id}">Change design</button>`:''}
        <p>${price(p.price)} × ${n}</p>
        ${stepper(p)}</div><div><b>${price(p.price*n)}</b>
        <button class="ks-text" data-ks="remove" data-id="${id}" aria-label="Remove ${esc(p.name)}">Remove</button></div></div>`;
    }
    openPanel('Your cart',lines+retryPhotos+(!website ? `<button class="ks-text" data-ks="plan">${icon('plus')} Add a website</button>`:'')+`
      ${estimate(total)}${notice}
      <button class="ks-dark ks-wide" data-ks="review">Continue to checkout ${icon('next')}</button>
      <button class="ks-text" data-ks="close">Continue shopping</button>`,'cart');
    loadPhotos(dialog);
  }

  const checkoutErrors = {
    ORDER_SIZE:'This order has too many separate lines. Please split it into smaller orders.',
    DESIGN:'Choose an available design for your product.',
    CART:'Check your items and quantities, then try again.', PIN:'Enter a six-digit Indian PIN code.',
    ADDRESS:'Complete the delivery address.', REVIEW:'The price changed. Review the new total before requesting a code.',
    LOGIN:'Sign in to view your orders.', NOT_FOUND:'That card or order is no longer available.',
    THEME:'Select an available website design.', INVALID_INPUT:'Check the details and try again.'
  };
  const describe = key => checkoutErrors[key] || errors[key] || 'Could not reach the shop. Check Orders before retrying.';
  const pair = (title, value) => `<div class="ks-pair"><span>${esc(title)}</span><b>${esc(value)}</b></div>`;
  const notice = '<div class="ks-error" role="alert" hidden></div>';
  let working = false;
  let orderPage = 0;
  const contents = () => ({website,items:Object.fromEntries(list)});
  const noCharge = '<p class="ks-dev">DEV preview · No money will be collected and no parcel will be sent.</p>';
  function totals(q, lines=false) {
    const fee = q.delivery || 0;
    const rows = lines ? (q.items || []).map(p=>pair(p.name+' × '+p.count,money(p.amount))).join('')
      + (q.term ? pair((theme(q.theme)?.title[0] || 'VCard')+' · '+cap(q.plan)+' · '+years(q.years),money(q.term)) : '')
      + (q.extra ? pair('Custom link · '+q.slug,money(q.extra)) : '') : '';
    return `<div class="ks-summary">
      ${rows}
      ${pair('Subtotal',money(q.subtotal ?? q.term+q.extra))}
      ${q.goods?pair('Delivery',fee?money(fee):'Free'):''}
      ${pair('GST ('+q.tax_bps/100+'%)',money(q.tax))}
      <div class="ks-line"><b>Total</b><strong aria-live="polite">${money(q.total)}</strong></div>
    </div>`;
  }
  function estimate(total) {
    const goods = total - (website?planPrice(website):0);
    const fee = goods && goods < delivery.freeFromRupees ? delivery.flatRupees : 0;
    const subtotal = goods*100 + (website?Math.round(planPrice(website)*1000000/(10000+me.prices)):0);
    const tax = total*100-subtotal+Math.round((goods*100+fee*100)*me.prices/10000);
    return totals({subtotal,goods,delivery:fee*100,tax,tax_bps:me.prices,total:subtotal+fee*100+tax})
      + (fee?`<p class="ks-hint">Add ${price(delivery.freeFromRupees-goods)} in accessories for free delivery.</p>`:'');
  }
  const cardOptions = () => me.cards.map(c=>`<option value="${esc(c.code)}">${esc(c.data.name||'VCard')} · ${esc(c.code)}</option>`).join('');
  function addressFields() {
    return `<fieldset><legend>Delivery address</legend>
      <label>Recipient name<input name="name" required minlength="2" maxlength="80" autocomplete="name"></label>
      <label>Flat, street and area<input name="street" required minlength="5" maxlength="200" autocomplete="street-address"></label>
      <div class="ks-split"><label>City<input name="city" required minlength="2" maxlength="64" autocomplete="address-level2"></label>
      <label>PIN code<input name="pin" required inputmode="numeric" pattern="[1-9][0-9]{5}" maxlength="6" autocomplete="postal-code"></label></div>
      <label>State / Union territory<input name="state" required minlength="2" maxlength="64" autocomplete="address-level1"></label>
      <small>India only · Delivery uses your account mobile number.</small></fieldset>`;
  }
  async function reviewOrder() {
    const data = contents();
    const review = await api('shop-quote',data);
    const q = review.quote;
    const link = !q.term && me.cards.length ? `<label>VCard for the QR code<select name="link">
      <option value="">Link later in Orders</option>${cardOptions()}</select></label>` : '';
    openPanel('Checkout',`<form class="ks-checkout">
      <div class="ks-fields">
      ${me.logged?'':`<label>Mobile number · India (+91)<input name="mobile" inputmode="tel" maxlength="10" pattern="[6-9][0-9]{9}" autocomplete="tel-national" required></label>`}
      ${q.goods?addressFields():''}${link}
      ${!q.term && !link?'<small>You can link a VCard to your accessories in Orders.</small>':''}
      ${q.term && q.goods?'<small>Your accessories will link to the new VCard.</small>':''}
      </div><div class="ks-review-col"><h3>Order summary</h3><div id="ks-review">${totals(q,true)}</div>
      ${noCharge}${notice}
      <button class="ks-dark ks-wide" type="submit">Request Admin OTP ${icon('next')}</button>
      <button type="button" data-ks="cart" class="ks-text">Back to cart</button></div>
    </form>`,'review');
    const form = dialog.querySelector('form');
    form.onsubmit = e=>{
      e.preventDefault();
      transact(async()=>{
        const {mobile,link,...address} = Object.fromEntries(new FormData(form));
        let auth;
        try {
          auth = await api('begin',{purpose:'shop',...data,review:review.review,mobile,link,address});
        } catch (err) {
          if (err.message==='REVIEW') {
            Object.assign(review,await api('shop-quote',data));
            $('#ks-review').innerHTML=totals(review.quote,true);
          }
          throw err;
        }
        confirmOrder(auth, q.goods ? address : null);
      });
    };
  }
  function confirmOrder(auth, address) {
    openPanel('Confirm order',`<p>Match <b>${esc(auth.device)}</b> in KALLAH Admin. Enter the four-digit OTP by
      ${new Date(auth.ends*1000).toLocaleTimeString('en-IN',{hour:'2-digit',minute:'2-digit'})}.</p>
      ${address?pair('Deliver to',address.city+' · '+address.pin):''}
      ${totals(auth.quote,true)}${noCharge}
      <form class="ks-checkout"><label>Admin OTP<input name="otp" inputmode="numeric" autocomplete="one-time-code" required maxlength="4" pattern="[0-9]{4}"></label>
      ${notice}<button type="submit" class="ks-dark ks-wide">Confirm DEV payment · ${money(auth.quote.total)}</button>
      <button type="button" class="ks-text" data-ks="cart">Back to cart</button></form>`,'confirm');
    const form = dialog.querySelector('form');
    form.onsubmit=e=>{
      e.preventDefault();
      transact(async()=>{
        const result=await api('verify',{ticket:auth.ticket,otp:form.elements.otp.value});
        // Clear only once the server has committed the order. A refresh failure
        // must never present the same basket as still awaiting payment.
        list.clear();website=null;update();
        if (!shop.hidden) grid();
        const q=auth.quote;
        if (!dialog.open || !shopHash()) {location.reload();return}
        openPanel('Order confirmed',`<div class="ks-success">${icon('check')}<b>DEV order · ${esc(result.receipt.slice(0,10).toUpperCase())}</b></div>
          ${q.term?'<p>Your VCard is ready to edit. Your term starts when you first publish.</p>':''}
          ${result.code?pair('VCard',result.code.slice(0,3)+'-'+result.code.slice(3)):'<p>You can connect a VCard later from Orders.</p>'}
          ${totals(q,true)}<p class="ks-dev">No charge or shipment was made.</p>
          <div class="ks-actions"><button data-ks="orders">View orders</button>
          <button data-ks="cards" class="ks-dark">My cards ${icon('next')}</button></div>`,'success');
        try {
          me=await api('me');
          dashboard();
          storefront();
          update();
        } catch {location.reload()}
      });
    };
  }
  async function orders(page=0) {
    const result=await api('shop-orders',{page});
    orderPage=page;
    openPanel('Orders',`<div class="ks-orders">${result.orders.map(r=>{
      const q=r.quote, parcel=r.shipment;
      const tracking = parcel ? '<div class="ks-summary">' +
          pair('Order status',parcel.state==='new'?'Order received':cap(parcel.state)) +
          (parcel.shipped ? pair('Dispatched',day(parcel.shipped)) : '') +
          (parcel.courier ? pair('Courier',parcel.courier) + pair('Tracking ID',parcel.tracking) : '') +
          (parcel.state==='delivered' ? pair('Delivered',day(parcel.updated)) : '') + '</div>' : '';
      const binding=r.code ? pair('Linked VCard',r.code) : me.cards.length
        ? `<form class="ks-bind" data-receipt="${esc(r.receipt)}">
            <label>Link accessories to a VCard<select name="code" required><option value="">Choose card</option>${cardOptions()}</select></label>
            <small>Check the card ID. This link can be set once.</small><button>Link card</button></form>`
        : '<p>Once you have a VCard, link it here.</p>';
      return `<details><summary>
        <span><b>${esc(q.items?.length ? q.term?'VCard + accessories':'QR accessories' : q.term?'VCard website':'Custom link')}</b>
        <small>${day(r.approved)} · ${esc(r.receipt.slice(0,10).toUpperCase())}</small></span><b>${money(q.total)}</b>
        </summary>${tracking}${totals(q,true)}${binding}</details>`;
    }).join('')||'<p>No orders yet. Confirm a purchase to see it here.</p>'}</div>
      ${notice}<div class="ks-pages">${page?'<button data-ks="earlier">Previous</button>':''}${result.more?'<button data-ks="later">Next</button>':''}</div>
      <p class="ks-dev">DEV confirmations only · No charges or shipments.</p>`,'orders');
    for (const form of dialog.querySelectorAll('.ks-bind')) form.onsubmit=e=>{
      e.preventDefault();
      transact(async()=>{
        const result=await api('shop-link',{receipt:form.dataset.receipt,code:form.elements.code.value});
        form.outerHTML=pair('Linked VCard',result.code);
      });
    };
  }
  async function transact(job) {
    if (working) return;
    working=true;
    const panel=dialog.open ? dialog : shop;
    const error=panel.querySelector('.ks-error');
    if (error) error.hidden=true;
    const buttons=panel.querySelectorAll('button:enabled');
    for (const button of buttons) button.disabled=true;
    panel.setAttribute('aria-busy','true');
    try {await job()}
    catch (e) {
      const alert=dialog.open ? dialog.querySelector('.ks-error') : shop.querySelector('.ks-error');
      if (alert) {
        alert.textContent=describe(e.message);
        alert.hidden=false;
        alert.scrollIntoView({block:'nearest'});
      } else tell(describe(e.message));
    } finally {
      working=false;
      panel.removeAttribute('aria-busy');
      for (const button of buttons) button.disabled=false;
    }
  }
  dialog.addEventListener('cancel',e=>{if (working) e.preventDefault()});

  function quantity(button, action, p) {
    const n = (list.get(p.id)||0)+(action==='plus'?1:-1);
    if (action==='remove' || n<=0) list.delete(p.id); else list.set(p.id,Math.min(99,n));
    update();
    const inDialog = dialog.contains(button);
    const scope = inDialog ? dialog : shop;
    const scroll = dialog.scrollTop;
    for (const el of document.querySelectorAll(`[data-ks-qty="${p.id}"]`)) el.innerHTML = stepper(p);
    if (inDialog && dialog.dataset.view==='cart') {
      cart();
      dialog.scrollTop=scroll;
    }
    const focus = scope.querySelector(`[data-ks="${action}"][data-id="${p.id}"]:enabled`)
               || scope.querySelector(`[data-id="${p.id}"][data-ks="plus"],[data-id="${p.id}"][data-ks="minus"]`);
    focus?.focus({preventScroll:true});
  }
  function handleShop(e) {
    const b=e.target.closest('[data-ks]');
    if (!b || b.disabled || working) return;
    const {ks,id} = b.dataset;
    switch (ks) {
      case 'retry': refreshCatalog();break;
      case 'review': transact(reviewOrder);break;
      case 'orders': transact(()=>orders());break;
      case 'earlier': transact(()=>orders(orderPage-1));break;
      case 'later': transact(()=>orders(orderPage+1));break;
      case 'cards':
      case 'back':
        history.replaceState(null,'',location.pathname+location.search);
        mount();
        break;
      case 'close': dialog.close();break;
      case 'filter':
        if (routes.has(id)) browseDesigns(id);
        else {
          editing='';
          history.replaceState(null,'','#shop');
          group=id;grid();
        }
        break;
      case 'choose': browseDesigns(id);break;
      case 'change': browseDesigns(find(id).category,id);break;
      case 'cancel-change': editing='';showGallery();cart();break;
      case 'light':
        lighting=id;renderPage();
        if (dialog.open) paintDetail();
        break;
      case 'turn': page+=Number(id);renderPage();galleryTop();break;
      case 'clear': category='';query='';page=0;showGallery();break;
      case 'preview': showDesign(id);break;
      case 'pick': pickDesign();break;
      case 'reload-photo': loadPhotos(dialog.open?dialog:$('#ks-'+(group==='all'?'products':'collection')));break;
      case 'details': details(find(id));break;
      case 'cart': cart();break;
      case 'plan': plan(dialog.open && dialog.dataset.view==='cart');break;
      case 'remove-plan': website=null;update();cart();break;
      case 'remove':
      case 'plus':
      case 'minus': quantity(b,ks,find(id));break;
    }
  }
  shop.addEventListener('click',handleShop);
  dialog.addEventListener('click',handleShop);
  document.addEventListener('click',e=>{
    const command=e.target.closest('[data-go]')?.dataset.go;
    if (command?.startsWith('look:') && !themeFor) viewed=command.slice(5);
    if (command==='logout') {
      list.clear();website=null;viewed='';
      try {sessionStorage.removeItem(storageKey)} catch {}
    }
  },true);

  // Mount outside #stage. Theme previews, the editor and public cards own their DOM.
  const compact = matchMedia('(max-width: 540px)');
  // The featured row reuses the same mockups and opens the exact priced SKU.
  let shopPick=null, mountedWindow=null, disconnectWindow=()=>{};
  function openPick() {
    const pick=shopPick;
    if(!pick||!catalogReady||shop.hidden)return;
    shopPick=null;
    if(pick.design&&group===pick.category&&collection(group)&&designs.has(pick.design))showDesign(pick.design);
    else if(!pick.design&&find(pick.id))details(find(pick.id));
    else tell('That item is no longer listed. Please choose another.');
  }
  async function featureWindow(root) {
    const track=root.querySelector('.store-track'), auto=root.querySelector('[data-auto]');
    const reduce=matchMedia('(prefers-reduced-motion: reduce)');
    let playing=!reduce.matches, inView=false, clock;
    const sync=()=>{
      clearInterval(clock);
      auto.textContent=playing?'Ⅱ':'▶';
      auto.setAttribute('aria-label',playing?'Pause rotation':'Play rotation');
      if(!document.hidden&&shop.hidden&&playing&&inView&&track.scrollWidth>track.clientWidth+1)
        clock=setInterval(()=>{
          if(!root.isConnected||!shop.hidden||root.matches(':hover')||root.querySelector('.store-track:focus-within'))return;
          move(1)
        },4700)
    };
    function move(direction){
      const amount=track.children[1]?.offsetLeft-track.children[0]?.offsetLeft;
      if(!amount)return;
      const end=track.scrollWidth-track.clientWidth;
      const left=direction>0&&track.scrollLeft>=end-3?0:
        direction<0&&track.scrollLeft<3?end:track.scrollLeft+direction*amount;
      track.scrollTo({left,behavior:reduce.matches?'instant':'smooth'})
    }
    const pause=()=>{playing=false;sync()};
    auto.onclick=()=>{playing=!playing;sync()};
    for(const b of root.querySelectorAll('[data-slide]'))b.onclick=()=>{pause();move(Number(b.dataset.slide))};
    for(const e of ['pointerdown','wheel','keydown'])track.addEventListener(e,pause,{passive:true});
    const observer=window.IntersectionObserver?new IntersectionObserver(entries=>{
      inView=entries.some(e=>e.isIntersecting);sync()
    }):null;
    observer?.observe(root);if(!observer)inView=true;
    addEventListener('resize',sync);document.addEventListener('visibilitychange',sync);
    reduce.addEventListener?.('change',pause);
    disconnectWindow=()=>{
      observer?.disconnect();clearInterval(clock);
      removeEventListener('resize',sync);document.removeEventListener('visibilitychange',sync);
      reduce.removeEventListener?.('change',pause)
    };
    try{
      const {items:promos}=await api('shop-window');
      if(!root.isConnected)return;
      if(!promos.length){root.hidden=true;return}
      track.replaceChildren();
      for(const p of promos){
        const card=document.createElement('button');
        card.type='button';card.className='store-tile';
        const src=p.image||defaults.get(p.id);
        const photo=p.design?thumbnail({id:p.design,name:p.title},p.category):
           '<img src="'+esc(src)+'" alt="" loading="lazy">';
        card.innerHTML=photo+'<span class="store-text"><small>'+(p.trending?'Trending · ':'')+esc(p.name)+'</small>'+
          (p.design?'<b>'+esc(p.title)+'</b>':'')+'<strong>'+price(p.price)+'</strong></span>'+icon('arrow');
        card.onclick=()=>{pause();shopPick=p;location.hash=routes.get(p.category)||'#shop'};
        track.append(card)
      }
      loadPhotos(track);sync()
    }catch{
      if(!root.isConnected)return;
      root.querySelectorAll('[data-slide],[data-auto]').forEach(b=>b.hidden=true);
      track.innerHTML='<a href="#shop">Browse available QR accessories →</a>'
    }
  }
  function syncWindow(){
    const next=$('.k-store');
    if(next===mountedWindow)return;
    disconnectWindow();mountedWindow=next;
    if(next)featureWindow(next)
  }

  function mount() {
    syncWindow();
    const nav = topbar.querySelector('nav.bar');
    const available = nav && (currentScreen==='dashboard' || (currentScreen==='gallery' && !themeFor));

    if (available && !$('#ks-entry')) {
      const entry=document.createElement('button');
      entry.id='ks-entry';
      entry.setAttribute('aria-label','QR shop');
      entry.title='QR shop';
      entry.innerHTML=bag+'<span>Shop<span class="ks-extra"> QR accessories</span></span><b data-ks-count hidden></b><span class="ks-extra">'+icon('next')+'</span>';
      entry.onclick=()=>{location.hash='shop'};
      nav.querySelector('.row').before(entry);
    }
    const open = !!available && shopHash();
    if (open && shop.hidden) {
      editing='';
      group=pathGroup()||'all';
      savedScroll=scrollY;
      catalogReady=false;
      storefront();
      shop.hidden=false;
      refreshCatalog();
      document.body.classList.add('ks-shopping');
      window.scrollTo(0,0);
      shop.querySelector('.ks-back').focus({preventScroll:true});
    } else if (open && catalogReady && (collection(pathGroup())?.category || '') !== (routes.has(group)?group:'')) {
      if (dialog.open) dialog.close();
      editing='';
      group=collection(pathGroup())?.category||'all';
      grid();
    } else if (!open && !shop.hidden) {
      if (dialog.open) dialog.close();
      catalogRequest++;shopPick=null;
      shop.hidden=true;
      shop.replaceChildren();
      document.body.classList.remove('ks-shopping');
      window.scrollTo(0,savedScroll);
      $('#ks-entry')?.focus({preventScroll:true});
    }
    if (ready && available) update();
  }
  compact.addEventListener('change',()=>{$('#ks-entry')?.remove();mount()});
  new MutationObserver(mount).observe(topbar,{childList:true});
  addEventListener('hashchange',mount);
  mount();
})();

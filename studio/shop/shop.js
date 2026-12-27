// Optional Studio section. No account, activation or checkout requests.
;(() => {
  'use strict';
  if (launch.screen !== 'home') return;
  const {categories, items, plans, cover} = JSON.parse($('#ks-data').textContent);
  const find = id => items.find(p => p.id === id);
  const storageKey = 'kallah-shop-v1';
  const bag = '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M4 7h16l1 14H3L4 7ZM8 10V6a4 4 0 0 1 8 0v4"/></svg>';
  const price = n => money(n * 100);
  const planPrice = p => plans[p.plan][p.years];
  const years = n => n === 1 ? '1 year' : '3 years';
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
      for (const p of items) {
        const n = data.items?.[p.id];
        if (Number.isInteger(n) && n > 0 && n <= 99) list.set(p.id,n);
      }
      const w = data.website;
      if (w && [1,3].includes(w.years) && ['business','individual'].includes(w.plan) && theme(w.id))
        website = {id:w.id, years:w.years, plan:w.plan};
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
      <button aria-label="Increase ${esc(p.name)}" data-ks="plus" data-id="${p.id}" ${n>=99?'disabled':''}>+</button>
    </div>`;
  }
  function grid() {
    const products = items.filter(p => group === 'all' || p.category === group);
    if (sort !== 'featured') products.sort((a,b) => (a.price-b.price)*(sort==='asc'?1:-1));
    $('#ks-grid').innerHTML = products.map(p => `
      <article class="ks-card">
        <button class="ks-photo" data-ks="details" data-id="${p.id}" aria-label="View ${esc(p.name)}">
          <img width="508" height="508" loading="lazy" alt="${esc(p.name)}" src="${p.image}">
          <span>${icon('arrow')}</span>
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
  }
  function storefront() {
    const filters = [{id:'all',name:'All'},...categories];
    shop.innerHTML = `
      <div class="ks-head"><div class="ks-wrap">
        <button class="ks-back" data-ks="back" aria-label="Back to ${currentScreen==='dashboard'?'my cards':'designs'}">${icon('back')}<span>${currentScreen==='dashboard'?'My cards':'Designs'}</span></button>
        <div class="ks-wordmark">KALLAH <span>Shop</span></div>
        <button class="ks-bag" data-ks="cart">${bag} Cart <b data-ks-count hidden></b></button>
      </div></div>
      <div class="ks-wrap">
        <div class="ks-hero">
          <img alt="" src="${cover}">
          <div><h1>Take your VCard<br>with you.</h1>
          <p id="ks-plan-info"></p>
          <button class="ks-dark" data-ks="plan">${icon('theme')}<span id="ks-selected"></span>${icon('next')}</button></div>
        </div>
        <div class="ks-heading"><h2>QR accessories</h2>
          <label><span class="ks-sr">Sort products</span>
          <select id="ks-sort"><option value="featured">Featured</option><option value="asc">Price low to high</option><option value="desc">Price high to low</option></select></label>
        </div>
        <div class="ks-filter">
          <div role="group" aria-label="Product categories">${filters.map(c=>`<button data-ks="filter" data-id="${c.id}">${esc(c.name)}</button>`).join('')}</div>
          <small id="ks-results" aria-live="polite"></small>
        </div>
        <div id="ks-grid"></div>
        <p class="ks-note">Sample products and prices. QR artwork is illustrative. GST and delivery are excluded.</p>
        <div id="ks-status" class="ks-sr" role="status"></div>
      </div>`;
    $('#ks-sort').value = sort;
    $('#ks-sort').onchange = e => {sort = e.target.value;grid()};
    grid();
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
    openPanel(p.name,`<img class="ks-large" alt="${esc(p.finish)}" src="${p.image}">
      <div class="ks-line"><b>${esc(p.finish)}</b><strong>${price(p.price)}</strong></div>
      <p>${esc(p.detail)}</p><small>Sample design and price · Website plan sold separately</small>
      <div class="ks-actions"><div data-ks-qty="${p.id}">${stepper(p)}</div>
      <button data-ks="cart" class="ks-dark">${bag} View cart</button></div>`,'product');
  }

  function plan(fromCart) {
    const first = theme(viewed) || theme(kind==='business'?'t001':'t007') || catalogue.cards[0];
    const choice = website || {id:first.id,plan:first.type,years:1};
    const options = catalogue.cards.map(c=>`<option value="${esc(c.id)}" ${c.id===choice.id?'selected':''}>${esc(c.title[0])} · ${esc(c.name[0])}</option>`);
    openPanel(website?'Edit website':'Add a website',`
      <div class="ks-website"><img id="ks-sample" alt=""><label>VCard design<select id="ks-theme">${options.join('')}</select></label></div>
      <div class="ks-options"><label>Plan<select id="ks-plan">
        <option value="individual">Individual</option><option value="business">Business</option>
      </select></label><label>Duration<select id="ks-term">
        <option value="1">1 year</option><option value="3">3 years</option>
      </select></label></div>
      <p id="ks-description"></p>
      <div class="ks-line"><b>Website subtotal</b><strong id="ks-amount" aria-live="polite"></strong></div>
      <button class="ks-dark ks-wide" data-ks="save">${website?'Update website':'Add website to cart'} ${icon('next')}</button>`,'plan');
    $('#ks-plan').value=choice.plan;
    $('#ks-term').value=choice.years;
    function refresh() {
      const pick = selection();
      $('#ks-sample').src=theme(pick.id).preview;
      $('#ks-amount').textContent=price(planPrice(pick));
      $('#ks-description').textContent=pick.plan==='business'
        ? 'Includes product search, a cart and quote requests on your VCard.'
        : 'Share contact details, social posts and articles on your VCard.';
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
        <img alt="" src="${p.image}"><div><b>${esc(p.name)}</b>
        <p>${price(p.price)} × ${n}</p>
        ${stepper(p)}</div><div><b>${price(p.price*n)}</b>
        <button class="ks-text" data-ks="remove" data-id="${id}" aria-label="Remove ${esc(p.name)}">Remove</button></div></div>`;
    }
    openPanel('Your cart',lines+(!website ? `<button class="ks-text" data-ks="plan">${icon('plus')} Add a website</button>`:'')+`
      <div class="ks-summary"><div class="ks-line"><b>Subtotal</b><strong aria-live="polite">${price(total)}</strong></div>
      <p>Before GST and delivery. This is a preview with sample prices. No order or payment will be processed.</p></div>
      <button class="ks-dark ks-wide" data-ks="close">Continue shopping</button>`,'cart');
  }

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
    if (!b || b.disabled) return;
    const {ks,id} = b.dataset;
    switch (ks) {
      case 'back':
        history.replaceState(null,'',location.pathname+location.search);
        mount();
        break;
      case 'close': dialog.close();break;
      case 'filter': group=id;grid();break;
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
  function mount() {
    const nav = topbar.querySelector('nav.bar');
    const available = nav && (currentScreen==='dashboard' || (currentScreen==='gallery' && !themeFor));
    if (available && !ready) {restore();ready=true}
    if (available && !$('#ks-entry')) {
      const entry=document.createElement('button');
      entry.id='ks-entry';
      entry.setAttribute('aria-label','QR shop');
      entry.title='QR shop';
      entry.innerHTML=bag+'<span>Shop<span class="ks-extra"> QR accessories</span></span><b data-ks-count hidden></b><span class="ks-extra">'+icon('next')+'</span>';
      entry.onclick=()=>{location.hash='shop'};
      if (compact.matches) stage.querySelector('.wrap').prepend(entry);
      else nav.querySelector('.row').before(entry);
    }
    const open = !!available && location.hash==='#shop';
    if (open && shop.hidden) {
      savedScroll=scrollY;
      storefront();
      shop.hidden=false;
      document.body.classList.add('ks-shopping');
      window.scrollTo(0,0);
      shop.querySelector('.ks-back').focus({preventScroll:true});
    } else if (!open && !shop.hidden) {
      if (dialog.open) dialog.close();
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

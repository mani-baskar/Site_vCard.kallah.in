// Shared visitor experience. Keep a single live player and the original post DOM.
let feedMode='', feedIndex=0;
function viewPicker(section,grid,more,matches,extend){
  const phone=matchMedia('(max-width: 720px)');
  const line=el('div','view-line'),switcher=el('div','view-picker'),counter=el('span','view-count');
  const prev=button('','view-step',()=>move(-1),'prev'),next=button('','view-step',()=>move(1),'next');
  prev.ariaLabel=tr('Previous','முந்தையது');next.ariaLabel=tr('Next','அடுத்தது');
  const slides=button(tr('Swipe','ஒன்றாக'),'view-choice',()=>select('swipe'),'next');
  const cells=button(tr('Grid','கட்டம்'),'view-choice',()=>select('grid'),'grid');
  switcher.append(slides,cells);
  const nav=el('div','view-nav');nav.append(prev,counter,next);line.append(switcher,nav);
  section.insertBefore(line,grid);
  function index(){
    // Snap positions are uniform. Only two tiles are needed, even in a long feed.
    const a=grid.children[0],b=grid.children[1];
    if(!b)return 0;
    const step=Math.abs(b.offsetLeft-a.offsetLeft);
    return Math.min(grid.childElementCount-1,Math.round(Math.abs(grid.scrollLeft)/(step||1)))
  }
  function sync(){
    if(!grid.isConnected||!grid.classList.contains('swipe-view'))return;
    const current=index(),count=(current+1)+' / '+matches.length;
    if(current===feedIndex&&counter.textContent===count)return;
    feedIndex=current;
    if(feedIndex+2>=grid.childElementCount&&!more.hidden)extend();
    counter.textContent=count;
    prev.disabled=!feedIndex;next.disabled=feedIndex+1>=matches.length;
    scheduleLoops()
  }
  function move(delta){
    const n=index()+delta;
    if(n>=grid.childElementCount&&!more.hidden)more.click();
    grid.children[n]?.scrollIntoView({inline:'start',block:'nearest',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'})
  }
  function select(mode){
    if(mode)feedMode=mode;
    const swipe=(feedMode|| (phone.matches?'swipe':'grid'))==='swipe';
    const anchor=grid.classList.contains('swipe-view')?index():0;
    grid.classList.toggle('swipe-view',swipe);
    pressed(slides,swipe);pressed(cells,!swipe);nav.hidden=!swipe;
    requestAnimationFrame(()=>{
      if(!grid.isConnected)return;
      if(!swipe){grid.scrollLeft=0;layoutMosaic(grid)}
      if(mode&&anchor)grid.children[anchor]?.scrollIntoView({inline:'start',block:'nearest'});
      sync();scheduleLoops()
    })
  }
  let queued=0;
  grid.addEventListener('scroll',()=>{
    if(!queued)queued=requestAnimationFrame(()=>{queued=0;sync()})
  },{passive:true});
  grid.onkeydown=e=>{
    if(grid.classList.contains('swipe-view')&&['ArrowRight','ArrowLeft'].includes(e.key)){
      e.preventDefault();move((e.key==='ArrowRight')!==(document.dir==='rtl')?1:-1)
    }
  };
  grid.tabIndex=0;
  grid.setAttribute('aria-label',inventory().length?tr('Collection','தொகுப்பு'):tr('Social posts','சமூகப் பதிவுகள்'));
  select();
  const watch=()=>{if(!grid.isConnected)phone.removeEventListener('change',watch);else if(!feedMode)select()};
  phone.addEventListener('change',watch);
  grid.releasePicker=()=>{phone.removeEventListener('change',watch);cancelAnimationFrame(queued)};
}
const priceTag=n=>'₹'+Number(n).toLocaleString('en-IN',{maximumFractionDigits:2});
const goods=new Map();
// Keep selected catalogue quantities in the current tab. Never store contact details or notes.
const basketKey='kc-cart/'+source.card_id;
function rememberGoods(){
  if(!business()||!isPublished())return;
  const picks=[...cart].filter(([id])=>goods.has(id)).map(([id,n])=>[id,n,goods.get(id).title]);
  try{sessionStorage.setItem(basketKey,JSON.stringify(picks))}catch{}
}
let restoredGoods=false;
function restoreGoods(){
  if(restoredGoods||!business()||!isPublished())return;
  restoredGoods=true;
  try{
    for(const [id,n,title] of JSON.parse(sessionStorage.getItem(basketKey)||'[]')){
      if(goods.has(id)&&goods.get(id).title===title&&Number.isInteger(n)&&n>0&&n<=99)cart.set(id,n)
    }
  }catch{}
}
function inventory(){
  return plan==='connect'||common.hidden?.includes('products')?[]:common.products||[]
}
function prepareGoods(){
  const list=inventory();
  goods.clear();
  for(const p of list){
    if(p.badge==='Sold out')continue;
    (p.variants.length?p.variants:[null]).forEach((v,i)=>{
      const id='sku:'+p.sku+':'+i;
      goods.set(id,{id,sku:p.sku,title:p.name+(v?' · '+v.name:''),price:v?.price||p.price})
    })
  }
  restoreGoods();
}
function combinedGroups(rows){
  const list=inventory();
  if(!list.length)return rows;
  const groups=rows.map(g=>({...g,manual:[],subcategories:(g.subcategories||[]).map(a=>({...a,item_ids:[...a.item_ids]}))}));
  const key=g=>categoryFold(source.categories.find(c=>c.id===g.id)?.title||g.title);
  const parents=new Map(groups.slice(1).map(g=>[key(g),g]));
  for(const p of list){
    const entry={manual:p,id:'product:'+p.sku,sku:p.sku,title:p.name};
    groups[0].manual.push(entry);
    if(!p.category)continue;
    const label=categoryFold(p.category);
    let row=parents.get(label);
    if(!row){
      row={title:p.category,id:'manual:'+groups.length,manual:[],items:[],subcategories:[]};
      groups.push(row);parents.set(label,row)
    }
    row.manual.push(entry);
    if(!p.subcategory)continue;
    const original=source.categories.find(c=>c.id===row.id)?.subcategories;
    let child=row.subcategories.find((c,i)=>categoryFold(original?.[i]?.title||c.title)===categoryFold(p.subcategory));
    if(!child)row.subcategories.push(child={title:p.subcategory,item_ids:[]});
    child.item_ids.push(entry.id)
  }
  for(const g of groups){
    const merged=[];
    for(let i=0;i<Math.max(g.items.length,g.manual.length);i++){
      if(g.items[i])merged.push(g.items[i]);
      if(g.manual[i])merged.push(g.manual[i])
    }
    g.items=merged
  }
  return groups
}
async function shareCollection(p){
  const address=selectionURL();
  if(!address)return;
  const target=new URL(address);target.searchParams.set('product',p.sku);
  const url=target.href;
  try{
    if(navigator.share)await navigator.share({title:p.name,url});
    else {await navigator.clipboard.writeText(url);announce(tr('Link copied','இணைப்பு நகலெடுக்கப்பட்டது'))}
  }catch(e){if(e.name!=='AbortError')show(tr('Share','பகிர்'),el('p','',url))}
}
const loadProductPhoto=async img=>{
  try{
    const uri='@@BASE@@photo/'+source.card_id+'/'+img.dataset.key;
    const res=await fetch(uri);
    if(res.ok)img.src=(await res.json()).src
  }catch{}
};
const photoWatcher=window.IntersectionObserver?new IntersectionObserver(entries=>{
  for(const entry of entries)if(entry.isIntersecting){photoWatcher.unobserve(entry.target);loadProductPhoto(entry.target)}
},{rootMargin:'240px'}):null;

function productDetail(p){
  const article=el('article','kc-item'),box=el('div','kc-picture'),body=el('div','kc-body');
  article.dataset.sku=p.sku;
  const image=productImage(p);
  if(p.image||image){
    const img=el('img');img.alt=p.name;img.loading='lazy';
    if(p.image){img.dataset.key=p.image;photoWatcher?photoWatcher.observe(img):loadProductPhoto(img)}
    else img.src=image;
    img.onerror=()=>img.remove();img.tabIndex=0;img.setAttribute('role','button');
    img.onclick=()=>{
      if(!img.src)return;
      const full=el('img','kc-full');full.src=img.src;full.alt=p.name;show(p.name,full,el('p','',p.details))
    };
    img.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();img.click()}};
    box.append(img)
  }
  box.prepend(el('span','kc-monogram',p.name.slice(0,1)));
  if(p.badge)box.append(el('b','kc-badge',p.badge));
  const share=button('','kc-share',()=>shareCollection(p),'share');share.ariaLabel=tr('Share','பகிர்')+' '+p.name;
  if(cardURL())box.append(share);
  const code=el('small','', [p.category,p.subcategory,'#'+p.sku].filter(Boolean).join(' / '));
  body.append(code,el('h3','',p.name));
  if(p.details)body.append(el('p','',p.details));
  const choice=el('select');choice.ariaLabel=tr('Options','வகைகள்')+' · '+p.name;
  for(const v of p.variants)choice.append(new Option(v.name+(v.price?' · '+priceTag(v.price):'')));
  if(p.variants.length)body.append(choice);
  const cost=el('div','kc-cost'),buy=el('div','kc-buy');
  body.append(cost,buy);
  function update(){
    const variant=p.variants[choice.selectedIndex],amount=variant?.price||p.price;
    cost.replaceChildren(el('strong','',amount?priceTag(amount):tr('Price on request','விலை கேட்கவும்')));
    if(amount&&+p.mrp>+amount)cost.append(el('s','',priceTag(p.mrp)),el('small','',Math.round(100*(1-amount/p.mrp))+'% '+tr('off','தள்ளுபடி')));
    buy.replaceChildren();
    if(business()&&p.badge!=='Sold out'&&channels().length){
      const item=goods.get('sku:'+p.sku+':'+Math.max(0,choice.selectedIndex));
      const now=button(tr('Get quote','விலை கேட்க'),'kc-quote',()=>{
        if(!cart.has(item.id))changeQty(item,1,'store');
        cartSheet()
      });
      buy.append(stepper(item,'store'),now)
    }
  }
  choice.onchange=update;article.refreshQty=update;update();article.append(box,body);return article
}

function makeGoodTile(entry){
  const p=entry.manual,tile=el('article','tile kc-product');
  tile.dataset.item=entry.id;tile.dataset.sku=p.sku;tile.dataset.shape='tall';tile.entry=entry;
  const open=button('','kc-open',()=>showGood(p));
  const img=el('img');img.alt='';img.loading='lazy';img.onerror=()=>img.remove();
  if(p.image){img.dataset.key=p.image;photoWatcher?photoWatcher.observe(img):loadProductPhoto(img)}
  else if(productImage(p))img.src=productImage(p);
  open.append(el('span','kc-monogram',p.name.slice(0,1)));
  if(p.image||img.src)open.append(img);
  const caption=el('span','kc-caption'),price=p.variants[0]?.price||p.price;
  caption.append(el('strong','',p.name),el('span','',price?priceTag(price):tr('View details','விவரம்')),icon('next'));
  open.append(el('span','kc-sku','#'+p.sku),caption);
  tile.append(open);return tile
}
function productImage(p){
  return source.demo_plans?(art[p.sampleArt]||art.banner):web(p.url)
}
function showGood(p){show(p.name,productDetail(p))}
function placeDetails(){
  if(common.hidden?.includes('map'))return;
  const address=common.address||field('location')||'',link=destination('map_url');
  let query=address;
  if(link&&!source.demo_plans){
    const url=new URL(link);
    if(/(^|\.)google\.(com|co\.in)$/.test(url.hostname)){
      // Prefer the pinned location over a link's viewport centre.
      const pin=/!3d(-?[\d.]+)!4d(-?[\d.]+)/.exec(url.pathname);
      const coords=/@(-?\d+\.\d+,-?\d+\.\d+)/.exec(url.pathname);
      const place=/\/place\/([^/]+)/.exec(url.pathname)?.[1];
      let name='';
      if(place)try{name=decodeURIComponent(place.replaceAll('+',' '))}catch{}
      query=url.searchParams.get('destination')||url.searchParams.get('query')||url.searchParams.get('q')||
        (pin&&pin[1]+','+pin[2])||name||coords?.[1]||address
    }
  }
  if(!query&&!link)return;
  const href=link||'https://www.google.com/maps/dir/?api=1&destination='+encodeURIComponent(query);
  return {address,query,href}
}
function mapSection(){
  const place=placeDetails();if(!place)return;
  const {address,query,href}=place;
  const section=el('section','kc-map'),head=el('div','kc-heading');
  const title=tr('Find us','வரைபடம்');
  const directions=externalLink(tr('Directions','வழி காண்க'),href);
  head.append(el('h2','',title));if(directions)head.append(directions);
  section.append(head);
  if(query){
    const frame=el('iframe');
    frame.title=title+' · '+query;frame.loading='lazy';frame.referrerPolicy='no-referrer';
    const src='https://www.google.com/maps?q='+encodeURIComponent(query)+'&z=15&output=embed';
    if(window.IntersectionObserver){
      const watch=new IntersectionObserver(entries=>{
        if(!entries.some(e=>e.isIntersecting))return;
        watch.disconnect();frame.src=src
      },{rootMargin:'380px 0px'});
      watch.observe(frame);section.dispose=()=>watch.disconnect()
    }else frame.src=src;
    section.append(frame,el('p','',address||query))
  }
  return section
}
function directMessage(quick){
  const link=el('a','btn direct-message');
  link.href=destination('whatsapp');link.dataset.contact='whatsapp';
  link.append(icon('whatsapp'),el('span','','WhatsApp'));
  link.target='_blank';link.rel='noopener noreferrer';quick.append(link)
}
function contactSheet(){
  const panel=el('div','kc-details');
  function line(key,glyph,label,value,href){
    if(!value)return;
    const row=el(href?'a':'div','kc-line'),text=el('span');
    row.dataset.contact=key;
    if(href){
      row.href=href;
      if(href.startsWith('https://')){row.target='_blank';row.rel='noopener noreferrer'}
    }
    text.append(el('small','',label),el('strong','',value));
    row.append(icon(glyph),text);
    if(href)row.append(icon('arrow'));
    panel.append(row)
  }
  const hours=(common.hours||[]).map(h=>[h.days,h.time].filter(Boolean).join(' · ')).filter(Boolean).join(' / ');
  if(allows('call'))line('phone','call',tr('Call','அழைக்க'),field('phone'),destination('phone'));
  if(allows('whatsapp')&&destination('whatsapp'))line('whatsapp','whatsapp','WhatsApp',field('whatsapp'),destination('whatsapp'));
  if(allows('email'))line('email','envelope',tr('Email','மின்னஞ்சல்'),field('email'),destination('email'));
  if(allows('website')&&destination('website'))line('website','globe',tr('Website','இணையதளம்'),new URL(destination('website')).hostname,destination('website'));
  const map=placeDetails();
  if(map)line(common.address?'address':field('location')?'location':'map_url','pin',tr('Directions','வழி காண்க'),map.address||map.query||tr('Get directions','வழி காண்க'),map.href);
  line('hours','clock',tr('Hours','நேரம்'),hours);
  const actions=el('div','card-tools');
  if(allows('save'))actions.append(button(tr('Save Contact','சேமிக்க'),'card-action save-contact',save,'save'));
  if(allows('share'))actions.append(button(tr('Share','பகிர்')+' · QR','card-action',shareMenu,'qrCode'));
  dialog(displayIdentity.name,panel,actions)
}
// Render only on a share request. No image service or visitor URL leaves the device.
function appendScanCode(parts,url){
  try{
    const cells=qrMatrix(url),size=cells.length+8,ns='http://www.w3.org/2000/svg';
    const svg=document.createElementNS(ns,'svg'),dots=document.createElementNS(ns,'path');
    const lines=[];
    cells.forEach((row,y)=>row.forEach((on,x)=>{if(on)lines.push('M'+(x+4)+' '+(y+4)+'h1v1h-1z')}));
    svg.setAttribute('viewBox','0 0 '+size+' '+size);
    svg.setAttribute('shape-rendering','crispEdges');
    svg.setAttribute('role','img');svg.setAttribute('aria-label',tr('Scan to open','திறக்க ஸ்கேன் செய்யவும்'));
    dots.setAttribute('d',lines.join(''));svg.append(dots);
    const caption=el('figcaption','',tr('Scan to open','திறக்க ஸ்கேன் செய்யவும்'));
    const scan=el('figure','kc-scan');scan.append(svg,caption);
    parts.splice(selectionLabel?1:0,0,scan)
  }catch{/* The regular share links remain available for very long URLs. */}
}
function samplePlan(){
  if(!source.demo_plans||parent!==window)return;
  const bar=el('div','kc-demo'),select=el('select'),info=el('div','kc-benefits');
  select.ariaLabel='Preview plan';
  for(const [id,p] of Object.entries(source.demo_plans))
    select.append(new Option(id[0].toUpperCase()+id.slice(1)+' · '+priceTag(p.price)+(p.years===2?' / 2 years':' / year'),id,false,id===plan));
  select.onchange=()=>{const u=new URL(location.href);u.searchParams.set('previewPlan',select.value);location.replace(u)};
  const close=button('×','',()=>info.remove());close.ariaLabel='Dismiss plan details';
  const hide=button('Hide header','kc-demo-toggle',()=>toggle(true));
  const restore=button('Show header','kc-demo-toggle kc-return',()=>toggle(false));
  function toggle(off){
    bar.hidden=info.hidden=off;restore.hidden=!off;
    (off?restore:hide).focus({preventScroll:true})
  }
  restore.hidden=true;
  const share=button('','kc-demo-toggle kc-send',shareMenu,'share');
  share.ariaLabel='Share this plan';share.title='Share this plan';
  bar.append(el('strong','','KALLAH VCard'),select,share,hide);
  info.append(el('span','',source.demo_plans[plan].copy),close);root.before(bar,info,restore)
}
samplePlan();
function composeSections(main){
  const sections={posts:main.querySelector('.menu'),about:main.querySelector('.profile-story'),
    articles:main.querySelector('.reading'),links:main.querySelector('.profile-links')};
  if(source.demo_plans){
    if(!sections.articles?.childElementCount){
      const reading=el('section','reading kc-faq'),article=el('details'),note=common.demo_note;
      article.append(el('summary','',note.title),el('p','',note.text));
      reading.append(el('h2','',tr('Articles','கட்டுரைகள்')),article);sections.articles=reading
    }
    if(!sections.links?.childElementCount){
      const links=el('nav','profile-links');
      links.append(button(tr('Share','பகிர்'),'profile-link',shareMenu,'share'),
        button(tr('Save Contact','சேமி'),'profile-link',()=>root.querySelector('.save-contact')?.click(),'save'));
      sections.links=links
    }
  }
  if(!common.hidden?.includes('map'))sections.map=mapSection();
  if(common.week?.length)sections.week=hoursSection();
  if(common.callback)sections.callback=requests();
  if(common.offer&&(!common.offer_end||Date.now()<=Date.parse(common.offer_end+'T23:59:59+05:30'))){
    const offer=el('section','kc-offer');
    offer.append(el('strong','',common.offer));
    if(common.offer_end)offer.append(el('span','',tr('Until','வரை')+' '+common.offer_end));
    sections.offer=offer
  }
  for(const key of ['faq','services']){
    const entries=(common[key]||[]).filter(v=>v.title);
    if(!entries.length)continue;
    const faq=key==='faq',block=el('section','kc-'+key);
    block.append(el('h2','',faq?tr('Common questions','அடிக்கடி கேட்கப்படும் கேள்விகள்'):tr('Services','சேவைகள்')));
    for(const entry of entries){
      const item=el(faq?'details':'article');
      item.append(el(faq?'summary':'h3','',entry.title),el('p','',entry.details));block.append(item)
    }
    sections[key]=block
  }
  for(const [key,label] of [['booking',tr('Book a visit','முன்பதிவு')],['brochure',tr('Brochure','கையேடு')]]){
    if(!web(common[key]))continue;
    const link=el('a','profile-link',label);link.href=web(common[key]);link.target='_blank';link.rel='noopener noreferrer';link.append(icon('arrow'));
    (sections.links??=el('nav','profile-links')).append(link)
  }
  const order=[...new Set([...(common.sections||[]),'offer','products',...(business()?['posts','about']:['about','posts']),'articles','services','faq','links','week','map','callback'].map(k=>k==='products'?'posts':k))];
  const selected=order.filter(k=>sections[k]&&sections[k].childElementCount&&(k==='posts'||!(common.hidden||[]).includes(k)));
  main.replaceChildren(...selected.map(k=>sections[k]));
  if(source.demo_plans||isPublished()){
    const invite=el('aside','kc-invite'),mark=el('b','','K'),words=el('span');
    words.append(el('small','','Powered by KALLAH VCard'),
      el('strong','',tr('Want a page like this?','உங்களுக்கும் இப்படி ஓர் அட்டை வேண்டுமா?')));
    const link=el('a','',tr('Create yours','உருவாக்குங்கள்'));
    link.href='@@BASE@@#designs';link.target='_top';link.append(icon('arrow'));
    invite.append(mark,words,link);
    if(selected.includes('map'))sections.map.before(invite);else main.append(invite)
  }
  const labels={map:tr('Map','வரைபடம்'),week:tr('Hours','நேரம்'),callback:tr('Callback','அழைப்பு'),posts:inventory().length?tr('Collection','தொகுப்பு'):tr('Social','பதிவுகள்'),about:tr('About','அறிமுகம்'),products:tr('Products','பொருட்கள்'),articles:tr('Articles','கட்டுரைகள்'),services:tr('Services','சேவைகள்'),faq:tr('FAQs','கேள்விகள்'),links:tr('Links','இணைப்புகள்')};
  const keys=selected.filter(k=>labels[k]),nav=el('nav','kc-nav'),track=el('div','kc-track');
  const anchors=new Map(),buttons=new Map();
  nav.setAttribute('aria-label',tr('Sections','பகுதிகள்'));
  for(const k of selected){
    if(['week','map','callback','services','faq','offer'].includes(k))sections[k].dataset.editSection=k;
  }
  function jump(k){
    const dest=anchors.get(k);
    if(!dest)return;
    highlight(k);
    nav.pin?.(k);
    arrivals?.unobserve(dest);dest.classList.remove('kc-enter');
    dest.tabIndex=-1;
    dest.focus({preventScroll:true});
    dest.scrollIntoView({block:'start',behavior:reduceMotion.matches?'instant':'smooth'});
  }
  function highlight(k){
    const item=buttons.get(k);
    if(!item||item.getAttribute('aria-current')==='true')return;
    for(const [name,btn] of buttons)btn.setAttribute('aria-current',String(name===k));
    if(track.scrollWidth>track.clientWidth){
      const a=item.getBoundingClientRect(),b=track.getBoundingClientRect();
      if(a.left<b.left+14||a.right>b.right-14)track.scrollLeft+=a.left-b.left-(b.width-a.width)/2
    }
  }
  for(const k of keys){
    const target=sections[k];target.id||='kc-'+k;
    const control=button(labels[k],'',()=>jump(k));
    control.setAttribute('aria-controls',target.id);
    track.append(control);buttons.set(k,control);anchors.set(k,target)
  }
  if(keys.length>3){
    const all=button('','kc-jump',()=>{
      const list=el('div','kc-jump-list');
      for(const k of keys)list.append(button(labels[k],'',()=>{popup.close();jump(k)},'next'));
      dialog(tr('Sections','பகுதிகள்'),list)
    },'grid');
    all.ariaLabel=tr('All sections','அனைத்துப் பகுதிகள்');all.setAttribute('aria-haspopup','dialog');
    nav.append(all)
  }
  const contact=button(tr('Contact','தொடர்பு'),'kc-reach',contactSheet,'call');
  contact.setAttribute('aria-haspopup','dialog');nav.append(track,contact);
  main.prepend(nav);
  if(keys.length){
    highlight(keys[0]);
    watchSections(main,nav,anchors,labels,highlight,sections,selected)
  }
}

// Pin the requested destination through smooth scrolling and short-page clamping.
// Only sample and published cards explain each section once in this browser.
const seenHere=new Set();
function watchSections(main,nav,anchors,labels,highlight,sections,selected){
  const messages={
    about:['Get to know the person or business.','இவர்களைப் பற்றி அறியலாம்.','व्यक्ति या व्यवसाय को जानें।'],
    offer:['Check the latest offer and dates.','தற்போதைய சலுகை விவரங்கள்.','ऑफ़र और तारीख देखें।'],
    posts:inventory().length?['Browse products and posts by category.','வகை வாரியாகப் பொருட்களையும் பதிவுகளையும் பாருங்கள்.','श्रेणी के अनुसार उत्पाद और पोस्ट देखें।']:['Swipe to explore the latest posts.','பதிவுகளைப் பக்கவாட்டில் நகர்த்திப் பாருங்கள்.','नवीनतम पोस्ट देखें।'],
    articles:['Open a story to read more.','கட்டுரையைத் திறந்து படிக்கலாம்.','लेख खोलकर पढ़ें।'],
    services:['See which services are available.','கிடைக்கும் சேவைகளைப் பாருங்கள்.','उपलब्ध सेवाएँ देखें।'],
    faq:['Tap a question to see its answer.','கேள்வியைத் தொட்டு பதிலைப் பாருங்கள்.','जवाब के लिए प्रश्न चुनें।'],
    links:['Open the links shared by this business.','வணிகத்தின் இணைப்புகளைத் திறக்கலாம்.','व्यवसाय के लिंक खोलें।'],
    week:['Check opening hours before your visit.','செல்லும் முன் வேலை நேரம் பாருங்கள்.','जाने से पहले समय जाँचें।'],
    map:['Open Directions to plan your route.','வழி அறிய திசைகளைத் திறக்கவும்.','रास्ता देखने के लिए दिशा चुनें।'],
    callback:['Leave your number to request a call.','அழைப்பைப் பெற உங்கள் எண்ணைப் பதிவிடுங்கள்.','कॉल के लिए अपना नंबर दें।']
  };
  const tips=Boolean(source.demo_plans||isPublished());
  const seen=k=>{try{return seenHere.has(k)||!!localStorage.getItem('kallah.tip.1.'+k)}catch{return seenHere.has(k)}};
  let pinned='',current='',displayed=null,timer,settle,frame,observer,alive=true;
  const message=el('div','kc-guide');
  message.setAttribute('role','status');message.hidden=true;
  if(tips)root.after(message);
  function dismiss(){
    clearTimeout(timer);
    displayed?.classList.remove('kc-explain');displayed=null;
    message.hidden=true;message.replaceChildren()
  }
  function activate(k){
    if(k&&anchors.has(k)&&k!==current){current=k;highlight(k)}
  }
  function line(){return Math.max(48,nav.offsetHeight)+15}
  function inspect(){
    frame=0;
    if(!alive||!nav.isConnected)return;
    const start=line();
    if(!pinned){
      let nearest='';
      for(const [k,node] of anchors){
        const top=node.getBoundingClientRect().top;
        if(top>start)break;
        nearest=k
      }
      const end=scrollY>0&&innerHeight+scrollY>=document.documentElement.scrollHeight-2;
      activate(end?[...anchors.keys()].pop():nearest||anchors.keys().next().value)
    }
    if(displayed){
      const r=displayed.getBoundingClientRect();
      if(r.bottom<start||r.top>=innerHeight)dismiss()
    }
  }
  function explain(){
    if(!alive||!nav.isConnected||!tips||document.hidden||document.querySelector('dialog[open]'))return;
    const start=line()-10,room=innerHeight-start-8;
    const candidates=pinned?[pinned]:[current,...selected.filter(k=>k!==current)];
    for(const k of candidates){
      const node=sections[k];
      if(!node||!messages[k]||seen(k))continue;
      const r=node.getBoundingClientRect();
      const visible=Math.min(innerHeight-4,r.bottom)-Math.max(start,r.top);
      // A long section can never reach intersectionRatio 1 on a short phone.
      if(!r.height||room<50||visible<(r.height<=room?r.height-3:room*.72))continue;
      if(displayed)dismiss();
      displayed=node;
      seenHere.add(k);try{localStorage.setItem('kallah.tip.1.'+k,'1')}catch{}
      node.classList.add('kc-explain');
      message.append(el('strong','',labels[k]||tr('Offer','சலுகை')),el('span','',messages[k][lang==='ta'?1:lang==='hi'?2:0]));
      message.hidden=false;
      timer=setTimeout(dismiss,3600);
      break
    }
  }
  let started=false;
  function schedule(event){
    if(event?.type==='scroll'||pinned)started=true;
    if(!frame)frame=requestAnimationFrame(inspect);
    clearTimeout(settle);
    if(tips&&started)settle=setTimeout(explain,330)
  }
  function gesture(event){
    if(event.type==='keydown'&&!['ArrowDown','ArrowUp','PageUp','PageDown','Home','End',' '].includes(event.key))return;
    pinned=''
  }
  nav.pin=k=>{dismiss();pinned=current=k;schedule()};
  const actions=['pointerdown','touchstart','wheel','keydown'];
  for(const event of actions)addEventListener(event,gesture,{passive:true,capture:true});
  addEventListener('scroll',schedule,{passive:true});
  addEventListener('resize',schedule);
  if(window.ResizeObserver){
    observer=new ResizeObserver(schedule);
    observer.observe(main);
  }
  nav.replaceMenu=(before,after)=>{
    if(displayed===before)dismiss();
    after.id=before.id;anchors.set('posts',after);sections.posts=after;schedule()
  };
  nav.dispose=()=>{
    alive=false;dismiss();message.remove();observer?.disconnect();
    clearTimeout(settle);cancelAnimationFrame(frame);
    removeEventListener('scroll',schedule);removeEventListener('resize',schedule);
    for(const event of actions)removeEventListener(event,gesture,true)
  };
  schedule()
}
function replaceCollection(old){
  const next=menu();old.replaceWith(next);
  root.querySelector('.kc-nav')?.replaceMenu?.(old,next)
}

// Content is visible by default. Never animate a whole, potentially very tall, social wall.
let arrivals;
function revealSections(main,foot){
  arrivals?.disconnect();
  if(!window.IntersectionObserver||reduceMotion.matches||location.pathname.includes('/draft/'))return;
  arrivals=new IntersectionObserver((entries,observer)=>{
    let group=0;
    for(const {target,isIntersecting,boundingClientRect:rect} of entries){
      if(!isIntersecting)continue;
      observer.unobserve(target);
      if(!target.isConnected||rect.top<48||target.matches(':focus-within'))continue;
      const nodes=rect.height>innerHeight*1.6
        ?Array.from(target.children).filter(n=>!n.matches('.motion-wall,.grid-posts,.reading-list')).slice(0,3)
        :[target];
      for(const node of nodes){
        node.style.setProperty('--kc-delay',Math.min(3,group++)*45+'ms');
        node.classList.add('kc-enter')
      }
    }
  },{rootMargin:'0px 0px 32px'});
  for(const el of [...main.children,foot]){
    if(!el.matches('.kc-nav'))arrivals.observe(el)
  }
}

function isPublished(){
 return !!source.card_id&&!source.card_id.startsWith('preview_')&&!/\/(draft|sample|try)\//.test(location.pathname)
}
async function visitAction(action,data){
 const r=await fetch('@@BASE@@'+action,{method:'POST',keepalive:true,headers:{'Content-Type':'application/json','X-VCard':'1'},body:JSON.stringify({code:source.card_id,...data})});
 if(!r.ok)throw Error('request');
 return r.json()
}
function recordTap(event){
 if(isPublished())visitAction('count',{event}).catch(()=>{})
}
function requests(){
 const section=el('section','kc-callback'),form=el('form','kc-contact-form');
 section.append(el('h2','',tr('Request a call','அழைக்கக் கோருங்கள்')));
 const name=el('input'),tel=el('input'),note=el('textarea'),consent=el('input'),status=el('p');
 tel.type='tel';tel.autocomplete='tel-national';tel.inputMode='numeric';tel.maxLength=18;tel.required=true;
 const normalizeNumber=()=>{
   const compact=tel.value.replace(/[() .-]/g,'');
   const local=compact.replace(/^(?:[+]?91|0)(?=[6-9][0-9]{9}$)/,'');
   if(/^[6-9][0-9]{9}$/.test(local))tel.value=local
 };
 tel.addEventListener('input',normalizeNumber);
 tel.addEventListener('change',normalizeNumber);
 tel.pattern='[6-9][0-9]{9}';
 name.maxLength=70;name.autocomplete='name';note.maxLength=300;consent.type='checkbox';consent.required=true;
 const agree=el('label','kc-consent');
 agree.append(consent,el('span','',tr('Share these details with this card owner for a callback. Requests are available for 30 days.','என்னைத் தொடர்பு கொள்ள இந்த விவரங்களைப் பகிர்கிறேன். 30 நாட்களுக்கு உரிமையாளர் பார்க்கலாம்.')));
 const send=el('button','btn primary',tr('Request callback','அனுப்பு'));send.type='submit';
 status.setAttribute('role','status');
 form.append(labeled(tr('Name','பெயர்'),name),labeled(tr('Mobile number (+91)','கைபேசி எண் (+91)'),tel),labeled(tr('Note (optional)','குறிப்பு (விருப்பம்)'),note),agree,send,status);
 section.append(form);
 if(!isPublished()){
   send.disabled=true;status.textContent=tr('Preview only','முன்னோட்டம் மட்டும்');
   for(const field of [tel,name,note,consent])field.disabled=true
 }
 form.onsubmit=async e=>{
    e.preventDefault();
    if(!isPublished()||send.disabled)return;
    send.disabled=true;
    try{
      await visitAction('callback',{name:name.value,phone:tel.value,note:note.value,consent:consent.checked});
      status.textContent=tr('Request received.','கோரிக்கை பெறப்பட்டது.');form.replaceChildren(status)
    }catch{send.disabled=false;status.textContent=tr('Could not send. Please retry later.','பின்னர் மீண்டும் முயலவும்.')}
 };
 return section
}
function hoursSection(){
 const days=common.week;
 const now=new Date(Date.now()+19800000),today=(now.getUTCDay()+6)%7,clock=now.toISOString().slice(11,16);
 const labels=tr('Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday','திங்கள்|செவ்வாய்|புதன்|வியாழன்|வெள்ளி|சனி|ஞாயிறு').split('|');
 const section=el('section','kc-hours'),heading=el('div','kc-heading');
 const open=days.some(({start,end},i)=>start&&end&&(start<end?i===today&&start<=clock&&clock<end:(i===today&&start<=clock||(i+1)%7===today&&clock<end)));
 const state=el('strong',open?'is-open':'',open?tr('Open now','திறந்துள்ளது'):tr('Closed now','மூடியுள்ளது'));
 heading.append(el('h2','',tr('Opening hours','வேலை நேரம்')),state);section.append(heading);
 const hour=t=>((+t.slice(0,2)%12)||12)+t.slice(2)+(parseInt(t,10)<12?' am':' pm');
 for(const [i,day] of days.entries()){
   const line=el('div',i===today?'today':'');
   line.append(el('span','',labels[i]),el('span','',day.start&&day.end?hour(day.start)+' – '+hour(day.end):tr('Closed','விடுமுறை')));section.append(line)
 }
 section.append(el('small','','IST · UTC+5:30'));return section
}

const productParam=new URLSearchParams(location.search).get('product');
if(productParam)queueMicrotask(()=>{const pick=inventory().find(p=>p.sku===productParam);if(pick)showGood(pick)});
recordTap('opens');
document.addEventListener('click',e=>{
 const hit=e.target.closest?.('.dial,.save-contact,.send,.send-mail,a[href^="tel:"],.direct-message,[data-contact="whatsapp"],[data-contact="email"]');
 if(!hit||!hit.matches('a,button'))return;
 recordTap(hit.matches('.save-contact')?'saves':hit.matches('.send,.send-mail,.direct-message,[data-contact="whatsapp"],[data-contact="email"]')?'composers':'calls')
},true);

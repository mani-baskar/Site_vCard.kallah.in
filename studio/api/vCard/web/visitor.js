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
    const start=grid.getBoundingClientRect();
    let nearest=0,distance=Infinity;
    [...grid.children].forEach((tile,i)=>{
      const b=tile.getBoundingClientRect(), d=Math.abs(document.dir==='rtl'?start.right-b.right:b.left-start.left);
      if(d<distance){distance=d;nearest=i}
    });
    return nearest
  }
  function sync(){
    if(!grid.isConnected||!grid.classList.contains('swipe-view'))return;
    feedIndex=index();
    if(feedIndex+2>=grid.childElementCount&&!more.hidden)extend();
    counter.textContent=(feedIndex+1)+' / '+matches.length;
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
  grid.addEventListener('scroll',sync,{passive:true});
  grid.onkeydown=e=>{
    if(grid.classList.contains('swipe-view')&&['ArrowRight','ArrowLeft'].includes(e.key)){
      e.preventDefault();move((e.key==='ArrowRight')!==(document.dir==='rtl')?1:-1)
    }
  };
  grid.tabIndex=0;
  grid.setAttribute('aria-label',tr('Social posts','சமூகப் பதிவுகள்'));
  select();
  const watch=()=>{if(!grid.isConnected)phone.removeEventListener('change',watch);else if(!feedMode)select()};
  phone.addEventListener('change',watch);
  grid.releasePicker=()=>phone.removeEventListener('change',watch);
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
function merchandise(){
  const list=common.products||[];
  if(!list.length)return null;
  const section=el('section','kc-store'),title=el('h2','',common.store_title||tr('Products','பொருட்கள்'));
  section.id='products';
  const lookup=el('input');lookup.type='search';lookup.placeholder=tr('Search by name or code','பெயர் அல்லது எண்');lookup.ariaLabel=lookup.placeholder;
  const heading=el('div','kc-heading');heading.append(title,lookup);
  const tabs=el('div','kc-chips'),sub=el('div','kc-chips'),shelf=el('div','kc-shelf'),end=el('div','kc-end');
  const link=button(tr('Share','பகிர்'),'kc-link',()=>shareCollection(),'share');
  const params=new URLSearchParams(location.search);
  let cat=params.get('collection')||'', child=params.get('group')||'',take=12;
  const names=(rows,k)=>[...new Set(rows.map(p=>p[k]).filter(Boolean))];
  const cats=names(list,'category');
  if(!cats.includes(cat))cat='';
  if(!cat||!names(list.filter(p=>p.category===cat),'subcategory').includes(child))child='';
  function stamp(url,p){
    for(const key of ['collection','group','product','category','subcategory'])url.searchParams.delete(key);
    if(cat)url.searchParams.set('collection',cat);
    if(child)url.searchParams.set('group',child);
    if(p)url.searchParams.set('product',p.sku);
    return url
  }
  async function shareCollection(p){
    const address=cardURL();
    if(!address)return announce('Publish your card to share');
    const url=stamp(new URL(address),p).href;
    try{
      if(navigator.share)await navigator.share({title:p?.name||common.name,url});
      else {await navigator.clipboard.writeText(url);const n=el('p','',tr('Link copied','இணைப்பு நகலெடுக்கப்பட்டது'));show(tr('Share','பகிர்'),n,el('p','',url))}
    }catch(e){if(e.name!=='AbortError')show(tr('Share','பகிர்'),el('p','',url))}
  }
  function controls(){
    function chips(host,options,selected,choose){
      host.replaceChildren();host.hidden=!options.length;
      for(const s of ['',...options])host.append(pressed(button(s||tr('All','எல்லாம்'),'kc-chip',()=>{
        choose(s);take=12;lookup.value='';controls();draw();
        try{history.replaceState(history.state,'',stamp(new URL(location.href)))}catch{}
        host.querySelector('[aria-pressed=true]')?.focus({preventScroll:true})
      }),s===selected))
    }
    chips(tabs,cats,cat,s=>{cat=s;child=''});
    chips(sub,cat?names(list.filter(p=>p.category===cat),'subcategory'):[],child,s=>child=s);
    if(cardURL()){tabs.hidden=false;tabs.append(link)}
  }
  const load=async img=>{
    try{
      const uri='@@BASE@@photo/'+source.card_id+'/'+img.dataset.key;
      const res=await fetch(uri);
      if(res.ok)img.src=(await res.json()).src
    }catch{}
  };
  const observer=window.IntersectionObserver?new IntersectionObserver(entries=>{
    for(const entry of entries)if(entry.isIntersecting){observer.unobserve(entry.target);load(entry.target)}
  },{rootMargin:'240px'}):null;
  section.dispose=()=>observer?.disconnect();
  function card(p){
    const article=el('article','kc-item'),box=el('div','kc-picture'),body=el('div','kc-body');
    article.dataset.sku=p.sku;
    const image=source.card_id==='preview_t021'&&['banner','accent'].includes(p.sampleArt)?art[p.sampleArt]:web(p.url);
    if(p.image||image){
      const img=el('img');img.alt=p.name;img.loading='lazy';
      if(p.image){img.dataset.key=p.image;observer?observer.observe(img):load(img)}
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
  function draw(){
    const q=lookup.value.trim().toLowerCase().replace(/^#/,'');
    const hits=list.filter(p=> (!cat||p.category===cat)&&(!child||child===p.subcategory)&&
        [p.name,p.sku,p.details,p.category,p.subcategory].join(' ').toLowerCase().includes(q));
    observer?.disconnect();
    shelf.replaceChildren(...hits.slice(0,take).map(card));end.replaceChildren();
    if(!hits.length)end.append(el('p','',tr('No results','பொருட்கள் இல்லை')));
    if(hits.length>take)end.append(button(tr('Load more','மேலும் பார்க்க'),'kc-chip',()=>{take+=12;draw()}))
  }
  goods.clear();
  for(const p of list){
    if(p.badge==='Sold out')continue;
    (p.variants.length?p.variants:[null]).forEach((v,i)=>{
      const id='sku:'+p.sku+':'+i;
      goods.set(id,{id,sku:p.sku,title:p.name+(v?' · '+v.name:''),price:v?.price||p.price})
    })
  }
  restoreGoods();
  lookup.oninput=()=>{take=12;draw()};
  section.append(heading,tabs,sub,shelf,end);controls();
  const pick=params.get('product');
  if(pick&&list.some(p=>p.sku===pick)){cat=child='';controls();lookup.value='#'+pick}
  draw();
  if(pick||cat)requestAnimationFrame(()=>section.scrollIntoView({block:'start'}));
  return section
}
function composeSections(main){
  const sections={posts:main.querySelector('.menu'),about:main.querySelector('.profile-story'),
    articles:main.querySelector('.reading'),links:main.querySelector('.profile-links'),products:merchandise()};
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
  const order=[...new Set([...(common.sections||[]),'offer','products',...(business()?['posts','about']:['about','posts']),'articles','services','faq','links','week','callback'])];
  const selected=order.filter(k=>sections[k]&&sections[k].childElementCount&&!(common.hidden||[]).includes(k));
  main.replaceChildren(...selected.map(k=>sections[k]));
  const labels={week:tr('Hours','நேரம்'),callback:tr('Callback','அழைப்பு'),posts:tr('Social','பதிவுகள்'),about:tr('About','அறிமுகம்'),products:tr('Products','பொருட்கள்'),articles:tr('Articles','கட்டுரைகள்'),services:tr('Services','சேவைகள்'),faq:tr('FAQs','கேள்விகள்'),links:tr('Links','இணைப்புகள்')};
  const nav=el('nav','kc-nav');
  for(const k of selected.filter(k=>labels[k])){
    const target=sections[k];target.id||='kc-'+k;
    nav.append(button(labels[k],'',()=>document.getElementById(target.id)?.scrollIntoView({block:'start'})))
  }
  nav.append(button(tr('Contact','தொடர்பு'),'',()=>root.querySelector('footer')?.scrollIntoView({block:'start'}),'call'));
  if(nav.childElementCount>2){
    main.prepend(nav);
    if(window.IntersectionObserver){
      const pairs=selected.filter(k=>labels[k]).map((k,i)=>[sections[k],nav.children[i]]);
      const active=new IntersectionObserver(entries=>{
        if(!nav.isConnected){active.disconnect();return}
        for(const entry of entries)if(entry.isIntersecting){
          for(const [target,key] of pairs){
            key.setAttribute('aria-current',String(entry.target===target));
            if(entry.target===target&&nav.scrollWidth>nav.clientWidth){
              const a=key.getBoundingClientRect(),b=nav.getBoundingClientRect();
              if(a.left<b.left||a.right>b.right)nav.scrollLeft+=a.left-b.left-(b.width-a.width)/2
            }
          }
        }
      },{rootMargin:'-12% 0px -60% 0px'});
      for(const [target] of pairs)active.observe(target);
      nav.dispose=()=>active.disconnect()
    }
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
 tel.type='tel';tel.autocomplete='tel-national';tel.inputMode='numeric';tel.maxLength=10;tel.required=true;tel.pattern='[6-9][0-9]{9}';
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

recordTap('opens');
document.addEventListener('click',e=>{
 const hit=e.target.closest?.('.dial,.save-contact,.send,.send-mail,a[href^="tel:"]');
 if(!hit)return;
 recordTap(hit.matches('.save-contact')?'saves':hit.matches('.send,.send-mail')?'composers':'calls')
},true);

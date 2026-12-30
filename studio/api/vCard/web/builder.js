'use strict';
// The studio and the checkout use the same plan metadata supplied by the service.
const photoPreviews=new WeakMap();
const plans=launch.plans,planName=k=>k==='individual'?'Individual (legacy)':cap(k);
function planCards(){
 const yes='<i class="included" aria-label="Included">'+icon('check')+'</i>',no='<span aria-label="Unavailable">—</span>';
 const row=(name,values)=>'<tr><th scope="row">'+name+'</th>'+values.map(v=>'<td>'+v+'</td>').join('')+'</tr>';
 const all=[yes,yes,yes],showcase=[no,yes,yes];
 const rows=[
  ['All 21 themes, logo & banner',all],
  ['Save contact, calls & QR sharing',all],
  ['Social profile links & articles',all],
  ['Map, directions & opening hours',all],
  ['Services, FAQs & offers',all],
  ['Bookings, brochures & reviews',all],
  ['Callbacks, inbox & activity',all],
  ['Embedded social posts',showcase],
  ['Manual products',[no,plans.showcase.cap,plans.business.cap]],
  ['Category filters for products',showcase],
  ['Variants & product search',showcase],
  ['WhatsApp & email quote cart',[no,no,yes]]
 ];
 const entries=Object.entries(plans);
 const header=entries.map(([k,v],i)=>{
   const id=['t007','t001','t021'][i];
   return '<th scope="col"><button class="demo-price" data-go="demoPlan:'+k+'" aria-label="Preview '+cap(k)+'">'+avatar(theme(id))+
    '<span>'+cap(k)+'</span><s>₹'+v.regular+'</s> <strong>₹'+v.price+'</strong><small>/ '+(v.years===2?'2 years':'year')+'</small><b>Preview '+icon('preview')+'</b></button></th>'
 }).join('');
 return '<div class="prices"><table><thead><tr><th scope="col"><div class="overline">COMPARE PLANS</div><h3>What’s included</h3><p>Tap a plan to see it on a card.</p></th>'+header+'</tr></thead><tbody>'+
 rows.map(([label,values])=>row(label,values)).join('')+
 '</tbody><tfoot><tr><th>Choose your plan</th>'+entries.map(([key,v])=>'<td>'+btn('Choose','startPlan:'+key,'primary','next')+'</td>').join('')+'</tr></tfoot></table></div>'
}
document.addEventListener('click',event=>{
 const anchor=event.target.closest('.jumpbar a');
 if(!anchor)return;
 event.preventDefault();document.getElementById(anchor.hash.slice(1))?.scrollIntoView({behavior:studioBehavior()})
});
function storeRow(compact=false){
 if(!document.getElementById('ks-data'))return '';
 return '<section class="k-store '+(compact?'compact':'')+'" id="store" aria-label="KALLAH shop">'+
   '<div class="store-intro"><div><div class="overline">KALLAH SHOP</div><h2>'+(compact?'For your card':'Put your QR on the counter or carry it with you')+'</h2></div>'+
   '<div class="store-actions">'+btn('Shop all','qrshop','plain','arrow')+
   '<button class="circle" aria-label="Previous products" data-slide="-1">'+icon('back')+'</button>'+
   '<button class="circle" aria-label="Next products" data-slide="1">'+icon('next')+'</button>'+
   '<button class="circle" aria-label="Pause rotation" data-auto>Ⅱ</button></div></div>'+
   '<div class="store-track" role="region" tabindex="0" aria-label="Shop collection"><a href="#shop/stands">QR stands</a><a href="#shop/keychains">Keychains</a></div></section>'
}
function welcome(){
 const sample=id=>'<button class="sample" data-go="look:'+id+'" aria-label="Preview '+esc(theme(id).title[0])+'">'+avatar(theme(id))+'</button>';
 return '<section class="landing"><div class="pitch"><div class="overline">KALLAH &nbsp; / &nbsp; DIGITAL VISITING CARDS</div>'+
 '<h1>One scan.<br><em>Your whole world.</em></h1><p>Share your contact, show your work and take quote requests from one card. Keep the same QR as your business grows.</p>'+
 '<div class="cta">'+btn('Create my card','purchase','mint','next')+btn('See designs','seeThemes','ghost','theme')+'</div></div>'+
 '<div class="deck">'+sample('t001')+sample('t007')+sample('t021')+'</div></section>'+
 '<nav class="jumpbar"><a href="#designs">Designs</a><a href="#how">How it works</a><a href="#plans">Plans</a>'+(document.getElementById('ks-data')?'<a href="#store">Shop</a>':'')+'</nav>' +storeRow()+
 '<h2 class="topic" id="designs">Find your look</h2>'
}
function guide(){
 const art=[
   '<div class="theme-fan">'+['t001','t015','t002'].map(id=>avatar(theme(id))).join('')+'</div>',
   '<div class="custom-card">'+avatar(theme('t007'))+'<b>'+icon('photo')+' Logo & cover</b><b>'+icon('edit')+' Edit profile</b></div>',
   '<div class="qr-scene">'+avatar(theme('t021'))+'<div class="mini-stand"><strong>KALLAH</strong>'+qrArt(new URL('sample/t021',base).href)+'<b>SCAN TO CONNECT</b></div></div>'
 ];
 const steps=['Pick a theme|Try all 21 designs. Switch anytime and keep your details.','Make it yours|Add a logo and cover photo. Arrange posts, products and articles in your own order.','Share one QR|Use one visiting ID on your stand, keychain and digital profile.'];
 return '<section class="how" id="how"><h2>From a design to a living card</h2><div class="plan-row">'+
 steps.map((s,i)=>'<article><div class="step-art" aria-hidden="true">'+art[i]+'</div><h3><i>0'+(i+1)+'</i>'+s.split('|')[0]+'</h3><p>'+s.split('|')[1]+'</p></article>').join('')+'</div></section>'+
 '<section class="how" id="plans"><h2>Choose a plan</h2><p>Tax included. Crossed-out amounts are proposed regular prices for this DEV preview. No payment is taken.</p>'+planCards()+'</section>'
}
function planChoices(){
 const o=checkout,t=theme(o.theme);
 $('#offers').innerHTML='<div class="feature">'+avatar(t)+'<div><h3>'+esc(t.title[0])+'</h3><small>All designs included</small></div></div>'+
 (o.purpose==='alias'?'<p>One-time add-on for '+esc(o.code)+'</p>':'<div class="plan-list">'+Object.entries(plans).map(([k,v])=>'<button type="button" class="option" aria-pressed="'+(o.plan===k)+'" data-go="plan:'+k+'"><span><b>'+cap(k)+'</b><small>'+v.copy+'</small></span><strong><s>₹'+v.regular+'</s> ₹'+v.price+'<small>'+v.years+' year'+(v.years>1?'s':'')+'</small></strong></button>').join('')+'<small>Crossed-out amounts are proposed regular prices in DEV.</small></div>');
 totals()
}
let chosenCard='';
Object.assign(paths,{
 down:'M5 9l7 7 7-7',spark:'M11 3l2.3 6.7L20 12l-6.7 2.3L11 21l-2.3-6.7L2 12l6.7-2.3L11 3ZM19 2v5m-2.5-2.5h5',
 bin:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
 clock:'M12 3a9 9 0 1 0 .001 0M12 7v5l4 2',
 call:'M5 3h4l2 5-3 2a16 16 0 0 0 6 6l2-3 5 2v4a2 2 0 0 1-2 2A17 17 0 0 1 3 5a2 2 0 0 1 2-2Z',
 menu:'M3 6h18M3 12h18M3 18h18',chart:'M4 3v17h17M9 16v-5m5 5V6m5 10V9',
 pin:'M12 22s8-9 8-13a8 8 0 1 0-16 0c0 4 8 13 8 13Zm0-10a3 3 0 1 0 0-6 3 3 0 1 0 0 6',
 cards:'M3 6h18v14H3zM7 3h10M7 11h4m-4 4h8',box:'m3 7 9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5m-9 5v10',
 qr:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zm12 0h2v3h4m-6 4h6',
 mail:'M3 5h18v14H3zM3 6l9 7 9-7'
});
function boardMenu(){
 const c=me.cards.find(x=>x.code===chosenCard)||me.cards[0];
 const connect=c?.plan==='connect';
 const picker=me.cards.length>1?'<select id="owner-select" aria-label="Manage card">'+me.cards.map(x=>'<option value="'+esc(x.code)+'" '+(x===c?'selected':'')+'>'+esc(x.data.name||x.code)+'</option>').join('')+'</select>':'';
 const title=s=>'<small class="nav-label">'+s+'</small>';
 return '<nav class="workspace-nav" aria-label="Workspace menu">'+btn('Menu','menu','nav-trigger','menu')+
   '<div class="nav-list">'+title('Workspace')+btn('My cards','home','on','cards')+btn('Browse designs','browse','','theme')+
   (c?title('Manage card')+picker+(c.needs_design?btn('Choose design','themes:'+c.code,'','theme'):
    btn('Design studio','edit:'+c.code,'','edit')+btn('Profile & contact','task:'+c.code+':profile','','user')+
    (!connect?btn('Collection','task:'+c.code+':collection','','box'):'')+
    btn('Articles','task:'+c.code+':articles','','news'))+
    btn('Share & QR','share:'+c.code,'','qr')+title('Customers')+btn('Enquiries','inbox:'+c.code,'','mail')+btn('Activity','activity:'+c.code,'','chart'):'')+
    title('More')+(document.getElementById('ks-data')?btn('QR shop','qrshop','','box'):'')+btn('New card','purchase','','plus')+'</div></nav>'
}
async function seeActivity(code){
 const c=cardFor(code),s=(await api('activity')).cards[code]||{};
 ownerPanel('Card activity',code,'activity','<p>'+esc(c.data.name||c.code)+'</p><div class="metrics">'+
   [['Views',s.opens],['Saves',s.saves],['Call taps',s.calls],['Message taps',s.composers]].map(([k,v])=>'<div><b>'+(v||0)+'</b>'+k+'</div>').join('')+'</div>'+
   btn('Enquiries · '+(s.callbacks||0),'inbox:'+code,'primary','mail'))
}
function collectionPanel(){
 const posts=work.posts.map((p,i)=>({title:p.title,category:p.category,sub:p.subcategory,action:'postItem:'+i,kind:'Post',ref:p.number}));
 const manual=work.products.map((p,i)=>({title:p.name,category:p.category,sub:p.subcategory,action:'goods:'+i,kind:'Product',ref:p.sku,hidden:p.hidden}));
 const rows=posts.concat(manual).sort((a,b)=>(a.category||'').localeCompare(b.category||'')||(a.sub||'').localeCompare(b.sub||''));
 const sources=capFor()?['posts','products']:['posts'];
 return setting('collection','Section heading',work.collection||work.store_title,65)+
   '<div class="two">'+btn('Add post','addPost','primary','plus')+(capFor()?btn('Add product','startGoods','primary','plus'):'')+'</div>'+
   '<details class="category-tools"><summary>Categories &amp; visibility</summary><div id="rename-groups">'+renameTools()+'</div>'+
   sources.map(k=>btn((work.hidden.includes(k)?'Show ':'Hide ')+k,'visibility:'+k,'plain','preview')).join('')+'</details>'+
   '<input type="search" id="filterGoods" aria-label="Find any item" placeholder="Name, category or code">'+
   (rows.length?rows.map(x=>'<button class="goods-row" data-go="'+x.action+'"><span><b>'+esc(x.title||'Untitled')+'</b><small>'+esc([x.kind,x.category,x.sub,x.ref&&'#'+x.ref,x.hidden?'Hidden':''].filter(Boolean).join(' · '))+'</small></span>'+icon('edit')+'</button>').join(''):'<p>Add your first item. Give a post and a product the same category to show them together.</p>')+
   (capFor()?btn('Bulk photos & products','tab:products','link','photo'):'')+btn('Manage social posts','tab:posts','link','social')
}
function homeBoard(){
 themeFor='';active=null;dirty=false;
 const url=new URL('dashboard',base);if(location.hash.startsWith('#shop'))url.hash=location.hash;history.replaceState(null,'',url);
 const live=me.cards.filter(c=>c.live).length;
 screen('dashboard','<div class="wrap studio-home">'+storeRow(true)+boardMenu()+'<div class="workspace-main"><div class="dash-title"><div><div class="overline">WORKSPACE</div><h1>My cards</h1><p>'+live+' live · '+(me.cards.length-live)+' offline or in draft</p></div>'+btn('Browse designs','browse','','theme')+'</div><div class="card-list">'+
 me.cards.map(c=>{
  const d=c.data,on=c.live,pending=c.revision!==c.published_revision;
  const status=c.needs_design?'Choose design':c.between_designs?'Ready to edit':on?(pending?'Live · Draft changes':'Live'):c.expires?'Expired':'Draft';
  const steps=[['Profile','profile',d.name&&!d.defaults?.includes('name')],['Contact','contact',['phone','email','whatsapp'].some(k=>d[k]&&!d.defaults?.includes(k))],['Artwork','photo',d.logo_url||d.banner_url||d.profile_url],['Publish','',on]];
  const done=steps.filter(x=>x[2]).length;
  return '<article class="owner"><div class="snapshot">'+(c.needs_design?'<div class="empty-design">'+icon('theme')+'<small>Choose a new design</small></div>':avatar(theme(d.theme))+'<small>Design · '+esc(d.theme.toUpperCase())+'</small>')+'</div>'+
  '<div class="owner-body"><div class="between"><small>'+esc(label(c))+' · '+(c.channel==='stand'?'Stand':'Online')+'</small><span class="tag '+(on?'live':'')+'">'+status+'</span></div>'+
  '<h2>'+esc(d.name||'Untitled card')+'</h2><p>/'+esc(c.slug||c.code)+' &nbsp; · &nbsp; '+(c.expires?'Ends '+day(c.expires):'Term starts at publication')+'</p>'+
  '<div class="card-counts">'+(c.plan==='connect'?'<span><b>'+(d.services?.length||0)+'</b> Services</span>':'<span><b>'+d.posts.length+'</b> Posts</span>')+'<span><b>'+d.articles.length+'</b> Articles</span>'+(plans[c.plan]?.cap?'<span><b>'+(d.products?.length||0)+'</b> Products</span>':'')+'</div>'+
  (c.first_publish?'<div class="owner-stats" data-stats="'+esc(c.code)+'"></div>':'')+
  (c.needs_design?'<p>Your link and QR are reserved. Select a design, check your details and publish to reopen your page.</p>'+
    '<div class="cta">'+btn('Choose design','themes:'+c.code,'primary','theme')+btn('Share & QR','share:'+c.code,'','qr')+'</div>':
    '<details class="steps-board" '+(!on?'open':'')+'><summary>Setup checklist · '+done+'/4</summary><div>'+steps.map(([s,k,v])=>btn(s,'task:'+c.code+':'+k,v?'checked':'',v?'check':'next')).join('')+'</div></details>'+
    '<div class="cta">'+btn('Design studio','edit:'+c.code,'primary','edit')+
     (on?'<a class="btn" target="_blank" rel="noopener" href="'+esc(c.address)+'">See card '+icon('arrow')+'</a>':btn('Preview','task:'+c.code+':view','','preview'))+
     btn(c.plan==='connect'?'Articles':'Collection','task:'+c.code+':'+(c.plan==='connect'?'articles':'collection'),'',c.plan==='connect'?'news':'box')+
     btn('Share & QR','share:'+c.code,'','qr')+'</div>'+
    '<div class="design-links">'+btn('Change design','themes:'+c.code,'plain','theme')+btn('Delete template','deleteDesign:'+c.code,'plain remove','bin')+'</div>')+'</div></article>'
 }).join('')+(me.cards.length?'':'<button class="new-card" data-go="purchase">'+icon('plus')+' Create a new card</button>')+'</div></div></div>');
 bindOwnerSelect()
}
function bindOwnerSelect(){
 const select=$('#owner-select');
 if(!select)return;
 select.onchange=async()=>{
  const code=select.value;
  try{if($('#desk-editor'))await save()}catch(err){select.value=chosenCard;fail(err);return}
  chosenCard=code;dashboard();
  const menu=$('.workspace-nav');
  if(matchMedia('(max-width:959px)').matches){menu.classList.add('expanded');menu.querySelector('.nav-trigger').setAttribute('aria-expanded','true')}
  $('#owner-select').focus({preventScroll:true})
 }
}
function ownerPanel(title,code,command,body){
 if(currentScreen!=='dashboard')return modal(title,body);
 const card=cardFor(code);
 if(!card)return;
 if(sheet.open)closeSheet();
 chosenCard=code;
 $('.workspace-nav').outerHTML=boardMenu();
 bindOwnerSelect();
 for(const b of document.querySelectorAll('.workspace-nav [data-go]')){
  b.classList.toggle('on',b.dataset.go===command+':'+code||b.dataset.go===command)
 }
 const area=$('.workspace-main');
 area.innerHTML='<div class="dash-title"><div><div class="overline">'+esc(card.code)+' · '+esc(card.data.name)+'</div><h1 tabindex="-1">'+esc(title)+'</h1></div>'+
   btn('My cards','home','plain','back')+'</div><div class="owner-panel stack" data-panel="'+esc(command)+'">'+body+'</div>';
 area.querySelector('h1').focus({preventScroll:true});
 if(area.getBoundingClientRect().top<60)area.scrollIntoView({block:'start'})
}
function manageHere(code,tab){
 const c=cardFor(code);
 if(c.needs_design)return gallery(code);
 active=c;work=structuredClone(c.data);initBuilder();
 dirty=false;version++;problem='';focusPath='';entryIndex=null;
 const identity=['profile','contact','social','map'].includes(tab);
 const tabs=identity?[['profile','Profile'],['contact','Contact'],['map','Map'],['social','Social links']]:
  tab==='collection'?[['collection','All items'],['posts','Social posts'],['products','Products']]:[];
 const title=identity?'Profile & contact':sectionInfo[tab]?.[0]||'Card details';
 ownerPanel(title,code,'task:'+code+':'+tab,
  '<div id="desk-editor"><div class="desk-tools">'+
  '<div class="desk-tabs">'+tabs.filter(([k])=>k!=='products'||capFor()).map(([k,t])=>btn(t,'tab:'+k,'plain')).join('')+'</div>'+
  '<div class="row"><span id="state" role="status">Saved</span>'+btn('Save','save')+btn('Publish','release','primary')+'</div></div>'+
  '<p id="problem" role="alert"></p><section id="inspector"><h2 id="panel-title"></h2><div id="form"></div></section></div>');
 bindFields();editAt(tab)
}
function removeDesign(code){
 const c=cardFor(code);
 modal('Delete this template?','<div class="feature">'+avatar(theme(c.data.theme))+'<div><strong>'+esc(c.data.name)+'</strong><p>'+esc(c.address)+'</p></div></div>'+
  '<p>This removes the current design and its artwork. Visitors will see an update notice until you publish another design.</p>'+
  '<p>Your URL, QR, plan, expiry, profile, collection and enquiries stay with your account.</p>'+
  '<label>Type DELETE to confirm<input id="delete-word" autocomplete="off" autocapitalize="characters" spellcheck="false"></label>'+
  '<div class="two">'+btn('Cancel','close')+'<button type="button" class="confirm-delete" data-go="confirmDesign:'+esc(code)+'" disabled>Delete template</button></div>');
 const field=$('#delete-word');
 field.oninput=()=>$('.confirm-delete').disabled=field.value!=='DELETE';
 field.focus()
}
async function confirmDesign(code){
 const c=cardFor(code),confirmation=$('#delete-word')?.value;
 if(confirmation!=='DELETE')return;
 const reply=await api('remove-design',{code,confirmation,revision:c.revision});
 Object.assign(c,reply);closeSheet();chosenCard=code;dashboard();tell('Template removed. Your link and QR stay the same.')
}
const sectionInfo={
 collection:['Collection','Use the same category for a manual item and an Instagram, YouTube, LinkedIn or Facebook post.'],
 offer:['Offer banner','Add an optional end date. Offers end at midnight in India.'],
 products:['Products','Add photos, variants, prices and categories without a social link.'],
 posts:['Social posts','YouTube, Instagram, LinkedIn and Facebook'],
 about:['About','Tell your story in the Profile tab.'],
 articles:['Articles','Share writing or press coverage.'],
 services:['Services','Explain the work you offer.'],
 faq:['Questions','Answer common questions.'],
 links:['Business links','Add booking and PDF brochure links. Website and reviews are under Contact.'],
 week:['Opening hours','India time. Leave both times blank for a closed day. An earlier closing time means the following day.'],
 map:['Map','Enter an address or paste a Google Maps link. A full address helps visitors using a short link.'],
 callback:['Callback form','Visitors can leave a phone number and a note. You can read them under Enquiries for 30 days.'],

};
const extended=['sections',...Object.keys(sectionInfo).filter(k=>!['about','posts','articles'].includes(k))];
const capFor=()=>plans[active.plan]?.cap||0;
function initBuilder(){
 const order=Object.keys(sectionInfo).filter(k=>k!=='collection');
 if(active.plan!=='business')order.splice(2,2,'about','posts');
 work.sections=[...new Set([...(work.sections||[]),...order].map(k=>k==='products'?'posts':k))].filter(k=>active.plan!=='connect'||k!=='posts');
 for(const k of ['products','faq','services','hidden'])work[k]??=[];
}
function sectionsPanel(){
 const pieces=work.sections.map((k,i)=>{
  const mixed=k==='posts',off=work.hidden.includes(k)&&(!mixed||!capFor()||work.hidden.includes('products'));
  const tool=mixed?'collection':k==='about'?'profile':k;
  const size=Array.isArray(work[k])?' · '+(work[k].length+(mixed?work.products.length:0)):'';
  const control=(s,a,h)=>'<button type="button" title="'+h+'" aria-label="'+h+' '+sectionInfo[mixed?'collection':k][0]+'" data-go="'+a+'" class="tiny">'+s+'</button>';
  return '<div class="section-item'+(off?' disabled-section':'')+'" draggable="true" data-piece="'+i+'"><span class="grip">⠿</span>'+
  btn(sectionInfo[mixed?'collection':k][0]+size,'tab:'+tool,'plain part-name')+
  control(off?'Show':'Hide','visibility:'+(mixed?'collection':k),off?'Show':'Hide')+
  control('↑','shift:'+i+':-1','Move up')+control('↓','shift:'+i+':1','Move down')+'</div>'
 }).join('');
 return '<div id="pieces">'+pieces+'</div>'
}
function setting(path,label,value,len=120,kind='text',attrs=''){
 const tail=' data-field="'+path+'" maxlength="'+len+'" '+attrs;
 return '<label>'+label+(kind==='area'?'<textarea'+tail+'>'+esc(value)+'</textarea>':'<input type="'+kind+'"'+tail+' value="'+esc(value)+'">')+'</label>'
}
function goodsForm(){
 const cap=capFor();
 if(active.plan==='connect')return '';
 if(!cap)return '<div class="upgrade"><h3>'+esc(planName(active.plan))+'</h3><p>This card includes social posts and articles. Use Showcase for a catalogue or Business for quote requests.</p>'+btn('Edit social posts','tab:posts','wide')+'</div>';
 const rows=work.products;
 if(entryIndex===null)return setting('collection','Section heading',work.collection||work.store_title,65)+
  '<div class="between"><b>'+rows.length+' / '+cap+' products</b>'+btn('Add product','newGoods','primary','plus')+'</div><label class="upload-btn">Add multiple photos<input type="file" multiple accept="image/jpeg,image/png,image/webp" data-batch="all"></label><small>JPG, PNG or WebP · up to 20 MB each. File names become editable product names.</small>'+
  '<input type="search" id="filterGoods" aria-label="Find products" placeholder="Find by name, code or category">'+
  '<div id="goodsList">'+rows.map((p,i)=>'<button class="goods-row" data-go="goods:'+i+'"><span><b>'+esc(p.name||'Untitled')+'</b><small>'+esc(['#'+p.sku,p.category,p.hidden?'Hidden':p.badge].filter(Boolean).join(' · '))+'</small></span>'+icon('edit')+'</button>').join('')+'</div>';
 const i=entryIndex,p=rows[i],path='products.'+i+'.';
 const f=(k,label,l,t,extra)=>setting(path+k,label,p[k],l,t,extra);
 return btn('All products','tab:products','link','back')+
 '<div class="between"><b>Product '+(i+1)+'</b>'+btn(p.hidden?'Show product':'Hide product','hideGoods:'+i)+'</div>'+
 f('name','Product name',110)+f('sku','Product code · letters, numbers, - or _',24)+
 (p.image||p.url?.startsWith('https://')?'<img class="goods-photo" alt="Product preview" '+(p.image?'data-picture="'+esc(p.image)+'"':'src="'+esc(p.url)+'"')+'>'+btn('Clear photo','clearGoods','plain'):'')+
 '<label class="upload-btn">Upload photo<input type="file" accept="image/jpeg,image/png,image/webp" data-batch="one"></label>'+
 (!p.image?f('url','Or HTTPS image link',1500,'url'):'')+
 '<div class="two">'+f('price','Price ₹',11,'text','inputmode="decimal"')+f('mrp','Original ₹',11,'text','inputmode="decimal"')+'</div><small>Leave price empty for “Price on request”.</small>'+
 '<label>Badge<select data-field="'+path+'badge">'+['','New','Bestseller','Limited','Offer','Sold out'].map(x=>'<option value="'+x+'" '+(p.badge===x?'selected':'')+'>'+(x||'None')+'</option>').join('')+'</select></label>'+
 categoryFields(p,i)+f('details','Description',500,'area')+
 '<div class="between"><b>Options</b>'+btn('Add variant','variant','link','plus')+'</div>'+
 p.variants.map((v,j)=>'<div class="variant">'+setting(path+'variants.'+j+'.name','Name or size',v.name,40)+setting(path+'variants.'+j+'.price','Price ₹',v.price,11,'text','inputmode="decimal"')+btn('×','deleteVariant:'+j,'tiny')+'</div>').join('')+
 btn('Done with product','finishGoods','primary wide')+btn('Remove product','deleteBlock:'+i,'plain remove')
}
function drawBuilder(){
 const [title,hint]=sectionInfo[section]||['Sections','Drag sections or use the arrows. Hidden sections stay in your draft.'];
 $('#panel-title').textContent=title;
 $('#panel-title').hidden=!!$('#desk-editor')&&title===$('.workspace-main h1')?.textContent;
 let body='';
 if(section==='sections')body=sectionsPanel();
 if(section==='collection')body=collectionPanel();
 if(section==='map')body=fields.contact.filter(([k])=>['address','map_url'].includes(k)).map(a=>input(a)).join('')+
   btn(work.hidden.includes('map')?'Show map':'Hide map','visibility:map','wide','pin');
 if(section==='products')body=btn('All items','tab:collection','link','back');
 if(section==='week')body=weekPanel();
 if(section==='callback')body=btn(work.callback?'Turn off callback form':'Enable callback form','toggleCallback','primary wide');
 if(section==='products')body+=goodsForm();
 if(section==='offer')body=setting('offer','Offer text',work.offer,150)+setting('offer_end','Last day',work.offer_end,10,'date');
 if(section==='links')body=setting('booking','Booking link',work.booking,1500,'url')+setting('brochure','PDF brochure link',work.brochure,1500,'url')+btn('Website & reviews','tab:contact','link');
 if(['services','faq'].includes(section)){
  const faq=section==='faq';
  body=work[section].map((row,i)=>'<div class="stack entry">'+setting(section+'.'+i+'.title',faq?'Question':'Service',row.title)+setting(section+'.'+i+'.details',faq?'Answer':'Description',row.details,450,'area')+btn('Remove','deleteBlock:'+i,'plain remove')+'</div>').join('')+btn(faq?'Add question':'Add service','newBlock','wide','plus')
 }
 $('#form').innerHTML='<div class="stack"><p>'+esc(hint)+'</p>'+body+(section==='sections'||$('#desk-editor')?'':btn('Manage sections','tab:sections','link','back'))+'</div>';
 $('#form').scrollTop=0;
 const pic=$('[data-picture]');
 const local=pic&&photoPreviews.get(work.products[entryIndex]);
 if(local)pic.src=local;
 else if(pic)fetch(new URL('photo/'+active.code+'/'+pic.dataset.picture,base)).then(r=>r.json()).then(r=>{if(r.src)pic.src=r.src}).catch(()=>{});
 const search=$('#filterGoods');
 if(search)search.oninput=()=>document.querySelectorAll('.goods-row').forEach(x=>x.hidden=!x.textContent.toLowerCase().includes(search.value.toLowerCase()));
 for(const item of document.querySelectorAll('[data-piece]')){
  item.ondragstart=e=>e.dataTransfer.setData('application/x-kallah-section',item.dataset.piece);
  item.ondragover=e=>e.preventDefault();
  item.ondrop=e=>{e.preventDefault();const id=e.dataTransfer.getData('application/x-kallah-section');if(/^\d$/.test(id))shiftPiece(+id,+item.dataset.piece)}
 }
}
function shiftPiece(i,j){
 if(i<0||j<0||i>=work.sections.length||j>=work.sections.length)return;
 work.sections.splice(j,0,...work.sections.splice(i,1));changed();showFields()
}
function makeProduct(name=''){
 let n=1;const taken=new Set(work.products.map(p=>p.sku.toUpperCase()));
 while(taken.has('P'+String(n).padStart(3,'0')))n++;
 const selected=new URLSearchParams($('#design')?.contentWindow?.location.search||'');
 return {name,sku:'P'+String(n).padStart(3,'0'),category:selected.get('category')||'',subcategory:selected.get('subcategory')||'',details:'',price:'',mrp:'',badge:'',variants:[],image:'',url:'',hidden:false}
}
function addPhotos(el){
 if(photoWork||!el.files?.length||!capFor())return;
 const files=Array.from(el.files),one=el.dataset.batch==='one',row=one?work.products[entryIndex]:null;
 if(!one&&files.length+work.products.length>capFor())return tell('Choose fewer photos to stay within your product limit.');
 const c=active;
 photoWork=(async()=>{
  for(const [i,file] of files.entries()){
   if(c!==active)break;
   $('#state').textContent='Photo '+(i+1)+' / '+files.length;
   const data=await compress(file,'profile_url');
   const result=await api('product-image',{code:c.code,profile_url:data.profile_url});
   if(row){row.image=result.image;row.url='';photoPreviews.set(row,data.profile_url)}
   else work.products.push({...makeProduct(file.name.replace(/\.[^.]+$/,'').slice(0,110)),image:result.image});
   changed()
  }
 })().catch(fail).finally(()=>{photoWork=null;if(c===active&&section==='products')showFields();if(!dirty)$('#state').textContent='Saved'})
}
async function builderAction(action){
 const [a,id,n]=action.split(':');
 if(a==='seeThemes'){$('#designs').scrollIntoView({behavior:studioBehavior()});return}
 if(a==='startPlan'){if(me.pending){await api('cancel');me.pending=false}purchase();checkout.plan=id;checkout.years=plans[id].years;checkout.theme=id==='connect'?'t007':'t001';offers();return}
 if(a==='task'){
  if(['profile','contact','collection','articles','callback'].includes(n))return manageHere(id,n);
  if(!n){active=cardFor(id);return confirmRelease()}
  if(n==='view'){active=cardFor(id);return fullView()}
  editor(id);
  editAt(n);
  return
 }
 if(a==='size'){const narrow=$('.canvas').classList.toggle('narrow');$('[data-go="size"]').textContent=narrow?'Desktop':'Phone';return}
 if(a==='toggleCallback'){work.callback=!work.callback;if(work.callback)work.hidden=work.hidden.filter(k=>k!=='callback')}
 else if(a==='weekSwitch')work.week=work.week?.length?[]:dayNames.map((day,i)=>i===6?{start:'',end:''}:{start:'09:00',end:'18:00'});
 else if(a==='copyWeek'){for(let i=1;i<5;i++)work.week[i]={...work.week[0]}}
 else if(a==='dayOff')work.week[+id]={start:'',end:''};
 else if(a==='shift')return shiftPiece(+id,+id+Number(n));
 else if(a==='visibility'){
  if(id==='collection'){
   const keys=capFor()?['products','posts']:['posts'],off=keys.every(k=>work.hidden.includes(k));
   work.hidden=work.hidden.filter(k=>!keys.includes(k));
   if(!off)work.hidden.push(...keys)
  }else work.hidden=work.hidden.includes(id)?work.hidden.filter(k=>k!==id):[...work.hidden,id]
 }else if(a==='goods')return editAt('products','',+id);
 else if(a==='newGoods'){
  if(work.products.length>=capFor())return tell('This plan’s product limit is reached.');
  entryIndex=work.products.push(makeProduct())-1
 }else if(a==='finishGoods'){await save();return editAt($('#desk-editor')?'collection':'products')}
 else if(a==='hideGoods')work.products[id].hidden=!work.products[id].hidden;
 else if(a==='clearGoods'){work.products[entryIndex].image='';work.products[entryIndex].url=''}
 else if(a==='variant'){
  const choices=work.products[entryIndex].variants;
  if(choices.length>=12)return tell('Up to 12 variants per product.');
  choices.push({name:'',price:''})
 }else if(a==='deleteVariant')work.products[entryIndex].variants.splice(+id,1);
 else if(a==='newBlock'){
  if(work[section].length>=20)return tell('Up to 20 entries.');
  work[section].push({title:'',details:''})
 }else if(a==='deleteBlock'){
  if(!confirm('Remove this entry from your draft?'))return;
  work[section].splice(+id,1);entryIndex=null
 }else return;
 changed();showFields();
 if(a==='newBlock'||a==='variant')$('#form').scrollTop=$('#form').scrollHeight
}

async function loadStats(){
 if(!me?.logged||!me.cards.length)return;
 try{
  const stats=(await api('activity')).cards;
  if(currentScreen!=='dashboard')return;
  document.querySelectorAll('[data-stats]').forEach(host=>{
   const code=host.dataset.stats, s=stats[code];
   if(!s)return;
   host.innerHTML=[['Views',s.opens],['Call taps',s.calls],['Saves',s.saves],['Message taps',s.composers]].map(([k,v])=>'<span><b>'+v+'</b>'+k+'</span>').join('')+btn('Enquiries · '+(s.callbacks||0),'inbox:'+code,'link','news')
  })
 }catch{for(const host of document.querySelectorAll('[data-stats]'))host.innerHTML=btn('Enquiries','inbox:'+host.dataset.stats,'link','news')}
}
async function inbox(code,ref=''){
 if(ref&&!confirm('Delete this callback request?'))return;
 const data=await api(ref?'dismiss':'inbox',{code,ref});
 ownerPanel('Enquiries',code,'inbox','<small>'+esc(cardFor(code).data.name)+' · Most recent 100 requests from the last 30 days.</small>'+
 (data.requests.length?data.requests.map(row=>'<article class="inquiry"><small>'+day(row.created)+'</small><b>'+esc(row.name||'Callback')+'</b><p>'+esc(row.note)+'</p><div class="between"><a class="btn" href="tel:+91'+row.phone+'">'+row.phone+'</a>'+btn('Delete','inbox:'+code+':'+row.ref,'plain remove')+'</div></article>').join(''):'<p>No callback requests yet.</p>'+btn('Callback settings','callbackSettings:'+code,'primary')));
 if(ref)loadStats()
}
const dayNames=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'];
function weekPanel(){
 return btn(work.week?.length?'Remove weekly schedule':'Set opening hours','weekSwitch','wide')+
 (work.week?.length?btn('Copy Monday to weekdays','copyWeek','link')+work.week.map((d,i)=>'<div><b>'+dayNames[i]+'</b><div class="two">'+setting('week.'+i+'.start','Opens',d.start,5,'time')+setting('week.'+i+'.end','Closes',d.end,5,'time')+'</div>'+btn('Closed','dayOff:'+i,'plain')+'</div>').join(''):'')
}
function poster(code){
 const c=cardFor(code),canvas=document.createElement('canvas'),ctx=canvas.getContext('2d');
 canvas.width=1200;canvas.height=1500;
 const colour=$('#qrColour').value;
 ctx.fillStyle=colour;ctx.fillRect(0,0,1200,1500);ctx.textAlign='center';
 function line(t,y,f,w=1040){ctx.fillStyle='white';ctx.font='bold '+f+'px DM, sans-serif';ctx.fillText(t,600,y,w)}
 line(c.data.name||'KALLAH VCard',140,76);line('Scan to connect',238,48);
 const bits=qrMatrix(c.permanent),unit=Math.floor(1000/(bits.length+8)),size=unit*(bits.length+8);
 const origin=(1200-size)/2;
 ctx.fillStyle='white';ctx.fillRect(origin,300,size,size);
 ctx.fillStyle=colour;
 bits.forEach((row,i)=>row.forEach((on,j)=>{if(on)ctx.fillRect(origin+(j+4)*unit,300+(i+4)*unit,unit,unit)}));
 line(c.permanent.replace(/^https:\/\//,''),1355,42);line('KALLAH VCard   /   DEV preview',1440,26);
 const a=document.createElement('a');a.download='KALLAH-DEV-'+code+'-poster.png';a.href=canvas.toDataURL();a.click()
}

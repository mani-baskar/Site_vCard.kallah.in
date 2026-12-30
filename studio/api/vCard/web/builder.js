'use strict';
// The studio and the checkout use the same plan metadata supplied by the service.
const photoPreviews=new WeakMap();
const plans=launch.plans,planName=k=>k==='individual'?'Individual (legacy)':cap(k);
function planCards(){
 return '<div class="plan-row">'+Object.entries(plans).map(([k,v])=>
  '<button class="plan-card" data-go="startPlan:'+k+'"><span>'+cap(k)+icon('arrow')+'</span><strong>₹'+v.price+' <small>/ '+(v.years===2?'2 years':'year')+'</small></strong><small>'+v.copy+'</small></button>').join('')+'</div>'
}
document.addEventListener('click',event=>{
 const anchor=event.target.closest('.jumpbar a');
 if(!anchor)return;
 event.preventDefault();document.getElementById(anchor.hash.slice(1))?.scrollIntoView({behavior:'smooth'})
});
function welcome(){
 const sample=id=>'<button class="sample" data-go="look:'+id+'" aria-label="Preview '+esc(theme(id).title[0])+'">'+avatar(theme(id))+'</button>';
 return '<section class="landing"><div class="pitch"><div class="overline">KALLAH &nbsp; / &nbsp; DIGITAL VISITING CARDS</div>'+
 '<h1>One scan.<br><em>Your whole world.</em></h1><p>Share your contact, show your work and take quote requests from one card. Keep the same QR as your business grows.</p>'+
 '<div class="cta">'+btn('Create my card','purchase','mint','next')+btn('See designs','seeThemes','ghost','theme')+'</div></div>'+
 '<div class="deck">'+sample('t001')+sample('t007')+sample('t021')+'</div></section>'+
 '<nav class="jumpbar"><a href="#designs">Designs</a><a href="#how">How it works</a><a href="#plans">Plans</a></nav>'+
 '<h2 class="topic" id="designs">Find your look</h2>'
}
function guide(){
 return '<section class="how" id="how"><h2>From a design to a living card</h2><div class="plan-row">'+
 ['Pick a theme|Start with one of 21 designs. Switch later without retyping your details.','Make it yours|Add your logo, social posts and articles. Choose which sections appear first.','Share one QR|Use the same visiting ID across your stand, keychain and digital profile.'].map((s,i)=>'<article><span>0'+(i+1)+'</span><h3>'+s.split('|')[0]+'</h3><p>'+s.split('|')[1]+'</p></article>').join('')+'</div></section>'+
 '<section class="how" id="plans"><h2>Choose a plan</h2><p>All designs, social embeds and articles included. DEV prices include tax. No payment is taken.</p>'+planCards()+'</section>'
}
function planChoices(){
 const o=checkout,t=theme(o.theme);
 $('#offers').innerHTML='<div class="feature">'+avatar(t)+'<div><h3>'+esc(t.title[0])+'</h3><small>All designs included</small></div></div>'+
 (o.purpose==='alias'?'<p>One-time add-on for '+esc(o.code)+'</p>':'<div class="plan-list">'+Object.entries(plans).map(([k,v])=>'<button type="button" class="option" aria-pressed="'+(o.plan===k)+'" data-go="plan:'+k+'"><span><b>'+cap(k)+'</b><small>'+v.copy+'</small></span><strong>₹'+v.price+'<small>'+v.years+' year'+(v.years>1?'s':'')+'</small></strong></button>').join('')+'</div>');
 totals()
}
function homeBoard(){
 themeFor='';active=null;dirty=false;
 const url=new URL('dashboard',base);if(location.hash.startsWith('#shop'))url.hash=location.hash;history.replaceState(null,'',url);
 const live=me.cards.filter(c=>c.expires*1000>Date.now()).length;
 screen('dashboard','<div class="wrap studio-home"><div class="dash-title"><div><div class="overline">WORKSPACE</div><h1>My cards</h1><p>'+live+' live · '+(me.cards.length-live)+' offline or in draft</p></div>'+btn('Browse designs','browse','','theme')+'</div><div class="card-list">'+
 me.cards.map(c=>{
  const d=c.data,on=c.expires*1000>Date.now(),pending=c.revision!==c.published_revision;
  const status=on?(pending?'Live · Draft changes':'Live'):c.expires?'Expired':'Draft';
  const steps=[['Profile','profile',d.name&&!d.defaults?.includes('name')],['Contact','contact',['phone','email','whatsapp'].some(k=>d[k]&&!d.defaults?.includes(k))],['Artwork','photo',d.logo_url||d.banner_url||d.profile_url],['Publish','',on]];
  const done=steps.filter(x=>x[2]).length;
  return '<article class="owner"><div class="snapshot">'+avatar(theme(d.theme))+'<small>Design · '+esc(d.theme.toUpperCase())+'</small></div>'+
  '<div class="owner-body"><div class="between"><small>'+esc(label(c))+' · '+(c.channel==='stand'?'Stand':'Online')+'</small><span class="tag '+(on?'live':'')+'">'+status+'</span></div>'+
  '<h2>'+esc(d.name||'Untitled card')+'</h2><p>/'+esc(c.slug||c.code)+' &nbsp; · &nbsp; '+(c.expires?'Ends '+day(c.expires):'Term starts at publication')+'</p>'+
  '<div class="card-counts"><span><b>'+d.posts.length+'</b> Posts</span><span><b>'+d.articles.length+'</b> Articles</span>'+(plans[c.plan]?.cap?'<span><b>'+(d.products?.length||0)+'</b> Products</span>':'')+'</div>'+
  (c.first_publish?'<div class="owner-stats" data-stats="'+esc(c.code)+'"></div>':'')+
  '<details class="steps-board" '+(!on?'open':'')+'><summary>Setup checklist · '+done+'/4</summary><div>'+steps.map(([s,k,v])=>btn(s,'task:'+c.code+':'+k,v?'checked':'',v?'check':'next')).join('')+'</div></details>'+
  '<div class="cta">'+btn('Edit card','edit:'+c.code,'primary','edit')+(on?'<a class="btn" target="_blank" rel="noopener" href="'+esc(c.address)+'">See card '+icon('arrow')+'</a>':btn('Preview','task:'+c.code+':view','','preview'))+btn('Share & QR','share:'+c.code,'','link')+btn('Themes','themes:'+c.code,'plain','theme')+'</div></div></article>'
 }).join('')+'<button class="new-card" data-go="purchase">'+icon('plus')+' Create a new card</button></div></div>')
}
const sectionInfo={
 offer:['Offer banner','Add an optional end date. Offers end at midnight in India.'],
 products:['Products','Add photos, variants, prices and categories without a social link.'],
 posts:['Social posts','YouTube, Instagram, LinkedIn and Facebook'],
 about:['About','Tell your story in the Profile tab.'],
 articles:['Articles','Share writing or press coverage.'],
 services:['Services','Explain the work you offer.'],
 faq:['Questions','Answer common questions.'],
 links:['Business links','Add booking and PDF brochure links. Website and reviews are under Contact.'],
 week:['Opening hours','India time. Leave both times blank for a closed day. An earlier closing time means the following day.'],
 callback:['Callback form','Visitors can leave a phone number and a note. You can read them under Enquiries for 30 days.'],

};
const extended=['sections',...Object.keys(sectionInfo).filter(k=>!['about','posts','articles'].includes(k))];
const capFor=()=>plans[active.plan]?.cap||0;
function initBuilder(){
 const order=Object.keys(sectionInfo);
 if(active.plan!=='business')order.splice(2,2,'about','posts');
 work.sections=[...new Set([...(work.sections||[]),...order])];
 for(const k of ['products','faq','services','hidden'])work[k]??=[];
}
function sectionsPanel(){
 const pieces=work.sections.map((k,i)=>{
  const off=work.hidden.includes(k),locked=k==='products'&&!capFor();
  const size=Array.isArray(work[k])?' · '+work[k].length:'';
  const control=(s,a,h)=>'<button type="button" title="'+h+'" aria-label="'+h+' '+sectionInfo[k][0]+'" data-go="'+a+'" class="tiny">'+s+'</button>';
  return '<div class="section-item'+(off?' disabled-section':'')+'" draggable="true" data-piece="'+i+'"><span class="grip">⠿</span>'+
  btn(sectionInfo[k][0]+size,'tab:'+(k==='about'?'profile':k),'plain part-name')+
  (locked?'<small>Plan</small>':control(off?'Show':'Hide','visibility:'+k,off?'Show':'Hide'))+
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
 if(!cap)return '<div class="upgrade"><h3>'+esc(planName(active.plan))+'</h3><p>This card includes social posts and articles. Use Showcase for a catalogue or Business for quote requests.</p>'+btn('Edit social posts','tab:posts','wide')+'</div>';
 const rows=work.products;
 if(entryIndex===null)return setting('store_title','Catalogue title',work.store_title,65)+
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
 f('category','Category',50,'text','list="categories"')+'<datalist id="categories">'+categoryOptions([...new Set(rows.map(x=>x.category).filter(Boolean))])+'</datalist>'+
 f('subcategory','Subcategory',50)+f('details','Description',500,'area')+
 '<div class="between"><b>Options</b>'+btn('Add variant','variant','link','plus')+'</div>'+
 p.variants.map((v,j)=>'<div class="variant">'+setting(path+'variants.'+j+'.name','Name or size',v.name,40)+setting(path+'variants.'+j+'.price','Price ₹',v.price,11,'text','inputmode="decimal"')+btn('×','deleteVariant:'+j,'tiny')+'</div>').join('')+
 btn('Done with product','finishGoods','primary wide')+btn('Remove product','deleteBlock:'+i,'plain remove')
}
function drawBuilder(){
 const [title,hint]=sectionInfo[section]||['Sections','Drag sections or use the arrows. Hidden sections stay in your draft.'];
 $('#panel-title').textContent=title;
 let body='';
 if(section==='sections')body=sectionsPanel();
 if(section==='week')body=weekPanel();
 if(section==='callback')body=btn(work.callback?'Turn off callback form':'Enable callback form','toggleCallback','primary wide');
 if(section==='products')body=goodsForm();
 if(section==='offer')body=setting('offer','Offer text',work.offer,150)+setting('offer_end','Last day',work.offer_end,10,'date');
 if(section==='links')body=setting('booking','Booking link',work.booking,1500,'url')+setting('brochure','PDF brochure link',work.brochure,1500,'url')+btn('Website & reviews','tab:contact','link');
 if(['services','faq'].includes(section)){
  const faq=section==='faq';
  body=work[section].map((row,i)=>'<div class="stack entry">'+setting(section+'.'+i+'.title',faq?'Question':'Service',row.title)+setting(section+'.'+i+'.details',faq?'Answer':'Description',row.details,450,'area')+btn('Remove','deleteBlock:'+i,'plain remove')+'</div>').join('')+btn(faq?'Add question':'Add service','newBlock','wide','plus')
 }
 $('#form').innerHTML='<div class="stack"><p>'+esc(hint)+'</p>'+body+(section==='sections'?'':btn('Manage sections','tab:sections','link','back'))+'</div>';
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
 return {name,sku:'P'+String(n).padStart(3,'0'),category:'',subcategory:'',details:'',price:'',mrp:'',badge:'',variants:[],image:'',url:'',hidden:false}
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
 if(a==='seeThemes'){$('#designs').scrollIntoView({behavior:'smooth'});return}
 if(a==='startPlan'){if(me.pending){await api('cancel');me.pending=false}purchase();checkout.plan=id;checkout.years=plans[id].years;checkout.theme=id==='connect'?'t007':'t001';offers();return}
 if(a==='task'){
  editor(id);
  if(n==='view')return fullView();
  if(n)editAt(n);else confirmRelease();
  return
 }
 if(a==='size'){const narrow=$('.canvas').classList.toggle('narrow');$('[data-go="size"]').textContent=narrow?'Desktop':'Phone';return}
 if(a==='toggleCallback'){work.callback=!work.callback;if(work.callback)work.hidden=work.hidden.filter(k=>k!=='callback')}
 else if(a==='weekSwitch')work.week=work.week?.length?[]:dayNames.map((day,i)=>i===6?{start:'',end:''}:{start:'09:00',end:'18:00'});
 else if(a==='copyWeek'){for(let i=1;i<5;i++)work.week[i]={...work.week[0]}}
 else if(a==='dayOff')work.week[+id]={start:'',end:''};
 else if(a==='shift')return shiftPiece(+id,+id+Number(n));
 else if(a==='visibility'){
  work.hidden=work.hidden.includes(id)?work.hidden.filter(k=>k!==id):[...work.hidden,id]
 }else if(a==='goods')return editAt('products','',+id);
 else if(a==='newGoods'){
  if(work.products.length>=capFor())return tell('This plan’s product limit is reached.');
  entryIndex=work.products.push(makeProduct())-1
 }else if(a==='finishGoods'){await save();return editAt('products')}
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
 modal('Enquiries','<small>'+esc(cardFor(code).data.name)+' · Most recent 100 requests from the last 30 days.</small>'+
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

'use strict';
const fields={
 profile:[['name','Display name','Your name or business'],['headline','What you do','Doctor · YouTuber'],['company','Company or organisation'],['location','City or locality'],['about','About you','What should a visitor know?', 'textarea']],
 contact:[['phone','Public call number'],['whatsapp','WhatsApp number'],['email','Email address'],['website','Website','https://'],['address','Address'],['hours','Business or visiting hours'],['map_url','Directions','https://'],['google_business_url','Google Business Profile','https://'],['review_url','Google review link','https://']],
 meta:[['meta_title','Page title','Browser tab and sharing title'],['meta_description','Description','A short introduction for search and sharing','textarea'],['meta_keywords','Keywords','Separate keywords with commas']],
 social:['instagram','facebook','youtube','linkedin','github','telegram','snapchat','x','threads','pinterest','sharechat','behance','spotify','whatsapp_channel','whatsapp'].map(k=>[k,({whatsapp_channel:'WhatsApp channel',whatsapp:'WhatsApp link',github:'GitHub',youtube:'YouTube',linkedin:'LinkedIn',sharechat:'ShareChat'})[k]||cap(k),'https://'])
};
const groups={colour:['Theme colour','theme','Choose a shade for this design. The header, buttons and footer update together.'],meta:['Meta information','news','Optional. Leave blank to use the name, headline and introduction on your card.'],profile:['Profile','user','Start with how you want people to recognise you.'],contact:['Contact','link','Only add details you want to make public. Your sign-in number stays private.'],photo:['Photos','photo','Choose JPG, PNG or WebP files. Images are compressed on this device before saving.'],social:['Social links','social','Only the platforms you fill in will appear.'],posts:['Posts','theme','Paste individual YouTube, Instagram, Facebook or LinkedIn post links.'],articles:['Articles','news','Add a headline and a link to your press coverage or writing.']};
let work,dirty=false,version=0,delay,problem='',inProgress=null;
function dashboard(){homeBoard();revealStudio();loadStats()}
document.addEventListener('keydown',event=>{
 if(event.key!=='Escape'||sheet.open)return;
 const trigger=document.querySelector('.rail.expanded .nav-trigger,.workspace-nav.expanded .nav-trigger');
 if(trigger){trigger.click();trigger.focus({preventScroll:true})}
});
function shareCard(code){
 const c=cardFor(code);
 ownerPanel('Share & QR',code,'share','<small>'+esc(c.code)+' · '+(c.live?'Printed QR always uses your visiting ID.':'Your card is private until you publish.')+'</small>'+qrArt(c.permanent)+
 '<p>'+esc(c.address)+'</p><div class="two">'+btn('Copy link','copy:'+code)+btn('Save QR','qr:'+code,'primary')+'</div>'+
 '<label>Poster colour<select id="qrColour"><option value="#062e2e">Forest</option><option value="#1a2952">Midnight</option><option value="#681645">Berry</option><option value="#111111">Black</option></select></label>'+btn('Download QR poster · PNG','poster:'+code,'wide')+
 (c.expires*1000>Date.now()?'<a class="btn" href="https://wa.me/?text='+encodeURIComponent(c.data.name+' '+c.address)+'" target="_blank" rel="noopener">Share on WhatsApp</a>':'')+
 (!c.slug?btn('Add a custom link · ₹100 once','alias:'+code,'link'):'<small>Custom link enabled · No recurring link fee</small>')+'<small>For DEV testing only. Use production QR codes for customer stands.</small>')
}
function input([key,title,hint='',type='text'],src=work,path=key){
 const tag=type==='textarea'?'textarea':'input';
 return '<label>'+esc(title)+'<'+tag+' class="'+(isExample(path)?'example':'')+'" data-field="'+esc(path)+'" placeholder="'+esc(hint)+'" maxlength="'+({meta_title:100,meta_description:300,meta_keywords:200,name:90,about:1500,address:350,email:254,details:700,title:180,category:50,number:3}[key]||(hint==='https://'?1500:140))+'" '+(tag==='input'?'value="'+esc(src[key])+'"'+(key==='number'?' inputmode="numeric"':'')+'>':'>'+esc(src[key])+'</textarea>')+'</label>'
}
function categoryNames(parent){
 const nested=parent!==undefined;
 const entries=work.posts.concat(work.products||[]);
 const rows=nested?entries.filter(p=>p.category?.trim()===parent):entries;
 return [...new Set(rows.map(p=>(p[nested?'subcategory':'category']||'').trim()).filter(Boolean))]
}
function editCategory(all,old,parent){
 const nested=parent!==undefined,key=nested?'subcategory':'category';
 const noun=nested?'subcategory':'category';
 const rows=all?[]:['posts','products'].flatMap(source=>(work[source]||[]).map((p,i)=>({source,p,i})))
  .filter(({p})=>(p[key]||'').trim()===old&&(!nested||p.category.trim()===parent));
 if(!all&&!rows.length)return tell('The categories changed. Select the category again.');
 const label=all?(work.all_title||'All'):old;
 const hint=all?'This tab shows every item.':(nested?esc(parent)+' · ':'')+'Renames this '+noun+' for '+rows.length+(rows.length===1?' item.':' items.');
 modal('Rename '+noun,'<label>'+(nested?'Subcategory':'Category')+' title<input id="category-name" maxlength="50" value="'+esc(label)+'"></label><small>'+hint+'</small>'+
       '<button type="button" class="primary" id="rename-category">Rename</button>');
 const box=$('#category-name');
 const rename=$('#rename-category');
 const validate=()=>{
  const title=box.value.trim();
  const taken=categoryNames(parent).filter(t=>all||t!==old);
  if(!all)taken.push(nested?'All':work.all_title||'All');
  const warning=!title?'Enter a '+noun+' title.':taken.some(t=>t.toLowerCase()===title.toLowerCase())&&title!==label?'This '+noun+' already exists. Choose another title.':'';
  $('#sheet [role=alert]').textContent=warning;
  rename.disabled=!!warning||title===label
 };
 box.oninput=validate;
 box.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();rename.click()}};
 rename.onclick=()=>{
  const title=box.value.trim();
  if(all){work.all_title=title;markEdited('all_title')}
  else for(const {p,source,i} of rows){p[key]=title;markEdited(source+'.'+i+'.'+key)}
  // Keep the editor on the renamed branch when the saved preview reloads.
  const frame=$('#design')?.contentWindow;
  if(frame&&!all&&frame.location.pathname.includes('/draft/')){
   const url=new URL(frame.location.href);
   if(url.searchParams.get(key)===old&&(!nested||url.searchParams.get('category')===parent)){
    url.searchParams.set(key,title);
    frame.history.replaceState(frame.history.state,'',url.href)
   }
  }
  closeSheet();
  if(!$('#inspector').hidden&&['posts','collection','products'].includes(section))showFields();
  changed();save().catch(fail)
 };
 validate();box.focus();box.select()
}
// An inline list stays inside the inspector on narrow screens. Free text creates a category.
function categoryFields(obj,i){
 const field=(key,caption,hint)=>{
  const path=section+'.'+i+'.'+key,child=key==='subcategory',disabled=child&&!obj.category?.trim();
  const id='pick-'+section+'-'+i+'-'+key;
  return '<div class="cat-choose"><label for="'+id+'">'+caption+'</label><div class="cat-input">'+
   '<input type="text" maxlength="50" autocomplete="off" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="'+id+'-options" id="'+id+'" class="'+(isExample(path)?'example':'')+'" data-field="'+path+'" value="'+esc(obj[key])+'" placeholder="'+hint+'" '+(disabled?'disabled':'')+'>'+
   '<button type="button" aria-label="Choose '+key+'" tabindex="-1" '+(disabled?'disabled':'')+'>'+icon('down')+'</button></div>'+
   '<div class="cat-options" id="'+id+'-options" role="listbox" aria-label="'+caption+'" hidden></div></div>'
 };
 return '<div class="category-pair">'+field('category','Category','Choose or type a new category')+
  field('subcategory','Subcategory (optional)','Choose or type a subcategory')+'</div>'
}
function updateCategoryFields(){
 const tools=$('#rename-groups');
 if(tools)tools.innerHTML=renameTools()
}
function bindCategories(form){
 let open=null;
 function close(){
  if(!open)return;
  open.setAttribute('aria-expanded','false');open.removeAttribute('aria-activedescendant');
  open.closest('.cat-choose').querySelector('[role=listbox]').hidden=true;open=null
 }
 function draw(field,filter){
  if(field.disabled)return;
  if(open!==field)close();
  const [key,n,type]=field.dataset.field.split('.'),child=type==='subcategory';
  const parent=work[key][n].category?.trim(),value=field.value.trim();
  const all=categoryNames(child?parent:undefined);
  const values=all.filter(v=>!filter||v.toLowerCase().includes(value.toLowerCase())).sort((a,b)=>a.localeCompare(b));
  if(value&&!all.includes(value))values.push(value);
  const list=field.closest('.cat-choose').querySelector('[role=listbox]');
  list.replaceChildren();
  for(const name of values){
   const item=document.createElement('div');
   item.role='option';item.id=list.id+'-'+list.childElementCount;item.dataset.value=name;
   item.textContent=(!all.includes(name)?'Use “'+name+'”':name);
   item.setAttribute('aria-selected',String(name===value));list.append(item)
  }
  if(!values.length)list.textContent=child?'Type to add a subcategory':'Type to add a category';
  list.hidden=false;open=field;field.setAttribute('aria-expanded','true');field.removeAttribute('aria-activedescendant');
  list.scrollTop=0
 }
 function choose(item){
  const field=open;
  field.value=item.dataset.value;
  field.dispatchEvent(new Event('input',{bubbles:true}));
  field.dispatchEvent(new Event('change',{bubbles:true}));field.focus({preventScroll:true});close()
 }
 form.addEventListener('pointerdown',e=>{if(e.target.closest('.cat-options,.cat-input button')&&e.pointerType==='mouse')e.preventDefault()});
 form.addEventListener('click',e=>{
  const button=e.target.closest('.cat-input button'),option=e.target.closest('.cat-options [role=option]');
  if(option&&open)return choose(option);
  if(button){
   const field=button.parentElement.querySelector('input');
   if(open===field)return close();
   field.focus();return draw(field,false)
  }
  if(e.target.matches('.cat-input input'))return draw(e.target,false);
  close()
 });
 form.addEventListener('focusout',e=>{if(open===e.target)setTimeout(()=>{if(e.target===open&&!e.target.closest('.cat-choose').contains(document.activeElement))close()},160)});
 form.addEventListener('input',e=>{if(e.target.matches('.cat-input input'))draw(e.target,true)});
 form.addEventListener('keydown',e=>{
  if(!e.target.matches('.cat-input input'))return;
  const f=e.target;
  if(e.key==='Escape'||e.key==='Tab'){close();return}
  if(e.key==='Enter'&&open){
   e.preventDefault();
   const item=document.getElementById(f.getAttribute('aria-activedescendant'));
   if(item)choose(item);else close();
   return
  }
  if(!['ArrowDown','ArrowUp'].includes(e.key))return;
  e.preventDefault();if(!open)draw(f,false);
  const entries=[...f.closest('.cat-choose').querySelectorAll('[role=option]')];
  if(!entries.length)return;
  const at=entries.findIndex(x=>x.id===f.getAttribute('aria-activedescendant'));
  const item=entries[(at<0?(e.key==='ArrowDown'?0:entries.length-1):at+(e.key==='ArrowDown'?1:-1)+entries.length)%entries.length];
  for(const row of entries)row.classList.toggle('active',item===row);
  f.setAttribute('aria-activedescendant',item.id);item.scrollIntoView({block:'nearest'})
 })
}
function renameTools(){
 const names=categoryNames();
 const parents=[work.all_title||'All',...names].map((name,i)=>btn(name,'category:'+i,'plain','edit')).join('');
 const children=names.map((parent,i)=>{
  const nested=categoryNames(parent);
  if(!nested.length)return '';
  return '<div><strong>'+esc(parent)+'</strong>'+nested.map((name,j)=>btn(name,'subcategory:'+i+'-'+j,'plain','edit')).join('')+'</div>'
 }).join('');
 return '<div>'+parents+'</div>'+children
}
function entries(){
 const posts=section==='posts',biz=active.plan==='business';
 let html=posts&&entryIndex===null?input(['collection','Section heading',biz?'Products':'My work']):'';
 if(posts){

  if(entryIndex===null&&work.posts.length)html+='<details class="category-tools"><summary>Rename categories &amp; subcategories</summary><div id="rename-groups">'+renameTools()+'</div></details>'
 }
 return html+work[section].map((obj,i)=>{
 if(entryIndex!==null&&entryIndex!==i)return '';
 const field=(...a)=>input(a,obj,section+'.'+i+'.'+a[0]);
 return '<div class="entry stack"><div class="between"><strong>'+(posts?('Post'):'Article')+' '+(i+1)+'</strong>'+btn('Remove','remove:'+i,'plain remove')+'</div>'+
 field('title',posts?('Post title'):'Headline')+field('url',posts?'Post link or embed code':'Article link','https://')+
 (posts?categoryFields(obj,i,biz)+(biz?field('number','Product no.','007')+field('details','Product details','Sizes, materials or custom options','textarea'):''):'')+'</div>'
 }).join('')+btn(posts?('Add post'):'Add article','add','wide','plus')
}
let focusPath='', entryIndex=null, guides={}, pendingRefresh=false;
const slots={
 banner_url:['Cover',1800,175000], accent_url:['Story image',1200,85000],
 logo_url:['Logo',600,47000], profile_url:['Portrait',900,74000], footer_url:['Footer image',1200,80000]
};
const brandChoices=[
 ['Orange','#e96919'],['Ruby','#a12942'],['Rose','#f4bac9'],['Amber','#f4be40'],
 ['Jade','#08624d'],['Ocean','#1957ad'],['Plum','#632b75'],['Slate','#202b3d']
];
let originalGuides={}, brandInfo=null, brandTimer, originalColour='';
function colourTools(){
 const chosen=work.theme_color||'', current=chosen||originalColour||'#303450';
 return '<div class="swatches">'+brandChoices.map(([label,hex])=>
  '<button type="button" data-go="colour:'+hex+'" aria-pressed="'+(hex===chosen)+'" style="--swatch:'+hex+'"><i></i>'+label+'</button>').join('')+
  '</div><div class="custom-brand"><label>Custom colour<input id="brand-picker" type="color" value="'+current+'"></label>'+
  '<label>Hex code<input id="brand-hex" spellcheck="false" autocomplete="off" maxlength="7" value="'+current.toUpperCase()+'"></label></div>'+
  '<div class="between"><small id="brand-state" role="status">'+(chosen?'Custom palette':'Original palette')+'</small>'+btn('Reset colours','resetColour','link')+'</div>'+
  '<section class="brand-help"><strong>Match your images</strong><p>Your photos stay as they are. Download a reference and colour-matched prompt for each image. In Google Gemini or ChatGPT, attach the reference first, then add your photo or describe what you want. Upload the result here.</p>'+
  btn('Get image prompts','tab:photo','wide','photo')+'</section>'
}
function drawColour(){
 const doc=$('#design')?.contentDocument,style=doc?.getElementById('brand-style');
 const value=work.theme_color||'';
 const dot=$('[data-go="tab:colour"]');
 if(dot)dot.style.setProperty('--brand-dot',value||originalColour||'#666');
 if(!style)return;
 if(!value)style.textContent='';
 else if(brandInfo?.colour===value)style.textContent=brandInfo.css;
 else if(!style.textContent.includes('--bg:'+value+';')){
  const [r,g,b]=value.slice(1).match(/../g).map(h=>parseInt(h,16));
  const fg=(r*299+g*587+b*114)>138000?'#111':'#fff';
  style.textContent=':root{--bg:'+value+';--fg:'+fg+'}#card header{background:var(--bg);color:var(--fg)}'
 }
}
function combineGuides(){
 guides={};
 if(!work.theme_color||brandInfo?.colour===work.theme_color){
  for(const [id,g] of Object.entries(originalGuides))
   guides[id]={...g,...(work.theme_color?brandInfo.slots[id]:{})}
 }
 if(section==='photo'&&!$('#inspector').hidden&&!photoWork)showFields()
}
function loadColour(){
 clearTimeout(brandTimer);
 const card=work, value=work.theme_color;
 brandInfo=null;
 drawColour();combineGuides();
 if(!value)return;
 brandTimer=setTimeout(async()=>{
  try{
   const response=await fetch(new URL('palette/'+card.theme+'/'+value.slice(1),base));
   if(!response.ok)throw Error();
   const data=await response.json();
   if(card!==work||work.theme_color!==value||currentScreen!=='editor')return;
   brandInfo={colour:value,...data};
   drawColour();combineGuides()
  }catch{
   if(card===work&&work.theme_color===value&&currentScreen==='editor'){
    tell('Could not load matching prompts. Retry from Images.');
    if(section==='photo'&&!$('#inspector').hidden)$('#form').innerHTML=btn('Retry image prompts','reloadColour','wide')
   }
  }
 },220)
}
function chooseColour(value){
 if(value&&!/^#[a-f0-9]{6}$/.test(value))return;
 const hex=$('#brand-hex'),picker=$('#brand-picker');
 if(hex){
  const shown=value||originalColour||'#303450';
  hex.removeAttribute('aria-invalid');
  if(document.activeElement!==hex||!value)hex.value=shown.toUpperCase();
  picker.value=shown;
  $('#brand-state').textContent=value?'Custom palette':'Original palette';
  document.querySelectorAll('.swatches button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.go==='colour:'+value)))
 }
 if((work.theme_color||'')===value)return;
 work.theme_color=value;markEdited('theme_color');
 loadColour();changed()
}

// Read a pasted snippet in an inert template. Only a recognised post URL ever leaves it.
function importedPost(text){
 if(!text||text.length>100000)return '';
 let value=text.trim().replace(/\\([/:<>"'])/g,'$1');
 if(value.includes('<')){
  const temp=document.createElement('template');
  temp.innerHTML=value;
  const nodes=temp.content.querySelectorAll('iframe[src],blockquote[data-instgrm-permalink],.fb-post[data-href],.fb-video[data-href]');
  if(nodes.length!==1)return '';
  const el=nodes[0];
  value=(el.getAttribute('src')||el.dataset.instgrmPermalink||el.dataset.href||'').trim()
 }
 if(value.startsWith('//'))value='https:'+value;
 if(!/^https:\/\//i.test(value)||/[\s<>"\\]/.test(value))return '';
 const ref=post(value);
 if(!ref)return '';
 const url=new URL(value);
 if(ref.key==='linkedin'&&url.pathname.startsWith('/embed/'))return ref.src;
 if(ref.key==='instagram')return ref.href+(ref.href.includes('/reel/')?'?utm_source=ig_embed':'');
 if(ref.key==='youtube'&&url.pathname.startsWith('/shorts/'))
  return 'https://www.youtube.com/shorts/'+new URL(ref.href).searchParams.get('v');
 if(ref.key==='youtube'&&url.pathname.startsWith('/embed/')){
  const target=new URL(ref.src);
  if(!url.hostname.endsWith('youtube-nocookie.com'))target.hostname='www.youtube.com';
  for(const k of ['autoplay','mute','playsinline'])target.searchParams.set(k,'1');
  return target.href
 }
 if(ref.key==='facebook'&&url.pathname.startsWith('/plugins/')){
  const target=new URL(ref.src);
  if(target.pathname.endsWith('video.php')){
   target.searchParams.set('autoplay','true');target.searchParams.set('show_text','false')
  }
  return target.href
 }
 return ref.href
}
// Resolve only newly edited /p/ links, using this owner's saved draft.
// Unavailable, photo and carousel links stay exactly as posted.
const verifyPosts=new WeakSet();
async function inspectInstagram(card,entry){
 const match=/^https:\/\/www\.instagram\.com\/p\/([\w-]{3,64})\/$/.exec(entry.url);
 if(!match||!verifyPosts.delete(entry))return;
 const url=entry.url, number=entry.number;
 try{
  const r=await fetch(new URL('meta/video/draft/'+card.code+'/p'+number,base),{cache:'no-store'});
  if(!r.ok)return;
  const info=await r.json();
  const index=work.posts.indexOf(entry);
  if(index<0||active!==card||!$('#form')||entry.number!==number||
     entry.url!==url||info.post!==url||info.kind!=='video'||
     info.canonical!=='https://www.instagram.com/reel/'+match[1]+'/?utm_source=ig_embed')return;
  entry.url=info.canonical;
  const field=$('#form [data-field="posts.'+index+'.url"]');
  if(field)field.value=entry.url;
  changed()
 }catch{/* Public media may be unavailable. Keep the original post. */}
}


function postField(el){return /^posts\.\d+\.url$/.test(el.dataset.field||'')}
function replacePost(el,text){
 const url=importedPost(text);
 if(!url){
  tell('Paste one public Instagram, YouTube, Facebook or LinkedIn post or embed.');
  el.value=work.posts[el.dataset.field.split('.')[1]].url;
  return
 }
 el.value=url;el.dispatchEvent(new Event('input',{bubbles:true}))
}

const exampleHint='<small class="legend">Gold marks an editable example</small>';
function editor(code){
 active=cardFor(code);work=structuredClone(active.data);initBuilder();
 clearTimeout(brandTimer);originalGuides={};brandInfo=null;originalColour='';
 dirty=pendingRefresh=false;version++;problem='';guides={};focusPath='';entryIndex=null;
 const biz=active.plan==='business';
 const group=(name,items)=>'<div class="nav-set"><small class="nav-label">'+name+'</small>'+items.map(([k,title,img])=>btn(title,k==='themes'?'themes:'+code:'tab:'+k,'plain',img)).join('')+'</div>';
 const connect=active.plan==='connect';
 const menu=group('Design',[['themes','Themes','theme'],['sections','Sections','cards'],['colour','Colours',''],['photo','Logo & cover','photo']])+
  group('Business',[['profile','Profile','user'],['contact','Contact','link'],['map','Map','pin'],['social','Social links','social']])+
  group('Content',[...(connect?[]:[['collection','Collection','box'],['posts','Social posts','social']]),
   ...(capFor()?[['products','Products','theme']]:[]),['articles','Articles','news'],['services','Services','cards'],['faq','Questions','news']])+
  group('Visits',[['week','Hours','clock'],['callback','Callbacks','call'],['links','Links','link'],['offer','Offer','news'],['meta','Page details','edit']]);
 screen('editor','<div class="workbench">'+
   '<div class="editbar">'+btn('My cards','home','plain','back')+
   '<b>'+esc(active.code)+'</b><span class="mode">'+esc(planName(active.plan))+'</span>'+
   '<div id="state" role="status">Saved</div>'+btn('Phone','size','desktop')+btn('Save','save','')+btn('Preview','preview','','preview')+btn('Publish','release','primary')+'</div>'+
   '<div class="editor"><nav class="rail" aria-label="Editing tools">'+btn('Menu','menu','nav-trigger','menu')+'<div class="nav-list">'+menu+'</div></nav>'+
   '<div class="canvas"><div class="coach">'+icon('edit')+(connect?'<span>Select an item on your card to edit it. Use Sections to change the order or hide a section.</span>':'<span>Tap a category to filter. Tap the selected name to rename it. Select a photo, link or '+(biz?'product':'post')+' to change it.</span>')+'</div>'+
   '<iframe id="design" title="Edit your card" allow="autoplay; fullscreen"></iframe></div>'+
   '<aside id="inspector" aria-label="Edit selection" hidden><div class="between panelbar"><h2 id="panel-title"></h2>'+btn('Done','done','primary')+'</div>'+
   '<div id="form"></div></aside></div><p id="problem" role="alert"></p></div>');
 bindFields();
 refreshCard();
 editAt('sections');
 loadColour();
 const current=work;
 fetch(new URL('artwork/'+work.theme,base)).then(async r=>{
  if(!r.ok)throw Error('Reference files unavailable');
  const data=await r.json();
  if(current!==work||currentScreen!=='editor')return;
  originalGuides=data.slots;
  originalColour=originalGuides.banner_url.text.match(/#[0-9a-f]{6}/i)?.[0]||'';
  for(const ref of Object.values(originalGuides))ref.src=data.images[ref.file];
  if(section==='colour'&&!work.theme_color&&$('#brand-picker')&&!$('#brand-hex').matches(':focus'))chooseColour('');
  drawColour();combineGuides()
 }).catch(()=>{if(current===work)tell('Image guides unavailable. Reopen the editor to retry.')});
}
function bindFields(){
 const form=$('#form');
 bindCategories(form);
 form.onpaste=e=>{
  if(!postField(e.target))return;
  const text=e.clipboardData?.getData('text/plain');
  if(!text||(!text.includes('<')&&!/^(?:https:)?\/\//i.test(text.trim())))return;
  e.preventDefault();replacePost(e.target,text)
 };
 form.onchange=e=>{
  const el=e.target;
  if(el.dataset.image)upload(el);
  if(el.dataset.batch)addPhotos(el);
  if(/^posts[.]\d+[.](?:category|subcategory)$/.test(el.dataset.field||''))updateCategoryFields();
  if(el.id==='brand-hex'&&el.hasAttribute('aria-invalid')){chooseColour(work.theme_color||'');el.value=(work.theme_color||originalColour||'#303450').toUpperCase()}
  if(postField(el)&&el.value){
   const url=importedPost(el.value);
   if(url&&url!==el.value)replacePost(el,url)
  }
 };
 form.oninput=e=>{
  const el=e.target,k=el.dataset.field;
  if(el.id==='brand-picker')return chooseColour(el.value);
  if(el.id==='brand-hex'){
   const value=el.value.trim().replace(/^#/,'').toLowerCase();
   if(/^[0-9a-f]{6}$/.test(value))chooseColour('#'+value);
   else{el.setAttribute('aria-invalid','true');$('#brand-state').textContent='Enter six hex digits'}
   return
  }
  if(postField(el)&&el.value.includes('<'))return replacePost(el,el.value);
  if(e.target.dataset.frame)return frameInput(e.target);
  if(!k)return;
  const keys=k.split('.'),last=keys.pop();let src=work;
  for(const n of keys)src=src[n];
  if(postField(el))verifyPosts.add(src);
  const previous=src[last];src[last]=e.target.value;markEdited(k);
  if(k==='collection')work.store_title='';
  if(last==='category'&&el.closest('.category-pair')){
   const child=el.closest('.category-pair').querySelector('[data-field$=".subcategory"]');
   child.disabled=child.nextElementSibling.disabled=!el.value.trim();
   if(src.subcategory&&previous?.trim()!==el.value.trim()){
    src.subcategory='';child.value='';child.classList.remove('example');markEdited(child.dataset.field)
   }
  }
  e.target.classList.remove('example');liveText(k,e.target.value);changed()
 };
}
function closeTools(){
 $('#inspector').hidden=true;$('#form').replaceChildren();
 document.querySelectorAll('.rail .on').forEach(el=>el.classList.remove('on'));
 focusPath='';entryIndex=null;
}
function editAt(tab,path='',index=null){
 if(active.plan==='connect'&&['collection','products','posts'].includes(tab))return;
 section=tab;focusPath=path;entryIndex=index;
 $('#inspector').hidden=false;
 showFields();
 const field=path&&$('#form [data-field="'+CSS.escape(path)+'"]');
 if(field){field.focus({preventScroll:true});field.select()}
}
function showFields(){
 const biz=active.plan==='business', group=groups[section];
 document.querySelectorAll('.rail button,.desk-tabs button').forEach(b=>b.classList.toggle('on',b.dataset.go==='tab:'+section));
 if($('#desk-editor'))$('#desk-editor').dataset.section=section;
 if(extended.includes(section))return drawBuilder();
 $('#panel-title').textContent=section==='posts'?'Social posts':group[0];
 const full=section==='colour'||section==='photo'||section==='posts'||section==='articles';
 let items=full?[]:fields[section].filter(a=>!focusPath||a[0]===focusPath.split('.').pop());
 let content=section==='colour'?colourTools():section==='photo'?photos():full?entries():items.map(a=>section==='social'?input(a,work.social,'social.'+a[0]):input(a)).join('');
 if(section==='posts')content=btn('All items','tab:collection','link','back')+content;
 const hint=active.plan==='connect'&&section==='social'?'Add links to your profiles. Use Articles for your writing. Embedded posts are available from Showcase.':section==='posts'?(biz?'Choose or type a category and optional subcategory. Product numbers stay the same for quotes.':'Enter a category, optional subcategory and public post link. Visitors can share the selected group.'):group[2];
 $('#form').innerHTML='<div class="stack">'+(!focusPath&&section!=='photo'?'<p>'+esc(hint)+'</p>':'')+
  (section!=='photo'&&content.includes('class="example"')?exampleHint:'')+content+
  (focusPath||entryIndex!==null?btn('All '+$('#panel-title').textContent.toLowerCase(),'tab:'+section,'link','back'):'')+'</div>';
 $('#form').scrollTop=0
}
function photos(){
 if(work.theme_color&&!brandInfo)return '<small>Matching prompts to '+esc(work.theme_color.toUpperCase())+'…</small>'+btn('Reload prompts','reloadColour','wide');
 const themeTag=work.theme_color?'<div class="palette-note"><i style="background:'+esc(work.theme_color)+'"></i>Prompt palette · '+esc(work.theme_color.toUpperCase())+'</div>':'';
 if(!focusPath||!slots[focusPath]){
  return themeTag+'<p>Only this design changes. Choose a position to replace its image or get the original and AI prompt.</p>'+
   Object.keys(slots).map(k=>{
    const g=guides[k],url=work[k]||(isExample(k)&&g?.original?g.src:'');
    const sample=url&&!work[k];
    return '<button class="part" data-go="image:'+k+'">'+(url?'<img alt="" src="'+esc(url)+'">':icon('plus'))+
     '<span>'+esc(g?.label||slots[k][0])+'<small>'+(sample?'Theme original':url?'Your image':'Add image')+'</small></span>'+icon('next')+'</button>'
   }).join('')
 }
 const k=focusPath,g=guides[k],src=work[k]||(g?.original&&isExample(k)?g.src:'');
 const frame=work.framing?.[k]||{x:50,y:50,fit:['footer_url','logo_url'].includes(k)?'contain':'cover'};
 const name=g?.label||slots[k][0];
 return themeTag+'<div class="between"><strong>'+esc(name)+'</strong><small>'+esc(g?g.width+' × '+g.height+' px':'')+'</small></div>'+
  '<div class="upload">'+(src?'<img alt="Current '+esc(name)+'" src="'+esc(src)+'">':'')+
   (g?'<div class="asset-actions"><a class="btn" download="'+work.theme+'-'+g.file+'" href="'+g.src+'">↓ Image</a>'+
   '<a class="btn" download="'+work.theme+'-'+g.prompt+'" href="data:text/plain;charset=utf-8,'+encodeURIComponent(g.text)+'">↓ Prompt</a></div>'+
   btn('AI · Theme reference','reference:'+k,'ai-help','spark'):'<small>Loading reference…</small>')+
   '<label class="btn primary">'+icon('photo')+(src?'Replace image':'Upload image')+
   '<input type="file" aria-label="'+esc(name)+'" accept="image/jpeg,image/png,image/webp" data-image="'+k+'"></label>'+
   (k==='logo_url'?'<small>Your uploaded logo also becomes the tab icon.</small>':'')+
   (src?'<div class="framing"><label>Fit<select data-frame="fit"><option value="cover" '+(frame.fit==='cover'?'selected':'')+'>Fill area</option><option value="contain" '+(frame.fit==='contain'?'selected':'')+'>Show whole image</option></select></label>'+
    ['x','y'].map((a,i)=>'<label>'+(i?'Vertical focus':'Horizontal focus')+'<input type="range" min="0" max="100" value="'+frame[a]+'" data-frame="'+a+'"></label>').join('')+'</div>':'')+
   '<div class="between">'+(src?btn('Remove','clear:'+k,'plain remove'):'')+btn('Reset to theme','restore:'+k,'link')+'</div></div>'
}
function reference(k){
 const g=guides[k];if(!g)return;
 modal('AI · Theme reference','<div class="guide stack"><strong>'+esc(g.label||slots[k][0])+' · '+(g.original?'Theme original':'Colour reference')+'</strong>'+
  '<img src="'+g.src+'" alt="Original reference"><p>'+esc(g.placement)+'</p>'+
  '<small>Attach the reference first in ChatGPT or Gemini. '+(work.theme_color&&k!=='logo_url'?'Describe what you want or attach a photo.':'Add your own image second.')+' Paste the prompt, then upload the result here.</small>'+
  '<details><summary>Read prompt</summary><p>'+esc(g.text)+'</p></details>'+btn('Copy prompt','copyPrompt:'+k,'primary','link')+'</div>')
}
function frameInput(input){
 const k=focusPath;if(!slots[k])return;
 const value=q=>$('#form [data-frame="'+q+'"]').value;
 const options={x:Number(value('x')),y:Number(value('y')),fit:value('fit')};
 (work.framing??={})[k]=options;
 const img=$('#design').contentDocument?.querySelector('[data-slot="'+k+'"]');
 if(img){img.style.objectFit=options.fit;img.style.objectPosition=options.x+'% '+options.y+'%'}
 changed()
}
function updateSlot(k,restore){
 if(!slots[k])return;
 work[k]='';markEdited(k);
 if(k==='logo_url')work.favicon='';
 if(work.framing)delete work.framing[k];
 if(restore)work.defaults.push(k);
 showFields();changed()
}

function changed(){
 dirty=true;version++;$('#state').textContent='Unsaved';clearTimeout(delay);
 delay=setTimeout(()=>save().catch(()=>{}),1050)
}
const isExample=path=>work.defaults?.includes(path);
function markEdited(path){
 work.defaults=(work.defaults||[]).filter(k=>k!==path);
 if(path.startsWith('social.')&&!isExample('social.skip.'+path.split('.')[1]))work.defaults.push('social.skip.'+path.split('.')[1]);
 const group=path.split('.')[0];
 if(['articles','posts'].includes(group)&&!isExample(group+'.edited'))work.defaults.push(group+'.edited')
}
function deleteEntry(index){
 work[section].splice(index,1);
 markEdited(section);
 work.defaults=work.defaults.flatMap(path=>{
  const [group,n,key]=path.split('.');
  if(group!==section||!key||Number(n)<index)return [path];
  return Number(n)===index?[]:[group+'.'+(Number(n)-1)+'.'+key]
 });
 entryIndex=null;focusPath='';showFields();changed()
}

async function compress(file,path){
 if(!file||!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>20*1024*1024)throw Error('PHOTO');
 const img=await createImageBitmap(file).catch(()=>{throw Error('PHOTO')});
 try{
  const [,size,budget]=slots[path];
  if(!img.width||!img.height||img.width*img.height>65000000)throw Error('PHOTO');
  const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d');
  function draw(scale,icon=false){
   const w=Math.max(1,Math.round(img.width*scale)),h=Math.max(1,Math.round(img.height*scale));
   canvas.width=icon?64:w;canvas.height=icon?64:h;
   ctx.imageSmoothingQuality='high';
   ctx.drawImage(img,Math.floor((canvas.width-w)/2),Math.floor((canvas.height-h)/2),w,h)
  }
  const max=Math.max(img.width,img.height);
  let scale=Math.min(size/max,1),url;
  for(let attempt=0;attempt<8;attempt++){
   draw(scale);
   url=canvas.toDataURL('image/webp',Math.max(.64,.88-attempt*.055));
   if(!url.startsWith('data:image/webp;'))throw Error('PHOTO');
   if(url.length*0.75<budget)break;
   scale*=.85
  }
  if(url.length*.75>=budget)throw Error('PHOTO');
  const patch={[path]:url};
  if(path==='logo_url'){draw(64/max,true);patch.favicon=canvas.toDataURL('image/png')}
  return patch
 }finally{img.close()}
}
let photoWork=null;
function upload(input){
 if(!input.files[0]||photoWork)return;
 const path=input.dataset.image,c=active;
 $('#state').textContent='Optimising…';
 photoWork=compress(input.files[0],path).then(patch=>{
  if(c!==active)return;
  Object.assign(work,patch);markEdited(path);if(work.framing)delete work.framing[path];
  if(!$('#inspector').hidden)showFields();changed();
  tell(slots[path][0]+' · '+Math.ceil(work[path].length*.75/1024)+' KB')
 }).catch(e=>{$('#state').textContent=dirty?'Unsaved':'Saved';fail(e)}).finally(()=>{photoWork=null})
}
const textNodes={name:'h1,.details h2',headline:'.role',company:'.identity .company,.practice>strong',about:'.about',location:'.local',collection:'.menu-title'};
function liveText(key,value,skip=null){
 const doc=$('#design')?.contentDocument;
 if(!doc||!textNodes[key])return;
 for(const el of doc.querySelectorAll(textNodes[key])){
  if(el===skip)continue;
  const svgs=[...el.children].filter(x=>x.tagName.toLowerCase()==='svg');
  el.replaceChildren(...svgs.slice(0,1),doc.createTextNode(value),...svgs.slice(1))
 }
}
function typeOnCard(doc,el,key){
 if(doc.querySelector('.in-place'))return;
 closeTools();
 const value=work[key]||'', input=doc.createElement(key==='about'?'textarea':'input');
 input.className='in-place';input.value=value;
 input.setAttribute('aria-label',key==='collection'?'Section heading':key);
 input.maxLength=({name:90,about:1500,address:350})[key]||140;
 el.replaceChildren(input);
 const resize=()=>{
  if(input.tagName==='TEXTAREA'){input.style.height='auto';input.style.height=input.scrollHeight+4+'px'}
 };
 const change=()=>{
  work[key]=input.value;markEdited(key);liveText(key,input.value,el);
  resize();changed()
 };
 input.oninput=change;
 const previous=isExample(key);
 input.onkeydown=e=>{
  e.stopPropagation();
  if(e.key==='Escape'){
   input.value=value;change();if(previous)work.defaults.push(key);
   input.blur()
  }else if(e.key==='Enter'&&(key!=='about'||!e.shiftKey)){
   e.preventDefault();input.blur()
  }
 };
 input.onblur=()=>{
  if(!el.isConnected)return;
  el.textContent=work[key]||'Edit '+key;
  if(dirty)save().catch(fail);
  else if(pendingRefresh||!inProgress)refreshCard()
 };
 resize();input.focus({preventScroll:true});input.select()
}
function prepareCanvas(frame,scroll){
 const doc=frame.contentDocument;
 if(!doc?.querySelector('#card h1')||doc.body.dataset.editable)return;
 drawColour();
 doc.body.dataset.editable='1';frame.contentWindow.scrollTo(0,scroll);
 const style=doc.createElement('style');
 const mapping={'h1':'name','.identity .role':'headline','.identity .company':'company','.practice>strong':'company','.local':'location','.about':'about',
 '.menu-title':'collection','.dial':'phone','.save-contact':'phone','.quick .btn:not(.jump)':'whatsapp',
 '.details h2':'name','.details .line':'address','.details a':'map_url','.reach .btn':'whatsapp'};
 const hot=Object.keys(mapping).concat(['.tabs [data-category]','.sub-tabs [data-subcategory]','[data-slot]','.tile','.networks .social','.reading-link','.profile-link']).join(',');
 style.textContent=':is('+hot+'):hover:not(:has(:is('+hot+'):hover)){cursor:pointer;outline:2px dashed #8667ef;outline-offset:-2px} .tile iframe,.kc-map iframe{pointer-events:none} [data-edit-section]{cursor:pointer} [data-edit-section]:hover{outline:2px dashed #8667ef;outline-offset:-2px} #card header{cursor:pointer} #card .in-place{display:block;width:100%;min-width:4ch;min-height:1.3em;box-sizing:border-box;outline:2px solid #8864ea;outline-offset:3px;border:0;border-radius:2px;background:#a58eff30;color:inherit;padding:0;font:inherit;text-align:inherit;letter-spacing:inherit;text-transform:inherit;resize:vertical} #card :has(>.in-place){cursor:text;min-width:min(90%,220px)} #card :is(.local,.role):has(>.in-place){display:flex;flex:1} #card textarea.in-place{min-height:3em} #card .identity h1:hover,#card .about:hover{cursor:text}';
 // The phone search layout normally hides the heading while an input contains text.
 style.textContent+='#card .feed-heading .menu-title:has(>.in-place){display:flex!important;flex:1;min-width:0} #card .feed-heading:has(.in-place) .lookup{display:none} #card .menu-title>.in-place{max-width:100%;font-size:clamp(18px,5vw,34px)}';
 doc.head.append(style);
 doc.addEventListener('click',e=>{
  if(e.target.closest('.in-place,.tools,.jump'))return;
  const area=e.target.closest('[data-edit-section]');
  if(area){
   e.preventDefault();e.stopImmediatePropagation();
   return editAt(area.dataset.editSection)
  }
  const line=e.target.closest('[data-contact]');
  if(line){
   e.preventDefault();e.stopImmediatePropagation();
   return editAt(line.dataset.contact==='location'?'profile':'contact',line.dataset.contact)
  }
  const goods=e.target.closest('.kc-item,.kc-product');
  if(goods){
   e.preventDefault();e.stopImmediatePropagation();
   const n=work.products.findIndex(x=>x.sku.toUpperCase()===goods.dataset.sku);
   return editAt('products','',n<0?null:n)
  }
  // The background layer sits behind the identity, so hit-test its actual bounds.
  const el=e.target.closest(hot);
  if(!el&&!e.target.closest('header'))return;
  if(el?.matches('[data-category],[data-subcategory]')&&
     (el.getAttribute('aria-pressed')!=='true'||el.dataset.subcategory===''))return;
  e.preventDefault();e.stopImmediatePropagation();
  if(!el){
   const img=[...doc.querySelectorAll('header .landscape [data-slot]')].find(node=>{
    const b=node.getBoundingClientRect();
    return e.clientX>=b.left&&e.clientX<b.right&&e.clientY>=b.top&&e.clientY<b.bottom
   });
   return editAt('photo',img?.dataset.slot||'banner_url')
  }
  if(el.matches('.tabs [data-category]'))return editCategory(el.dataset.category==='all',el.dataset.title);
  if(el.matches('.sub-tabs [data-subcategory]'))return editCategory(false,el.dataset.subcategory,el.dataset.parent);
  if(el.dataset.slot)return editAt('photo',el.dataset.slot);
  if(el.matches('.social'))return editAt('social','social.'+el.dataset.platform);
  if(el.matches('.tile,.reading-link')){
   const posts=el.matches('.tile'),tab=posts?'posts':'articles';
   const i=work[tab].findIndex(x=>posts?('p'+x.number===el.dataset.item):x.url===el.getAttribute('href')||x.url===el.href);
   return i<0?editAt(tab):editAt(tab,tab+'.'+i+'.title',i)
  }
  if(el.matches('.profile-link')&&[work.booking,work.brochure].includes(el.getAttribute('href')))return editAt('links');
  if(el.matches('.profile-link'))return editAt('contact',['google_business_url','review_url','website'].find(x=>work[x]===el.href||work[x]===el.getAttribute('href'))||'website');
  let path=mapping[Object.keys(mapping).find(k=>el.matches(k))];
  if(el.matches('.details .line')){
   path=work.hours&&el.textContent.includes(work.hours)?'hours':work.address?'address':'location'
  }
  if(textNodes[path]||['hours','address'].includes(path))return typeOnCard(doc,el,path);
  editAt('contact',path==='whatsapp'?'':path)
 },true)
}
addEventListener('message',event=>{
 const frame=$('#design');
 if(!frame||event.origin!==location.origin||event.source!==frame.contentWindow||event.data!=='vcard:ready')return;
 prepareCanvas(frame,Number(frame.dataset.scroll)||0)
});
function refreshCard(){
 const frame=$('#design');if(!frame)return;
 if(frame.contentDocument?.querySelector('.in-place')){pendingRefresh=true;return}
 pendingRefresh=false;
 const scroll=frame.contentWindow?.scrollY||0;
 frame.dataset.scroll=String(scroll);
 frame.onload=()=>prepareCanvas(frame,scroll);
 const url=new URL('draft/'+active.code,base);
 url.searchParams.set('r',active.revision);
 const selected=new URLSearchParams(frame.contentWindow.location.search);
 for(const key of ['category','subcategory','collection','group'])if(selected.get(key))url.searchParams.set(key,selected.get(key));
 frame.src=url.href
}

async function save(){
 if(photoWork)await photoWork;
 clearTimeout(delay);
 if(inProgress)await inProgress;
 if(!dirty)return;
 if(new TextEncoder().encode(JSON.stringify(work)).length>895000){
  $('#problem').textContent='The card is too large. Remove a photo or shorten your posts before saving.';throw Error('SIZE')
 }
 const v=version;const c=active;$('#state').textContent='Saving…';
 inProgress=api('save',{data:work,code:c.code,revision:c.revision}).then(fresh=>{
  Object.assign(c,fresh);
  if(v===version){
   fresh.data.posts.forEach((post,i)=>{
    if(post.url===work.posts[i].url)return;
    work.posts[i].url=post.url;
    const field=$('#form [data-field="posts.'+i+'.url"]');
    if(field&&field!==document.activeElement)field.value=post.url
   });
   dirty=false;$('#state').textContent='Saved';refreshCard();
   for(const row of work.posts)if(verifyPosts.has(row))inspectInstagram(c,row)
  }
  problem='';$('#problem').textContent=''
 }).catch(e=>{
  problem=errors[e.message]||'Could not save this draft.';$('#state').textContent='Unsaved';$('#problem').textContent=problem;
  throw e
 }).finally(()=>inProgress=null);
 await inProgress;
 if(dirty)return save()
}
addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue=''}});
async function selectTheme(id){
 history.replaceState(null,'',location.pathname);
 if(!themeFor){gallery();scrollTo(0,beforeView);purchase(id);checkout.plan=previewPlan;checkout.years=plans[previewPlan].years;offers();return}
 const c=cardFor(themeFor);
 const result=await api('design',{code:c.code,theme:id,revision:c.revision});
 Object.assign(c,result);closeSheet();editor(c.code)
}
function confirmRelease(){
 const c=active;
 modal('Publish your card?','<div class="feature">'+avatar(theme(c.data.theme))+'<div><h3>'+esc(c.data.name||'Untitled card')+'</h3><small>'+esc(label(c))+'</small></div></div><p>'+esc(c.address)+'</p>'+
 '<div class="summary">'+(c.first_publish?'Your updated card replaces the current version. Your expiry stays '+day(c.expires)+'.':'Your '+c.years+'-year term starts when you publish. Until then, only you can preview this draft.')+'</div><small>Your public details will be visible to DEV preview visitors.</small>'+(c.data.defaults?.some(k=>!k.endsWith('.edited')&&!k.startsWith('social.skip.')&&k!=='social.new')?'<small class="legend">Sample details remain. Check the highlighted fields before publishing.':'<small>All changes saved.')+'</small>'+btn('Publish now','publish','primary','check'))
}
async function handle(action){
 const [a,id]=action.split(':');
 const menu=document.querySelector('.rail,.workspace-nav');
 if(a==='shareDemo')return shareDemo(id);
 if(a==='copyDemo'){
  const box=$('#shared-design');
  try{await navigator.clipboard.writeText(box.value);closeSheet();tell('Design link copied · '+cap(previewPlan))}
  catch{box.focus();box.select();tell('Select and copy this link.')}
  return
 }
 if(a==='nativeDemo'){
  try{await navigator.share({url:$('#shared-design').value})}catch(e){if(e.name!=='AbortError')throw e}return
 }
 if(a==='menu'){
  const open=menu.classList.toggle('expanded');
  menu.querySelector('.nav-trigger').setAttribute('aria-expanded',String(open));
  if(open){menu.scrollTop=0;if(menu.classList.contains('workspace-nav'))menu.scrollIntoView({block:'nearest'})}
  return
 }
 if(menu&&menu.classList.contains('expanded')){
  menu.classList.remove('expanded');menu.querySelector('.nav-trigger').setAttribute('aria-expanded','false')
 }
 if(currentScreen==='dashboard'&&$('#desk-editor')&&
   ['home','share','activity','inbox','browse','edit','task','themes','qrshop','purchase','logout','release','save','deleteDesign'].includes(a))await save();
 if(a==='deleteDesign')return removeDesign(id);
 if(a==='confirmDesign')return confirmDesign(id);
 if(a==='activity')return seeActivity(id);
 if(a==='qrshop'){location.hash='shop';return}
 if(a==='postItem')return editAt('posts','',Number(id));
 if(a==='addPost'){editAt('posts');return handle('add')}
 if(a==='startGoods'){editAt('products');return builderAction('newGoods')}
 if(a==='inbox')return inbox(id,action.split(':')[2]);
 if(a==='callbackSettings'){closeSheet();return manageHere(id,'callback')}
 if(a==='poster')return poster(id);
 if(['toggleCallback','weekSwitch','dayOff','copyWeek','seeThemes','startPlan','task','size','shift','visibility','goods','newGoods','finishGoods','hideGoods','clearGoods','variant','deleteVariant','newBlock','deleteBlock'].includes(a))return builderAction(action);
 if(currentScreen==='editor'&&['home','themes','preview','release','save','logout'].includes(a))await save();
 if(a==='colour')return chooseColour(id);
 if(a==='resetColour')return chooseColour('');
 if(a==='reloadColour')return loadColour();
 if(a==='category')return editCategory(id==='0',categoryNames()[Number(id)-1]);
 if(a==='subcategory'){
  const [i,j]=id.split('-').map(Number),parent=categoryNames()[i];
  if(parent)return editCategory(false,categoryNames(parent)[j],parent);
  return
 }
 if(a==='image')return editAt('photo',id);
 if(a==='reference')return reference(id);
 if(a==='copyPrompt'){await navigator.clipboard.writeText(guides[id].text);closeSheet();tell('Prompt copied');return}
 if(a==='compare'){
  const f=$('#stage iframe'),b=$('[data-go="compare:'+id+'"]');
  const sample=f.getAttribute('src').startsWith('sample/');
  f.src=sample?'try/'+themeFor+'/'+id:'sample/'+id+'?previewPlan='+cardFor(themeFor).plan;
  b.textContent=sample?'Original':'My card';return
 }
 if((a==='clear'||a==='restore')&&slots[id]){
  if(photoWork)await photoWork;
  updateSlot(id,a==='restore');return
 }
 if(a==='hide'||a==='showbar'){
  const hide=a==='hide';
  stage.classList.toggle('immersive',hide);
  $('.viewbar').hidden=hide;
  $(hide?'.showbar':'.hidebar').focus({preventScroll:true});return
 }
 if(a==='done'){await save();closeTools();return}
 if(a==='return'){history.replaceState(null,'',location.pathname);leaveView();return}
 if(a==='close')return closeSheet();
 if(a==='home'){if(sheet.open)closeSheet();return dashboard()}
 if(a==='browse'){history.replaceState(null,'',base);return gallery()}
 if(a==='login')return signIn();
 if(a==='logout'){
  if(dirty)await save();await api('logout');location.replace(base);return
 }
 if(a==='purchase'){
  if(me.pending){await api('cancel');me.pending=false}
  return purchase()
 }
 if(a==='alias')return purchase('',id);
 if(a==='check'){
  const value=$('[name=slug]').value;
  const r=await api('available',{slug:value});
  if($('[name=slug]')?.value===value){$('#status').textContent=r.slug+' is available';sheet.querySelector('[role=alert]').textContent=''}
  return
 }
 if(a==='plan'){
  checkout.plan=id;checkout.years=plans[id].years;
  if(!checkout.explicitDesign)checkout.theme=id==='connect'?'t007':'t001';
  offers();return
 }

 if(a==='setup')return keyForm();
 if(a==='kind'){
  const y=scrollY;kind=id;
  if(id!=='all'&&job!=='other'&&!catalogue.jobs.some(j=>j.type===id&&j.id===job))job='';
  gallery(themeFor);scrollTo(0,y);return
 }
 if(a==='demoPlan'){if(themeList.length!==catalogue.cards.length)themeList=catalogue.cards.map(c=>c.id);previewPlan=id;benefitsOpen=true;return fullView(({connect:'t007',showcase:'t001',business:'t021'})[id])}
 if(a==='look')return fullView(id);
 if(a==='choose')return selectTheme(id);
 if(a==='edit')return cardFor(id).needs_design?gallery(id):editor(id);
 if(a==='themes'){kind='all';job='';return gallery(id)}
 if(a==='share')return shareCard(id);
 if(a==='copy'){
  const href=cardFor(id).address;
  try{await navigator.clipboard.writeText(href);if(sheet.open)closeSheet();tell('Link copied')}
  catch{const field=document.createElement('input');field.value=href;field.readOnly=true;$('.owner-panel,#sheet .steps')?.append(field);field.select()}
  return
 }
 if(a==='qr'){
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([qrArt(cardFor(id).permanent)],{type:'image/svg+xml'}));
  a.download='KALLAH-DEV-'+id+'.svg';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);return
 }
 if(a==='tab'){if($('#desk-editor'))return editAt(id);if(!$('#inspector').hidden&&id===section&&!focusPath&&entryIndex===null)return closeTools();return editAt(id)}
 if(a==='add'){
  const r={title:'',url:''};
  if(section==='posts'){
   let no=1;while(work.posts.some(x=>Number(x.number)===no))no++;
   const selected=new URLSearchParams($('#design')?.contentWindow?.location.search||'');
   const category=selected.get('category')||'',subcategory=selected.get('subcategory')||'';
   Object.assign(r,{category,subcategory,details:'',number:String(no).padStart(3,'0')})
  }
  if(work[section].length>=60)return tell('You can add up to 60 items.');
  markEdited(section);work[section].push(r);const n=work[section].length-1;
  editAt(section,section+'.'+n+'.title',n);changed();return
 }
 if(a==='remove'){entryIndex=null;focusPath='';deleteEntry(Number(id));return}
 if(a==='save'){tell('Draft saved');return}
 if(a==='preview')return fullView();
 if(a==='release')return confirmRelease();
 if(a==='publish'){
  const result=await api('publish',{code:active.code,revision:active.revision});Object.assign(active,result);history.replaceState(null,'',base);closeSheet();dashboard();
  modal('Your card is live in DEV','<span class="tag live">'+esc(result.code)+'</span><p>'+esc(result.address)+'</p><small>Valid until '+day(result.expires)+'</small><a class="btn primary" target="_blank" rel="noopener" href="'+esc(result.address)+'">View published card '+icon('arrow')+'</a>'+btn('Link & QR','share:'+result.code));return
 }
}
document.addEventListener('click',async e=>{
 const el=e.target.closest('[data-go]');if(!el||el.disabled)return;
 el.disabled=true;try{await handle(el.dataset.go)}catch(err){fail(err)}finally{el.disabled=false}
});
(async()=>{
 catalogue=launch.gallery;me=await api('me');
 if(launch.screen==='mine'){history.replaceState(null,'',base);return editor(launch.code)}
 if(launch.screen!=='home')return access(launch.screen);
 const url=new URL(location.href), design=url.searchParams.get('template'),plan=url.searchParams.get('previewPlan')||url.searchParams.get('plan');
 if(theme(design)){
  themeList=catalogue.cards.map(t=>t.id);
  previewPlan=Object.hasOwn(plans,plan)?plan:'business';
  history.replaceState(null,'',base);return fullView(design)
 }
 if(me.logged&&url.hash!=='#designs'&&url.hash!=='#plans'&&url.hash!=='#how'&&url.hash!=='#store')return dashboard();
 gallery();
 if(['#designs','#plans','#how','#store'].includes(url.hash))requestAnimationFrame(()=>$(url.hash)?.scrollIntoView());
 if(location.pathname.endsWith('/dashboard'))signIn()
})().catch(e=>{stage.innerHTML='<div class="center"><div class="access"><h2>Couldn’t open the studio.</h2><a class="btn wide" href="./">Try again</a></div></div>';fail(e)})

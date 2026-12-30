// Use original titles for URLs. Translations and group ordering can change independently.
let visibleProducts=[], childTitle='', categoryTitle='', selectionLabel='', jumpToSelection=false;
const categoryFold=s=>s.trim().normalize('NFC').toLowerCase();
function namedGroup(rows,name){
  if(!name)return;
  return rows.find(g=>g.name===name)||rows.find(g=>categoryFold(g.name)===categoryFold(name));
}
function setSelection(url){
  for(const k of ['collection','group','product','category'])url.searchParams.delete(k);
  url.searchParams.delete('subcategory');
  if(categoryTitle){
    url.searchParams.set('category',categoryTitle);
    if(childTitle)url.searchParams.set('subcategory',childTitle);
  }
  return url;
}
function selectionURL(){
  // Start from the public address, never the editor, session, query, search or cart.
  const base=cardURL();
  return base?setSelection(new URL(base)).href:'';
}
function reflectSelection(){
  try{history.replaceState(history.state,'',setSelection(new URL(location.href)))}catch{}
}
function chooseCategory(id,child,focus){
  filterId=id;
  childTitle=child;
  network='all';
  refresh(focus);
  reflectSelection();
}
function childRows(group){
  const children=group.subcategories||[];
  const visible=new Set(group.items.map(item=>item.id));
  return children.map((child,index)=>({
    name:source.categories.find(c=>c.id===group.id)?.subcategories?.[index]?.title||child.title,
    title:child.title, ids:new Set(child.item_ids.filter(id=>visible.has(id)))
  })).filter(child=>child.ids.size);
}
function categoryControls(groups,tabs){
  const first=filterId===undefined;
  const params=new URLSearchParams(location.search);
  const parents=groups.slice(1).map(row=>({
    name:source.categories.find(c=>c.id===row.id)?.title||row.title, row
  }));
  const chosen=first?namedGroup(parents,params.get('category')||params.get('collection')):parents.find(p=>p.row.id===filterId);
  const group=chosen?.row||groups[0];
  filterId=group.id;
  categoryTitle=chosen?.name||'';
  const children=chosen?childRows(group):[];
  const current=namedGroup(children,first?params.get('subcategory')||params.get('group'):childTitle);
  childTitle=current?.name||'';
  selectionLabel=chosen?[group.title,current?.title].filter(Boolean).join(' › '):'';
  if(first){
    jumpToSelection=!!chosen;
    if(params.has('category')||params.has('subcategory'))reflectSelection();
  }
  groups.forEach((item,i)=>{
    const b=button(item.title,'tab',()=>chooseCategory(item.id,'','.tabs button:nth-child('+(i+1)+')'));
    b.dataset.category=item.id;
    b.dataset.title=parents[i-1]?.name||'';
    tabs.append(pressed(b,group===item));
  });
  let subnav;
  if(children.length){
    subnav=el('nav','sub-tabs');
    subnav.setAttribute('aria-label',group.title+' · '+tr('Categories','உட்பிரிவுகள்'));
    const childButton=(title,name,index)=>{
      const b=button(title,'sub-tab',()=>chooseCategory(group.id,name,'.sub-tabs button:nth-child('+(index+1)+')'));
      b.dataset.subcategory=name;
      b.dataset.parent=categoryTitle;
      subnav.append(pressed(b,childTitle===name));
    };
    childButton(tr('All','எல்லாம்'),'',0);
    children.forEach((c,i)=>childButton(c.title,c.name,i+1));
  }
  return {subnav,subset:current?group.items.filter(x=>current.ids.has(x.id)):group.items};
}
function categoryShare(controls){
  if(!categoryTitle||!allows('share'))return;
  const send=button('','category-share flex',shareMenu,'share');
  send.title=tr('Share','பகிர்')+' · '+selectionLabel;
  send.setAttribute('aria-label',send.title);
  controls.append(send);
}
function scrollToCategory(){
  if(!jumpToSelection)return;
  jumpToSelection=false;
  if(parent!==window&&location.pathname.includes('/draft/'))return;
  // Unlocking the private preview reloads this page. Scroll after restoration.
  const jump=()=>requestAnimationFrame(()=>root.querySelector('.menu')?.scrollIntoView({block:'start',behavior:'instant'}));
  if(document.readyState==='complete')jump();
  else window.addEventListener('pageshow',jump,{once:true});
}

// Run against the built shells without making network requests.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {JSDOM,VirtualConsole} = require('jsdom');
const asset = file => fs.readFileSync(process.env.VCARD_ASSETS+'/'+file,'utf8');
const sample = id => JSON.parse(asset(id+'.json'));
const origin = 'https://vcard.kallah.in/';
const query = (category,subcategory) => '?'+new URLSearchParams(subcategory?{category,subcategory}:{category});

async function check(record,search,test,route={}){
  const id=record.template_id, url=origin+(route.publicPath||'sample/'+id);
  record.outbound={...record.outbound,card_url:url+'?owner=private#edit'};
  const html=asset(id+'.html').replace('@@RECORD@@',()=>JSON.stringify(record).replaceAll('<','\\u003c'))
    .replaceAll('@@ENDS@@',String(Math.ceil(Date.now()/1000)+1800)).replaceAll('@@BASE@@',origin);
  let copied,shared;
  const errors=[], log=new VirtualConsole();
  log.on('jsdomError',e=>{if(e.type!=='css parsing')errors.push(e.detail||e)});
  const dom=new JSDOM(html,{url:(route.viewPath?origin+route.viewPath:url)+search,virtualConsole:log,runScripts:'dangerously',pretendToBeVisual:true,beforeParse(w){
    w.TextEncoder=TextEncoder;
    w.matchMedia=()=>({matches:false,addEventListener(){},removeEventListener(){}});
    w.IntersectionObserver=w.ResizeObserver=class{
      constructor(cb){this.cb=cb}
      observe(el){if(el.tagName==="IFRAME")el.enterView=()=>this.cb([{target:el,isIntersecting:true}],this)}
      disconnect(){} unobserve(){}
    };
    w.HTMLElement.prototype.scrollIntoView=()=>{};
    w.HTMLDialogElement.prototype.showModal=function(){this.open=true};
    w.HTMLDialogElement.prototype.close=function(){this.open=false;this.dispatchEvent(new w.Event('close'))};
    w.HTMLMediaElement.prototype.pause=w.HTMLMediaElement.prototype.load=()=>{};
    w.fetch=async()=>({ok:false,json:async()=>({})});
    w.navigator.clipboard={writeText:async text=>{copied=text}};
    w.navigator.share=async payload=>{shared=payload.url};
  }});
  try{
    const w=dom.window, $=q=>w.document.querySelector(q);
    const tiles=()=>[...w.document.querySelectorAll('.grid-posts .tile')].map(t=>t.dataset.item);
    function share(suffix,selector='.tool.share'){
      const expected=url+suffix;
      $(selector).click();
      if(suffix){
        assert.ok($('#panel .share-selection'));
        assert.equal(new URL($('#panel .whatsapp-share').href).searchParams.get('text'),expected);
      }else assert.equal($('#panel .share-selection'),null);
      $('#panel .copy-link').click();
      assert.equal(copied,expected);
      $('#panel .share-more button').click();
      assert.equal(shared,expected);
      $('dialog[open]').close();
    }
    test({$,tiles,share,w});
    await new Promise(resolve=>setImmediate(resolve));
    if(errors.length)throw errors[0];
  }finally{await new Promise(resolve=>setImmediate(resolve));dom.window.close()}
}


async function editor(plan){
  const read=file=>fs.readFileSync(__dirname+'/../web/'+file,'utf8');
  const data={theme:'t002',defaults:[],articles:[],posts:['Cakes','Cookies','Cakes',''].map((category,i)=>({
    category,number:'00'+(i+1),title:'Product '+i,url:'',...(category?{subcategory:'Chocolate'}:{})
  }))};
  const card={code:'ABC123',revision:1,plan,data};
  const launch={plans:{business:{cap:500,price:699,copy:'Quotes'},connect:{cap:0,price:199,copy:'Profile and articles'}},
    screen:'mine',code:card.code,gallery:{cards:[{id:'t002',name:['Bakery']}]}};
  const markup=read('index.html').replace('@@BASE@@',origin).replace('@@DATA@@',JSON.stringify(launch))
    .replace('@@ENDS@@',String(Math.ceil(Date.now()/1000)+1800))
    .replace(/<script src="(posts|ui|builder|studio).js"><\/script>/g,(_,name)=>'<script>'+read(name+'.js')+'</script>');
  const dom=new JSDOM(markup,{url:origin,runScripts:'dangerously',pretendToBeVisual:true,beforeParse(w){
    w.TextEncoder=TextEncoder;w.structuredClone=structuredClone;
    w.matchMedia=()=>({matches:false});w.scrollTo=()=>{};
    w.CSS={escape:x=>x};
    w.HTMLDialogElement.prototype.showModal=function(){this.open=true};
    w.HTMLDialogElement.prototype.close=function(){this.open=false};
    w.fetch=async(url,options)=>{
      if(url.pathname==='/save'){
        card.data=JSON.parse(options.body).data;
        card.revision++;
      }
      const body=url.pathname==='/me'?{logged:true,cards:[card]}:url.pathname==='/save'?card:
        {slots:{banner_url:{text:'#ff0000',file:'sample'}},images:{}};
      return {ok:true,json:async()=>body};
    };
  }});
  const $=q=>dom.window.document.querySelector(q), tick=()=>new Promise(r=>setImmediate(r));
  try{
    await tick();
    if(plan==='connect'){
      assert.equal($('.rail [data-go="tab:posts"],.rail [data-go="tab:collection"],.rail [data-go="tab:products"]'),null);
      for(const key of ['social','articles','services','map','sections','callback','week','faq','links']){
        assert.ok($('.rail [data-go="tab:'+key+'"]'),key);
      }
      assert.equal($('#pieces [data-go="tab:collection"]'),null);
      $('.rail [data-go="tab:map"]').click();
      assert.ok($('[data-field="map_url"]'));assert.ok($('[data-field="address"]'));
      $('.rail [data-go="tab:articles"]').click();assert.ok($('#form'));
      dom.window.fullView('t002');
      assert.ok($('#previewPlan'));
      $('[data-go="hide"]').click();
      assert.ok($('.viewbar').hidden);
      assert.ok($('#stage').classList.contains('immersive'));
      $('[data-go="showbar"]').click();
      assert.equal($('.viewbar').hidden,false);
      assert.ok(!$('#stage').classList.contains('immersive'));
      return;
    }
    $('[data-go="tab:posts"]').click();
    const child=$('[data-field="posts.3.subcategory"]');
    assert.equal(child.disabled,true);
    assert.equal(child.value,'');
    const change=(el,value)=>{
      el.value=value;
      for(const type of ['input','change'])el.dispatchEvent(new dom.window.Event(type,{bubbles:true}));
    };
    const parent=$('[data-field="posts.3.category"]');
    change(parent,'Cookies');
    assert.equal(child.disabled,false);
    child.click();assert.equal($('#pick-posts-3-subcategory-options [role=option]').dataset.value,'Chocolate');
    change(child,'Lemon');
    $('[data-field="posts.0.subcategory"]').click();
    assert.deepEqual([...$('#pick-posts-0-subcategory-options').children].map(o=>o.dataset.value),['Chocolate']);
    change(parent,'');
    assert.equal(child.disabled,true);
    assert.equal(child.value,'');
    $('#design').contentWindow.history.replaceState(null,'',query('Cakes','Chocolate'));
    $('[data-go="subcategory:0-0"]').click();
    change($('#category-name'),'Dark chocolate');
    $('#rename-category').click();
    await tick();
    assert.deepEqual(card.data.posts.map(p=>p.subcategory),['Dark chocolate','Chocolate','Dark chocolate','']);
    assert.ok(card.data.defaults.includes('posts.edited'));
    assert.equal(new URL($('#design').src).searchParams.get('subcategory'),'Dark chocolate');
    const frame=$('#design').contentWindow;
    frame.history.replaceState(null,'',query('Cookies','Chocolate'));
    $('[data-go="add"]').click();
    assert.equal($('[data-field="posts.4.category"]').value,'Cookies');
    assert.equal($('[data-field="posts.4.subcategory"]').value,'Chocolate');
    $('[data-go="save"]').click();
    await tick();
    assert.equal(card.data.posts[4].number,'005');
    assert.equal(new URL($('#design').src).searchParams.get('subcategory'),'Chocolate');
  }finally{dom.window.close()}
}

async function main(){
  for(const plan of ['connect','individual','business'])await editor(plan);
  for(let i=1;i<=21;i++){
    const r=sample('t'+String(i).padStart(3,'0'));
    const g=r.categories.find(g=>g.subcategories?.length),c=g.subcategories[0];
    const suffix=query(g.title,c.title);
    await check(r,suffix,({$,tiles,share})=>{
      assert.equal($('.tabs [aria-pressed=true]').dataset.title,g.title,r.template_id);
      assert.equal($('.sub-tabs [aria-pressed=true]').dataset.subcategory,c.title);
      assert.deepEqual(tiles(),g.item_ids.filter(id=>c.item_ids.includes(id)).slice(0,6));
      share(suffix);
    });
  }
  const bakery=sample('t002');
  await check(bakery,'?lang=en&category=cakes&subcategory=chocolate&plan=business#top',({$,tiles,share,w})=>{
    assert.deepEqual(tiles(),['banana','chip_cake']);
    share(query('Cakes','Chocolate'),'.category-share');
    $('[data-category=cookies]').click();
    assert.equal($('.sub-tabs [aria-pressed=true]').dataset.subcategory,'');
    assert.equal(w.location.search,'?lang=en&plan=business&category=Cookies');
    share(query('Cookies'));
    $('[data-subcategory=Chocolate]').click();
    assert.deepEqual(tiles(),['double_choc','chips']);
    share(query('Cookies','Chocolate'));
    $('[data-category=cakes]').click();
    assert.equal(tiles().length,6);
    $('.more-posts').click();
    assert.equal(tiles().length,7);
    $('[data-subcategory=Chocolate]').click();
    assert.equal(tiles().length,2);
    $('[data-subcategory=""]').click();
    share(query('Cakes'));
    $('[data-category=all]').click();
    assert.equal($('.sub-tabs'),null);
    assert.equal(w.location.search,'?lang=en&plan=business');
    share('');
  });
  await check(bakery,query('Cakes','Missing'),({share})=>share(query('Cakes')));
  await check(bakery,query('Missing','Chocolate'),({share})=>share(''));
  await check(bakery,'?subcategory=Chocolate',({share})=>share(''));
  // Draft URLs, language, platform and revision never become part of a public link.
  const draft=sample('t002');
  draft.card_id='ABC234';
  delete draft.outbound.whatsapp_preview;
  const cookies=query('Cookies','Chocolate');
  await check(draft,cookies+'&r=8&lang=ta',({$,tiles,share})=>{
    assert.deepEqual(tiles(),['double_choc','chips']);
    $('.grid-posts .open-post').click();
    assert.match($('.nextprev .position').textContent,/^1 \/ 2/);
    $('.nextprev button:last-child').click();
    assert.match($('.nextprev .position').textContent,/^2 \/ 2/);
    $('dialog[open]').close();
    $('[data-network=facebook]').click();
    assert.deepEqual(tiles(),['chips']);
    share(cookies);
    $('.language').click();
    $('[data-locale=en]').click();
    assert.deepEqual(tiles(),['chips']);
    share(cookies,'.category-share');
  },{viewPath:'draft/ABC234',publicPath:'sample-bakery'});
  const special=sample('t002'), parent=special.categories[1];
  parent.title='பேக்கரி & A+B';
  parent.subcategories[0].title='பால் #1 / 50%';
  delete special.outbound.whatsapp_preview;
  const encoded=query(parent.title,parent.subcategories[0].title);
  await check(special,encoded,({share,tiles})=>{
    assert.deepEqual(tiles(),['banana','chip_cake']);
    share(encoded);
  });
  delete parent.subcategories;
  await check(special,encoded,({share,$})=>{
    assert.equal($('.sub-tabs'),null);
    share(query(parent.title));
  });
  // A single category may contain an uploaded item and an embedded post.
  const mixed=sample('t021');
  mixed.common.products=[{sku:'BA01',name:'Cake box',category:'Cakes',subcategory:'Chocolate',price:'185',variants:[]}];
  mixed.demo_plans={business:{price:699,copy:'Quote'},connect:{price:199,copy:'Card'},showcase:{price:399,copy:'Products'}};
  await check(mixed,'?previewPlan=business&category=Cakes&subcategory=Chocolate',({$,tiles})=>{
    assert.ok(tiles().includes('product:BA01') && tiles().length>1);
    assert.equal($('.kc-map iframe').getAttribute('src'),null);
    $('.kc-map iframe').enterView();
    assert.ok($('.kc-map iframe').src.startsWith('https://www.google.com/maps?'));
    $('.kc-open').click();
    assert.ok($('.kc-quote'));
    $('dialog[open]').close();
    $('[data-network="manual"]').click();
    assert.deepEqual(tiles(),['product:BA01']);
  });
  mixed.articles=[{title:'Story',url:'https://dnatechy.com/story'}];
  Object.assign(mixed.common,{callback:true,offer:'Visit',services:[{title:'Pickup'}],
    week:[{start:'09:00',end:'19:00'}],faq:[{title:'Where?',details:'Trichy'}]});
  await check(mixed,'?previewPlan=connect&category=Cakes&product=BA01',({$})=>{
    for(const q of ['.save-contact','.reading-link','.kc-nav','.kc-map iframe','.kc-callback','.kc-services','.kc-offer','.kc-hours','.kc-faq'])assert.ok($(q),q);
    assert.equal($('.menu,.tile,.kc-product,.quick-add,.jump,.kc-quote'),null);
    $('.kc-reach').click();assert.ok($('.kc-details'));
    $('.kc-details+.card-tools button:last-child').click();
    assert.ok($('.kc-scan svg path'));
    assert.equal(new URL($('#panel .whatsapp-share').href).searchParams.get('text'),origin+'sample/t021?previewPlan=connect');
    $('dialog[open]').close();
    assert.equal($('.networks button'),null);
    $('.kc-demo-toggle:not(.kc-send)').click();assert.equal($('.kc-demo').hidden,true);
    $('.kc-return').click();assert.equal($('.kc-demo').hidden,false);
  });
  await check(mixed,'?previewPlan=showcase&collection=Cakes&group=Chocolate',({$})=>{
    assert.equal($('.tabs [aria-pressed=true]').dataset.title,'Cakes');
    $('.kc-open').click();assert.equal($('.kc-quote'),null);
  });
  delete mixed.demo_plans;
  mixed.outbound.default_plan='connect';
  await check(mixed,'?previewPlan=business&product=BA01',({$})=>{
    assert.ok($('.reading-link'));assert.ok($('.kc-map'));assert.ok($('.kc-reach'));
    assert.equal($('.menu,.tile,.kc-product,dialog[open],.kc-demo'),null);
  });
  mixed.outbound.default_plan='showcase';
  await check(mixed,'?previewPlan=business',({$})=>{
    assert.equal($('.kc-demo'),null);assert.equal($('.quick-add'),null);
    $('.kc-open').click();assert.equal($('.kc-quote'),null);
  });
  console.log('Connect limits, preview controls, rich editors, 21 themes, nested filters, load more, sibling isolation, clean share links and older cards passed');
}
main().catch(e=>{console.error(e);process.exitCode=1});

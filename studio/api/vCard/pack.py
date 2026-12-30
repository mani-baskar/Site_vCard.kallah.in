"""Prepare the existing approved 21 designs for a private, immutable DEV asset directory."""
import json
import re
import shutil
import sys
from pathlib import Path


def localize_names(s, web):
    """Only change displayed identity. Contacts and outbound messages retain their own spellings."""
    js = (web / 'names.js').read_text(encoding='utf-8')
    css = """html:not(:lang(en)) #card .wide-cover h1{letter-spacing:normal;line-height:1.35;overflow-wrap:anywhere}
html:not(:lang(en)) #card :is(.company,.details h2,.practice>strong){letter-spacing:normal;line-height:1.45;overflow-wrap:anywhere}"""
    changes = {
        '</head>': '<style>' + css + '</style></head>',
        'function translate(){': js + '\nfunction translate(){',
        'document.title=common.meta_title||[common.name,role.title]':
            'displayIdentity=namesForCard(source,common,role,lang);\n  document.title=common.meta_title||[displayIdentity.name,role.title]',
        "el('h1','',common.name,'name')": "el('h1','',displayIdentity.name,'name')",
        "art.split&&common.name.includes(' ')": "art.split&&displayIdentity.name.includes(' ')",
        "const words=common.name.split(' ')": "const words=displayIdentity.name.split(' ')",
        "el('div','company',role.company)": "el('div','company',displayIdentity.company)",
        "el('h2','',common.name,'heading')": "el('h2','',displayIdentity.name,'heading')",
        "el('strong','',role.company)": "el('strong','',displayIdentity.company)",
    }
    for original, replacement in changes.items():
        if s.count(original) != 1:
            raise ValueError(f'Unexpected display name hook {original!r}')
        s = s.replace(original, replacement)
    return s


def localize(s, web):
    """Compile the shared visitor controls once per design, with no runtime translation calls."""
    rows = json.loads((web / 'languages.json').read_text(encoding='utf-8'))
    encoded = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    script = (web / 'languages.js').read_text(encoding='utf-8').replace('@@LANGUAGES@@', encoded)
    style = (web / 'languages.css').read_text(encoding='utf-8')
    start = s.index('function language(){')
    s = s[:start] + s[s.index('function web(value)', start):]
    start = s.index('let lang=new URLSearchParams(location.search)')
    s = s[:start] + script + '\n' + s[s.index('const applies=', start):]
    changes = {
        '</head>': '<style>' + style + '</style></head>',
        'document.documentElement.lang=lang;': 'document.documentElement.lang=lang;\n  document.documentElement.dir=localeByCode.get(lang).dir;',
        "selector.append(icon('down'));": "selector.setAttribute('aria-haspopup','dialog');selector.append(icon('down'));",
        "title:first?.title||tr('All'": "title:(first?.title!=='All'&&first?.title)||tr('All'",
        "role.collection_label?.[lang]||role.collection_label?.en||tr('Social posts'":
            "role.collection_label?.[lang]||(['Products','My work'].includes(role.collection_label?.en)?tr(role.collection_label.en):role.collection_label?.en)||tr('Social posts'",
    }
    for old, new in changes.items():
        if s.count(old) != 1:
            raise ValueError(f'Unexpected theme language hook {old!r}')
        s = s.replace(old, new)
    return s


def sample_groups(record, web):
    """Put examples in the starter catalogue only. Saved owner content is never reclassified."""
    mapping = json.loads((web.parent/'sample_groups.json').read_text(encoding='utf-8'))
    groups = mapping.get(record['template_id'], {})
    if isinstance(groups, str):
        groups = mapping[groups]
    parents = {row['id']:row for row in record['categories'] if row['id'] != 'all'}
    for key, labels in groups.items():
        parent = parents[key]
        remaining = set(parent['item_ids'])
        result = []
        for title, items in labels.items():
            if not title or len(title)>50 or not items or not set(items)<=remaining:
                raise ValueError('Invalid sample grouping for '+record['template_id']+' '+key)
            remaining.difference_update(items)
            result.append(dict(title=title, item_ids=items))
        parent['subcategories'] = result
    return record


def category_filters(s, web):
    """Add parent-scoped filters and share links to the common compiled renderer."""
    start = s.index('  const groups=catalog(), current=groups.find(')
    end = s.index("  for(const key of ['all',...keys])", start)
    s = s[:start] + """  const groups=combinedGroups(catalog()), {subnav,subset}=categoryControls(groups,tabs);
  if(categoryTitle)grid.classList.add('group-results');
  const keys=Object.keys(networks).filter(k=>subset.some(x=>platform(x)===k));
  if(!keys.includes(network))network='all';
  const matches=subset.filter(x=>network==='all'||platform(x)===network);
  visibleProducts=matches.filter(x=>!x.manual);
""" + s[end:]
    changes = {
        '</head>': '<style>' + (web/'categories.css').read_text() + '</style></head>',
        'function catalog(){': (web/'categories.js').read_text() + '\nfunction catalog(){',
        'top.append(controls);section.append(top,grid,more);':
            'if(subnav)top.append(subnav);\n  categoryShare(tools);\n  top.append(controls);section.append(top,grid,more);',
        "function platform(item){": "function platform(item){if(item?.manual)return 'manual';",
        "const keys=Object.keys(networks)": "networks.manual=tr('Products','பொருட்கள்');\n  const keys=Object.keys(networks)",
        "key==='all'?'grid':key);":"key==='all'?'grid':key==='manual'?'basket':key);",
        "caption.prepend(icon(key))":"caption.prepend(icon(key==='manual'?'basket':key))",
        'grid.append(product(item,grid.childElementCount))':'grid.append(item.manual?makeGoodTile(item):product(item,grid.childElementCount))',
        'if(business())bar.append(productSearch':'if(business()||inventory().length)bar.append(productSearch',
        '  for(const row of source.translations||[]){\n    const path=/^\\/items': """  for(const item of all)if(item.manual)names.set(item.id,[normal([item.title,item.sku,item.manual.category,item.manual.subcategory,item.manual.details].join(' '))]);
  for(const row of source.translations||[]){
    const path=/^\\/items""",
        'details(item,0,list.length>1?list:all);':"if(item.manual)return showGood(item.manual);details(item,0,(list.length>1?list:all).filter(x=>!x.manual));",
        "filterId='all';network=key;refresh();":
            "filterId='all';childTitle='';network=key;refresh();reflectSelection();",
        "const selected=sequence||catalog().find(g=>g.id===filterId).items.filter(v=>network==='all'||platform(v)===network);":
            "const selected=sequence||visibleProducts;",
        'root.replaceChildren(header(),main,foot);':'root.replaceChildren(header(),main,foot);scrollToCategory();',
        'if(cardURL())payload.url=cardURL();':"if(selectionURL())payload.url=selectionURL();",
        'const url=cardURL(), sharing=':'const url=selectionURL(), sharing=',
        'function downloadQR(){\n  const url=cardURL();':'function downloadQR(){\n  const url=selectionURL();',
        "  if(preview){\n    const card=el('div','share-preview')":"""  if(sharing&&selectionLabel){
    const label=el('div','share-selection',selectionLabel);
    label.prepend(icon('share'));parts.push(label);
  }
  if(preview){
    const card=el('div','share-preview')""",
        '    card.append(cover,caption);':'''    card.append(cover,caption);parts.push(card);
  }
  if(preview||(sharing&&url&&selectionLabel)){''',
        'parts.push(card,wa);':'parts.push(wa);',
    }
    for old,new in changes.items():
        if s.count(old)!=1:
            raise ValueError('Unexpected category hook '+old[:70])
        s=s.replace(old,new)
    return s


def pack(src, gallery, images, out):
    out.mkdir(parents=True,exist_ok=True)
    g=json.loads(re.search(r'<script[^>]+id="gallery-data"[^>]*>(.*?)</script>',(gallery/'index.html').read_text(),re.S)[1])
    g['cards'].append(dict(g['cards'][1],id='t021',n=21,name=['Kaveri Crumb Social','காவேரி க்ரம்ப்'],title=['Bakery & social shop','பேக்கரி கடை'],type='business',roles=['bakery']))
    assert len({c['id'] for c in g['cards']})==21
    from base64 import b64encode
    from io import BytesIO
    from PIL import Image
    for c in g['cards']:
        buf=BytesIO()
        with Image.open(gallery/'previews'/(c['id']+'.jpg')) as image:
            image.thumbnail((340,430))
            image.save(buf,'WEBP',quality=74)
        c['preview']='data:image/webp;base64,'+b64encode(buf.getvalue()).decode()
    (out/'gallery.json').write_text(json.dumps(g,ensure_ascii=False))
    for t in sorted(c['id'] for c in g['cards']):
        d=src/t
        s=(d/'index.html').read_text()
        r=json.loads((d/'A.json').read_text())
        assert r['template_id']==t
        sample_groups(r, Path(__file__).resolve().parent/'web')
        shutil.copyfile(gallery/'previews'/(t+'.jpg'),out/(t+'.jpg'))
        (out/(t+'.json')).write_text(json.dumps(r,ensure_ascii=False))
        match=re.search('const art=(.+?);',s)
        art=json.loads(match[1])
        folder=images/t/'src/images'
        guides=json.loads((folder/'slots.json').read_text())
        assert set(guides)=={'banner_url','accent_url','logo_url','profile_url','footer_url'}
        (out/t).mkdir(exist_ok=True)
        for slot,guide in guides.items():
            ref=folder/guide['file']
            prompt=folder/guide['prompt']
            assert ref.parent==folder and prompt.parent==folder and prompt.name.startswith(ref.name+'.')
            assert t in prompt.read_text()
            guide['text']=prompt.read_text()
            shutil.copyfile(ref,out/t/ref.name)
            if guide['original']:
                key='emblem' if slot=='logo_url' else slot[:-4]
                art[key]='src/images/'+ref.name
        art['dual']=t in ('t002','t021')
        (out/t/'guides.json').write_text(json.dumps(guides,ensure_ascii=False))
        s=s[:match.start(1)]+json.dumps(art,ensure_ascii=False)+s[match.end(1):]
        web=Path(__file__).resolve().parent/'web'
        s=s.replace('</head>','<style>'+ (web/'artwork.css').read_text()+'</style></head>')
        a=s.index('  const banner=web(common.banner_url)')
        b=s.index('  const selector=button(',a)
        s=s[:a]+'  decorateHeader(h,back,intro);\n'+s[b:]
        s=s.replace('function header(){',(web/'artwork.js').read_text()+'\nfunction header(){')
        s=s.replace("lang==='en'&&sample&&art.split","lang==='en'&&art.split")
        s=s.replace("  root.replaceChildren(header(),main,footer());",
                    "  const foot=footer(); finishArt(main,foot); root.replaceChildren(header(),main,foot);")
        if t=='t001':
            (out/'qr.js').write_text(s[s.index('/* QRCode for JavaScript,'):s.index('// A shared link never')])
        a=s.index('<script type="application/json" id="vcard-data">')
        b=s.index('</script>',a)
        s=s[:a]+'<script type="application/json" id="vcard-data">@@RECORD@@'+s[b:]
        s=s.replace("if(/^https?:$/.test(location.protocol)&&!document.getElementById('social-data')){","if(false){")
        s=s.replace("const requestPlan=new URLSearchParams(location.search).get('plan');","const requestPlan=null;")
        s=s.replace("url.searchParams.set('plan',plan);","")
        start=s.index('function post(value)')
        end=s.index('function platform(item)',start)
        s=s[:start]+(web/'posts.js').read_text()+s[end:]
        s=s.replace("if(status!=='ready'){fail();return}", "if(status!=='ready'&&key!=='linkedin'){fail();return}")
        s=s.replace('src/images/','@@BASE@@assets/'+t+'/')
        s=s.replace("tr('Browse bakes','மெனு பார்க்க')","tr('Browse','மெனு பார்க்க')")
        s=s.replace("const media=JSON.parse", """const metaPath=(type,item)=>{
  const view=source.card_id==='preview_'+source.template_id?'sample/'+source.template_id:
     (location.pathname.includes('/try/')?'try'+source.template_id+'/':location.pathname.includes('/draft/')?'draft/':'card/')+source.card_id;
  return '@@BASE@@meta/'+type+'/'+view+'/'+encodeURIComponent(item.id);
};
const media=JSON.parse""")
        for key in ('media','video','check'):
            s=s.replace("'/post-"+key+"/'+encodeURIComponent(item.id)+'?card='+source.template_id","metaPath('"+key+"',item)")
        s=s.replace('retry?\'&retry=1\'','retry?\'?retry=1\'')
        s=s.replace('</head>',"""<style>.name,.company,.about,.role,.local,.profile-links,.visit,.reading-link{overflow-wrap:anywhere}
header.plain .wide-cover{min-height:0;padding-block:clamp(76px,10vw,120px) 30px}
header.plain .name{font-size:clamp(32px,6vw,80px)}
header.plain .byline{flex-wrap:wrap}
@media(max-width:520px){header.plain .name{font-size:clamp(30px,9vw,46px)}}</style>
<script>const kEnd=@@ENDS@@*1000;function expire(){if(Date.now()>=kEnd){document.documentElement.innerHTML='';location.reload()}}
setTimeout(expire,Math.max(1,kEnd-Date.now()+250));addEventListener('pageshow',expire)</script></head>""")
        s=s.replace('!source?.common?.name||','!source?.common||')
        s=s.replace('document.title=[common.name,role.title]', 'document.title=common.meta_title||[common.name,role.title]')
        s=s.replace('link.append(icon(glyph));nav.append(link);','link.dataset.platform=key;link.append(icon(glyph));nav.append(link);')
        s=s.replace("const pendingClips=new Map()", """for(const item of source.items){
  if(['instagram','linkedin','facebook'].includes(platform(item))&&!sourceFor(item))
    media[item.id]={post:item.url,mode:'pending'};
}
const pendingClips=new Map()""")
        s=s.replace("platform(item)!=='instagram'||(retry", "platform(item)==='youtube'||(retry")
        s=s.replace("platform(tile.entry)==='instagram'||readyClip(tile.entry)", "platform(tile.entry)!=='youtube'")
        s=s.replace("retry?3000:4600","retry?6000:11000").replace("src:state?.src","src:x.src||state?.src")
        # Share one responsive wall across all 21 source designs. Keep the existing
        # YouTube API, interaction and recovery code, with one visible player at a time.
        s=s.replace('</head>', '<style>'+(web/'mosaic.css').read_text()+'</style></head>')
        s=s.replace('function makeWall(grid){',(web/'mosaic.js').read_text()+'\nfunction makeWall(grid){')
        a=s.index('  function layout(){',s.index('function makeWall(grid){'))
        b=s.index('    const rec={cancel:new AbortController()',a)
        s=s[:a]+(web/'wall.js').read_text()+'\n'+s[b:]
        s=s.replace("    if(lead&&!eligible()&&slot.isConnected)slot.scrollIntoView({behavior:'instant',block:'center'});\n    if(!eligible())return;", "    if(!eligible()){sync();return}")
        s=s.replace('return {syncItems,sync,halt,dispose,start,retry()', 'return {layout,syncItems,sync,halt,dispose,start,retry()')
        s=s.replace('.tile[data-source="clip"],.tile.featured','.tile[data-source="clip"],.tile[data-film="youtube"]')
        s=s.replace('tile.entry=item;item.wallIndex=i;', 'tile.entry=item;tile.dataset.film=key;')
        s=s.replace("  const code=item=>new URL(post(item.url).href).searchParams.get('v');", "")
        s=s.replace("const ref=post(item.url)", "const ref=mediaRef(item)")
        s=s.replace("    const videoPost=['video','reel'].includes(item.kind)||!!sourceFor(item)?.video;", "    const videoPost=isFilm(item);")
        s=s.replace("  const preview=readyClip(item);\n  if(external){", """  const preview=readyClip(item);
  setShape(tile);
  if(state?.mode==='photo'){
    badge?.remove();
    if(state.kind==='carousel'&&!open.querySelector('.album')){
      const album=el('span','album');album.setAttribute('aria-hidden','true');open.append(album);
      open.setAttribute('aria-label',productName(item)+' · '+tr('Photo carousel','படத் தொகுப்பு'));
    }
  }else if(external){""")
        s=s.replace("(preview||['reel','video'].includes(item.kind))", "isFilm(item)")
        s=s.replace("if(['video','reel'].includes(item.kind))open.append(icon('play'));", "")
        s=s.replace("  v.onplaying=()=>{clearTimeout(v.previewTimer);", """  v.onloadedmetadata=()=>measureClip(tile,v);
  v.onplaying=()=>{clearTimeout(v.previewTimer);""")
        s=s.replace('src:x.src||state?.src,mode:x.mode,video:',"""src:x.src||state?.src,mode:x.mode,kind:x.kind,canonical:x.canonical,
        width:x.width,height:x.height,video:""")
        s=s.replace("+(art.squares?'/hqdefault.jpg':'/mqdefault.jpg')", "+'/mqdefault.jpg'")
        s=s.replace("base+(art.squares?'mqdefault.jpg':'hqdefault.jpg')","base+'hqdefault.jpg'")
        s=s.replace("  if(!viewer&&i>=6&&window.IntersectionObserver){", """  function loadPoster(){
    if(stopped)return;
    lazyObserver?.disconnect();
    if(sourceFor(item)?.mode!=='pending'){next();return}
    // Reuse the same metadata request as autoplay for the poster.
    updateClip(item).then(()=>{
      if(stopped)return;
      const src=sourceFor(item)?.src;
      if(src&&web(src)&&!candidates.includes(src))candidates.unshift(src);
      next();
    });
  }
  if(!viewer&&i>=6&&window.IntersectionObserver){""")
        s=s.replace("if(entries.some(e=>e.isIntersecting))next();","if(entries.some(e=>e.isIntersecting))loadPoster();")
        s=s.replace("  }else next();\n  return wrap;", "  }else loadPoster();\n  return wrap;")
        s=s.replace("      stop();wrap.classList.add('ready');settled();", """      if(!viewer){
        wrap.style.setProperty('--still','url('+JSON.stringify(img.src)+')');
        if(key==='youtube'&&wallShape(item)==='tall'&&img.naturalWidth>img.naturalHeight)
          img.classList.add('padded-short');
      }
      stop();wrap.classList.add('ready');settled();""")
        s=s.replace("let network='all', note='', limit=15;", "const pageSize=6;\nlet network='all', note='', limit=pageSize;")
        s=s.replace('limit=15;', 'limit=pageSize;').replace('limit+=15;', 'limit+=pageSize;')
        s=s.replace("    more.hidden=limit>=matches.length;", """    more.hidden=limit>=matches.length;
    const shown=grid.childElementCount;
    count.textContent=tr(shown+' of '+matches.length+' posts',shown+' / '+matches.length+' பதிவுகள்');
    if(pos)announce(count.textContent);""")
        assert all(token in s for token in ['setShape(tile);','tile.dataset.film=key','v.onloadedmetadata=()=>measureClip',
            'const pageSize=6;', 'limit+=pageSize;', 'count.textContent=tr(shown', 'return {layout,syncItems', 'canonical:x.canonical'])

        s=s.replace("source.card_id?.startsWith('preview_')?enabled:ready", "(source.card_id?.startsWith('preview_')||location.pathname.includes('/draft/')||location.pathname.includes('/try/'))?enabled:ready")
        s=s.replace("root.replaceChildren(header(),main,foot);", """root.replaceChildren(header(),main,foot);
  if(parent!==window&&location.pathname.includes('/draft/'))parent.postMessage('vcard:ready',location.origin);""")
        assert 'vcard:ready' in s and 'decorateHeader(h,back,intro)' in s
        assert 'const requestPlan=null' in s and '@@RECORD@@' in s and 'metaPath(' in s
        s=s.replace("allows('collection')&&catalog()[0].items.length","((allows('collection')&&catalog()[0].items.length)||inventory().length)")
        s=category_filters(localize_names(localize(s, web), web), web)
        changes = {
            '</head>': '<style>'+(web/'visitor.css').read_text()+'</style></head>',
            "const requestPlan=null;":"const requestPlan=source.demo_plans?new URLSearchParams(location.search).get('previewPlan')||'business':null;",
            "const plan=['showcase','business'].includes(requestPlan)?requestPlan:source.outbound?.default_plan==='showcase'?'showcase':'business';":
                "const plan=requestPlan&&Object.hasOwn(source.demo_plans,requestPlan)?requestPlan:source.outbound?.default_plan||'business';",
            "return base?setSelection(new URL(base)).href:'';":
                '''if(!base)return '';
  const address=setSelection(new URL(base));
  if(source.demo_plans&&new URL(location.href).searchParams.has('previewPlan'))
    address.searchParams.set('previewPlan',plan);
  return address.href;''',
            "function catalog(){": "function catalog(){if(plan==='connect')return [{id:'all',items:[]}];",
            "const posts=allows('collection')?items():[];":"const posts=plan!=='connect'&&allows('collection')?items():[];",
            "if(channels().length)quick.append(contactButton('btn'));":
                "if(plan==='connect'&&destination('whatsapp'))directMessage(quick);else if(channels().length)quick.append(contactButton('btn'));",
            "if(preview||(sharing&&url&&selectionLabel)){": "if(sharing&&url){",
            "if(actions.childElementCount)parts.push(actions);":
                "if(actions.childElementCount)parts.push(actions); if(url&&allows('qr_download'))appendScanCode(parts,url);",
            "root.replaceChildren(header(),main,foot);scrollToCategory();":
                "root.replaceChildren(header(),main,foot);revealSections(main,foot);scrollToCategory();",

            "if(art.mark){title.prepend":"if(inventory().length&&common.store_title)title.textContent=common.store_title; if(art.mark){title.prepend",
            # Mobile clips and films already have viewport observers. Only
            # browsers lacking them need to rescan on every vertical scroll.
            "window.addEventListener('scroll',scheduleLoops,{passive:true});":
                "if(!window.IntersectionObserver)window.addEventListener('scroll',scheduleLoops,{passive:true});",
            "function clearGrid(){":"function clearGrid(){photoWatcher?.disconnect();",
            "if(tile.entry&&(platform(tile.entry)!=='youtube'))":"if(tile.entry&&!tile.entry.manual&&(platform(tile.entry)!=='youtube'))",
            "matches.length+' posts',shown":"matches.length+(inventory().length?' items':' posts'),shown",
            'function menu(){': (web/'visitor.js').read_text()+'\nfunction menu(){',
            'section.append(top,grid,more);': 'section.append(top,grid,more);viewPicker(section,grid,more,matches,()=>{const pos=limit;limit+=pageSize;append(pos)});',
            "if(old)old.replaceWith(menu());": "if(old){old.querySelector('.motion-wall')?.releasePicker?.();replaceCollection(old)}",
            '  translate();': """  root.querySelector('.motion-wall')?.releasePicker?.();
  root.querySelector('.kc-nav')?.dispose?.();
  root.querySelector('.kc-map')?.dispose?.();
  translate();
  prepareGoods();""",
            'finishArt(main,foot);': 'finishArt(main,foot);composeSections(main);',
            'function productNumber(item){': "function productNumber(item){if(item.sku)return '#'+item.sku;",
            'id=>all.find(x=>x.id===id)': 'id=>goods.get(id)||all.find(x=>x.id===id)',
            'if(next)cart.set(item.id,next);else cart.delete(item.id);': """if(next)cart.set(item.id,next);else cart.delete(item.id);
  if(item.sku)rememberGoods();
  if(item.sku)document.querySelectorAll('.kc-item').forEach(x=>{if(x.dataset.sku===item.sku)x.refreshQty()});""",
            "const comment=el('input');comment.type=": """const priced=chosen().filter(i=>i.price);
  if(priced.length)list.append(el('strong','kc-total',tr('Subtotal','மொத்தம்')+' · '+priceTag(priced.reduce((n,i)=>n+i.price*cart.get(i.id),0))+(priced.length<chosen().length?' + '+tr('Price on request','விலை கேட்கவும்'):'')));
  const comment=el('input');comment.type=""",
        }
        for old, new in changes.items():
            if s.count(old)!=1:
                raise ValueError((t, old, s.count(old)))
            s=s.replace(old,new)
        (out/(t+'.html')).write_text(s)


if __name__=='__main__':
    pack(*(Path(x) for x in sys.argv[1:]))


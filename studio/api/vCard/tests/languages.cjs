// Run the picker with small DOM stand-ins, including storage-denied and keyboard paths.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const languages = require('../web/languages.json');
const src = fs.readFileSync(path.join(__dirname, '../web/languages.js'), 'utf8')
  .replace('@@LANGUAGES@@', JSON.stringify(languages));
function el(tag, cls, text) {
  return {tag, cls, text, children: [], dataset: {},
    append(...items){ this.children.push(...items) },
    setAttribute(k,v){ this[k]=v },
    addEventListener(k,fn){ this[k]=fn },
    querySelector(){ return this.children.find(c=>c.tag==='button'&&!c.hidden) }
  };
}
function button(text,cls,click){return {...el('button',cls,text),click}}
const init = new Function('el','button','localStorage','location','source',`
  let parts;
  function show(...args){parts=args}
  const matchMedia=()=>({matches:false}),popup={close(){}},root={querySelector(){}};
  const render=()=>{},history={replaceState(_,__,url){location.search=url.search}};
  ${src}
  return {current:()=>lang,tr,open(){language();return parts}};
`);
function create(query='',saved=null,blocked=false){
  const storage={getItem(){if(blocked)throw Error();return saved},setItem(k,v){if(blocked)throw Error();saved=v}};
  const url=new URL('https://example.test/sample/t001'+query);
  const run=()=>init(el,button,storage,url,{default_locale:'en',common:{languages:['Tamil','English']}});
  return {...run(),reload:run};
}
assert.equal(create('?lang=TA-IN','kn').current(),'ta');
assert.equal(create('?lang=invalid','kn').current(),'kn');
assert.equal(create('?lang=invalid','invalid').current(),'en');
for(const blocked of [false,true]){
  const p=create('',null,blocked);
  for(const {code,english,native,labels} of languages){
    const [title,search,list]=p.open();
    const rows=list.children.slice(0,-1);
    const visible=()=>rows.filter(r=>!r.hidden).map(r=>r.dataset.locale);
    assert.deepEqual(visible(),languages.map(r=>r.code));
    assert.equal(rows.filter(r=>r['aria-pressed']==='true').length,1);
    for(const value of [native,english.toUpperCase()]){
      search.value=value;search.input();
      assert.ok(visible().includes(code));
    }
    search.value='zzzzz';search.input();
    assert.deepEqual(visible(),[]);
    assert.equal(list.children.at(-1).hidden,false);
    search.value='';search.input();
    assert.deepEqual(visible().slice(0,3),['ta','en','hi']);
    rows.find(r=>r.dataset.locale===code).click();
    assert.equal(p.current(),code);
    assert.equal(p.reload().current(),blocked?'en':code);
    for(const key of ['Search','Language','Save Contact','Add to cart','Get quote'])
      assert.equal(p.tr(key),labels[key]);
    assert.equal(p.tr('6 of 22 posts'),code==='en'?'6 of 22 posts':'6 / 22 '+labels.Posts);
  }
}
const p=create('?lang=ta');
const [,search,list]=p.open();
search.value='हिंदी';search.input();search.keydown({key:'Enter',preventDefault(){}});
assert.equal(p.reload().current(),'hi');
assert.equal(p.tr('Name not in the dictionary'),'Name not in the dictionary');

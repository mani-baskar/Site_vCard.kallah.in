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

// Execute the exact translation step from every compiled visitor card when supplied.
const nameSource=fs.readFileSync(path.join(__dirname,'../web/names.js'),'utf8');
const display=new Function(nameSource+'\nreturn cardNameForScript')();
for(const {code} of languages){
  const converted=display('Dr. Nila Raman',code);
  assert.ok(converted&&!converted.includes('undefined'));
  if(code!=='en')assert.notEqual(converted,'Dr. Nila Raman');
  assert.equal(display('டாக்டர் நிலா ராமன்',code),converted);
}
assert.equal(display('Dr. Nila Raman','as'),'ডাঃ নিলা ৰামন');
assert.equal(display('Vaan Clinic','as'),'ৱান ক্লিনিক');
assert.equal(display('Dr. Nila Raman','ta'),'டாக்டர் நிலா ராமன்');
assert.equal(display('Vaan Clinic','ta'),'வான் கிளினிக்');
assert.equal(display('S. Ravi & Kavitha','ta'),'S. ரவி & கவிதா');
assert.equal(display('S. Ravi','hi'),'S. रवि');
assert.equal(display('A. DnA · MBBS 24/7','ta'),'A. DnA · MBBS 24/7');
assert.equal(display('https://example.org Ravi@test.example','hi'),'https://example.org Ravi@test.example');
assert.equal(display('Müller','hi'),'Müller');
assert.equal(display('Pavani','gu'),'પવની');
assert.equal(display('A. Kavin','xx'),'A. Kavin');

if(process.env.VCARD_ASSETS){
  for(let i=1;i<=21;i++){
    const file='t'+String(i).padStart(3,'0');
    const asset=suffix=>fs.readFileSync(path.join(process.env.VCARD_ASSETS,file+suffix),'utf8');
    const html=asset('.html'), record=JSON.parse(asset('.json'));
    const body=html.slice(html.indexOf('const locales='),html.indexOf('function show(title,'));
    assert.ok(body.includes('function translate(){'));
    const bind=new Function('source','document','location','localStorage',body+
      '\nreturn code=>{lang=code;translate();return {displayIdentity,common,role}}');
    const setup=data=>bind(data,{documentElement:{}},{search:''},{getItem:()=>null});
    const read=setup(record),snapshot=JSON.stringify(record);
    for(const {code} of languages){
      const view=read(code);
      const specified=record.translations.find(x=>x.locale===code&&x.path==='/common/name');
      assert.equal(view.displayIdentity.name,specified?specified.text:display(record.common.name,code));
      assert.equal(view.common.name,specified?specified.text:record.common.name);
      assert.equal(view.common.phone,record.common.phone);
    }
    assert.equal(JSON.stringify(record),snapshot);
    const edited=JSON.parse(snapshot);
    edited.translations=[];
    edited.common.name='Ravi Kumar';
    const refresh=setup(edited);
    assert.equal(refresh('ta').displayIdentity.name,'ரவி குமார்');
    assert.equal(refresh('hi').displayIdentity.name,'रवि कुमार');
    assert.equal(refresh('en').displayIdentity.name,'Ravi Kumar');
    edited.common.name='Nila Raman';
    assert.equal(refresh('as').displayIdentity.name,'নিলা ৰামন');
    edited.translations=[{locale:'as',path:'/common/name',text:'Preferred spelling'}];
    assert.equal(refresh('as').displayIdentity.name,'Preferred spelling');
    assert.ok(html.includes("el('h1','',displayIdentity.name,'name')"));
    assert.ok(html.includes("el('h2','',displayIdentity.name,'heading')"));
    assert.ok(html.includes("'FN:'+escape(common.name)"));
  }
}

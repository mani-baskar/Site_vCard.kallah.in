// Injected into renderCard. This is interface language, independent of the owner's spoken languages.
const locales=@@LANGUAGES@@;
const localeByCode=new Map(locales.map(row=>[row.code,row]));
const localeKey='kallah.vcard.locale.v1';
function validLocale(tag){
  const code=String(tag||'').trim().toLowerCase().split(/[-_]/)[0];
  return localeByCode.has(code)?code:null;
}
let rememberedLocale;
try{rememberedLocale=localStorage.getItem(localeKey)}catch{}
let lang=validLocale(new URLSearchParams(location.search).get('lang'))||
  validLocale(rememberedLocale)||validLocale(source.default_locale)||'en';
let filterId, data, common, role, fields;

// The original Tamil labels are specific to each control. Other locales use a shared concise vocabulary.
const equivalentLabels=new Map(Object.entries({
  'Contact link not configured':'Link unavailable','Share text':'Share',
  'Leave a review':'Rate on Google','Social posts':'Posts','View original post':'Original post',
  'Search by product number or name':'Name or #007','Search by name or #007':'Name or #007',
  'No match. Check the number or name.':'No match','Play video previews':'Play',
  'Cancel loading previews':'Pause','Pause video previews':'Pause','Next video':'Next',
  'Previous post':'Previous','Next post':'Next','Please quote for these items.':'Please send a quote.',
  'Request a quote via':'Get quote','Send enquiry via':'Enquire','Enquiry':'Enquire',
  'Shorten the note or request fewer items at a time.':'Shorten the note.',
  'Add the recipient’s email in the To field before sending.':'Enter an email address.',
  'Directions':'Get directions','Business links':'Website','More articles':'Load more'
}));
function tr(en,ta){
  if(lang==='en')return en;
  if(lang==='ta'&&ta)return ta;
  const words=localeByCode.get(lang).labels;
  const key=equivalentLabels.get(en)||en;
  if(Object.hasOwn(words,key))return words[key];
  const count=/^(\d+)(?: of (\d+))? (posts|results)$/.exec(en);
  if(count)return count[1]+(count[2]?' / '+count[2]:'')+' '+words[count[3]==='posts'?'Posts':'Results'];
  if(en.startsWith('Share on '))return words.Share+' · '+en.slice(9);
  if(/^(Watch|View) on /.test(en))return words['View post']+' · '+en.split(' on ')[1];
  switch(en){
    case 'Hi ': case 'Hello ':return words.Hello+' ';
    case 'Hi {name}, I’d like to know more.':return words.Hello+' {name}, '+words['Please share more details.'];
    case 'Unable to create a QR code. Check the card link.':return 'QR · '+words['Link unavailable'];
    case 'View post ↗':return words['View post']+' ↗';
    case 'Open on ':return words['View post']+' · ';
    case 'Read on ':return words.Articles+' · ';
    case 'Photo carousel':return words['View post'];
    case 'Swipe right for next →':return words.Next+' →';
    case 'Find on Google Maps':return words.Search+' · Google Maps';
    case 'Google Business Profile':return 'Google Business';
    default:return en;
  }
}

function language(){
  const search=el('input','vc-locale-search');
  search.type='search';search.autocomplete='off';search.dir='auto';
  search.placeholder=tr('Search','தேடு');
  search.setAttribute('aria-label',search.placeholder);
  const list=el('div','vc-locale-list');
  list.id='vc-languages';list.setAttribute('role','group');
  list.setAttribute('aria-label',tr('Language','மொழி'));
  search.setAttribute('aria-controls',list.id);
  const empty=el('p','vc-locale-empty',tr('No match','மொழி கிடைக்கவில்லை'));
  empty.setAttribute('role','status');
  const fold=s=>s.normalize('NFC').toLowerCase().replace(/[\u064b-\u065f\u0670]/g,'').trim();
  function selectLocale(code){
    popup.close();
    lang=code;
    try{localStorage.setItem(localeKey,code)}catch{}
    // Keep an explicit deep link in sync, without adding language parameters to regular card links.
    try{
      const url=new URL(location.href);
      if(url.searchParams.has('lang')){
        url.searchParams.set('lang',code);
        history.replaceState(history.state,'',url);
      }
    }catch{}
    render();
    root.querySelector('.language')?.focus({preventScroll:true});
  }
  const rows=locales.map(({code,native,english,dir,aliases})=>{
    const row=button('','vc-locale-row',()=>selectLocale(code));
    row.dataset.locale=code;
    row.setAttribute('aria-pressed',String(code===lang));
    const name=el('bdi','',native);
    name.lang=code;name.dir=dir;
    const hint=el('bdi','vc-locale-hint',native===english?'':english);
    hint.lang='en';hint.dir='ltr';
    const mark=el('span','vc-locale-mark',code===lang?'✓':'');
    mark.setAttribute('aria-hidden','true');
    row.append(name,hint,mark);
    list.append(row);
    return {row,terms:fold([english,native,aliases,code].join(' '))};
  });
  empty.hidden=true;
  list.append(empty);
  search.addEventListener('input',()=>{
    const query=fold(search.value);
    for(const {row,terms} of rows)row.hidden=!terms.includes(query);
    empty.hidden=rows.some(({row})=>!row.hidden);
    list.scrollTop=0;
  });
  search.addEventListener('keydown',ev=>{
    const first=list.querySelector('button:not([hidden])');
    if(ev.isComposing||!first)return;
    if(ev.key==='Enter'){ev.preventDefault();first.click()}
    if(ev.key==='ArrowDown'){ev.preventDefault();first.focus()}
  });
  // Avoid summoning a software keyboard until the visitor taps Search.
  if(matchMedia('(pointer:coarse)').matches){
    list.tabIndex=-1;list.autofocus=true;
  }
  show(tr('Language','மொழி'),search,list);
}

// Display only. Keep phone book entries, outbound messages, URLs and editable values independent.
const cardNameForScript=(()=>{
  // Each row uses the same phonetic order. Upper case in the pronunciation hints
  // distinguishes long vowels, retroflex sounds, aspiration and the Tamil zh.
  const vowels='aAiIuUeEWoOQ';
  const consonants='kKgGxcCjJYTDNtHdFnpPbBmyrlvSshLZRfz';
  const split=s=>s.split(' ').map(v=>v==='_'?'':v);
  function script(chars,initial,marks,stop,doctor){
    const letters=split(chars), independent=split(initial), signs=split(marks);
    return {letters,independent,signs,stop,doctor};
  }
  const scripts={
    ta:script('க க க க ங ச ச ஜ ஜ ஞ ட ட ண த த த த ந ப ப ப ப ம ய ர ல வ ஷ ஸ ஹ ள ழ ற ஃப ஜ',
      'அ ஆ இ ஈ உ ஊ எ ஏ ஐ ஒ ஓ ஔ','_ ா ி ீ ு ூ ெ ே ை ொ ோ ௌ','்','டாக்டர்'),
    hi:script('क ख ग घ ङ च छ ज झ ञ ट ड ण त थ द ध न प फ ब भ म य र ल व श स ह ळ ऴ र फ़ ज़',
      'अ आ इ ई उ ऊ ए ए ऐ ओ ओ औ','_ ा ि ी ु ू े े ै ो ो ौ','्','डॉ.'),
    bn:script('ক খ গ ঘ ঙ চ ছ জ ঝ ঞ ট ড ণ ত থ দ ধ ন প ফ ব ভ ম য র ল ভ শ স হ ল ল র ফ জ',
      'অ আ ই ঈ উ ঊ এ এ ঐ ও ও ঔ','_ া ি ী ু ূ ে ে ৈ ো ো ৌ','্','ডাঃ'),
    gu:script('ક ખ ગ ઘ ઙ ચ છ જ ઝ ઞ ટ ડ ણ ત થ દ ધ ન પ ફ બ ભ મ ય ર લ વ શ સ હ ળ ઝ ર ફ ઝ',
      'અ આ ઇ ઈ ઉ ઊ એ એ ઐ ઓ ઓ ઔ','_ ા િ ી ુ ૂ ે ે ૈ ો ો ૌ','્','ડૉ.'),
    kn:script('ಕ ಖ ಗ ಘ ಙ ಚ ಛ ಜ ಝ ಞ ಟ ಡ ಣ ತ ಥ ದ ಧ ನ ಪ ಫ ಬ ಭ ಮ ಯ ರ ಲ ವ ಶ ಸ ಹ ಳ ಳ ರ ಫ ಜ',
      'ಅ ಆ ಇ ಈ ಉ ಊ ಎ ಏ ಐ ಒ ಓ ಔ','_ ಾ ಿ ೀ ು ೂ ೆ ೇ ೈ ೊ ೋ ೌ','್','ಡಾ.'),
    ml:script('ക ഖ ഗ ഘ ങ ച ഛ ജ ഝ ഞ ട ഡ ണ ത ഥ ദ ധ ന പ ഫ ബ ഭ മ യ ര ല വ ശ സ ഹ ള ഴ റ ഫ സ',
      'അ ആ ഇ ഈ ഉ ഊ എ ഏ ഐ ഒ ഓ ഔ','_ ാ ി ീ ു ൂ െ േ ൈ ൊ ോ ൗ','്','ഡോ.'),
    te:script('క ఖ గ ఘ ఙ చ ఛ జ ఝ ఞ ట డ ణ త థ ద ధ న ప ఫ బ భ మ య ర ల వ శ స హ ళ ళ ర ఫ జ',
      'అ ఆ ఇ ఈ ఉ ఊ ఎ ఏ ఐ ఒ ఓ ఔ','_ ా ి ీ ు ూ ె ే ై ొ ో ౌ','్','డా.'),
    or:script('କ ଖ ଗ ଘ ଙ ଚ ଛ ଜ ଝ ଞ ଟ ଡ ଣ ତ ଥ ଦ ଧ ନ ପ ଫ ବ ଭ ମ ଯ ର ଲ ୱ ଶ ସ ହ ଳ ଳ ର ଫ ଜ',
      'ଅ ଆ ଇ ଈ ଉ ଊ ଏ ଏ ଐ ଓ ଓ ଔ','_ ା ି ୀ ୁ ୂ େ େ ୈ ୋ ୋ ୌ','୍','ଡା.'),
    pa:script('ਕ ਖ ਗ ਘ ਙ ਚ ਛ ਜ ਝ ਞ ਟ ਡ ਣ ਤ ਥ ਦ ਧ ਨ ਪ ਫ ਬ ਭ ਮ ਯ ਰ ਲ ਵ ਸ਼ ਸ ਹ ਲ਼ ਲ ਰ ਫ਼ ਜ਼',
      'ਅ ਆ ਇ ਈ ਉ ਊ ਏ ਏ ਐ ਓ ਓ ਔ','_ ਾ ਿ ੀ ੁ ੂ ੇ ੇ ੈ ੋ ੋ ੌ','੍','ਡਾ.'),
    mni:script('ꯀ ꯈ ꯒ ꯘ ꯉ ꯆ ꯆ ꯖ ꯓ ꯅ ꯇ ꯗ ꯅ ꯇ ꯊ ꯗ ꯙ ꯅ ꯄ ꯐ ꯕ ꯚ ꯃ ꯌ ꯔ ꯂ ꯋ ꯁ ꯁ ꯍ ꯂ ꯖ ꯔ ꯐ ꯖ',
      'ꯑ ꯑꯥ ꯏ ꯏ ꯎ ꯎ ꯑꯦ ꯑꯦ ꯑꯩ ꯑꯣ ꯑꯣ ꯑꯧ','_ ꯥ ꯤ ꯤ ꯨ ꯨ ꯦ ꯦ ꯩ ꯣ ꯣ ꯧ','꯭','ꯗꯥꯛꯇꯔ'),
    sat:script('ᱠ ᱠᱷ ᱜ ᱜᱷ ᱝ ᱪ ᱪᱷ ᱡ ᱡᱷ ᱧ ᱴ ᱰ ᱬ ᱛ ᱛᱷ ᱫ ᱫᱷ ᱱ ᱯ ᱯᱷ ᱵ ᱵᱷ ᱢ ᱭ ᱨ ᱞ ᱣ ᱥ ᱥ ᱦ ᱲ ᱞ ᱨ ᱯᱷ ᱡ',
      'ᱚ ᱟ ᱤ ᱤ ᱩ ᱩ ᱮ ᱮ ᱟᱭ ᱳ ᱳ ᱟᱣ','ᱚ ᱟ ᱤ ᱤ ᱩ ᱩ ᱮ ᱮ ᱟᱭ ᱳ ᱳ ᱟᱣ','','ᱰᱚᱠᱴᱚᱨ'),
    ur:script('ک کھ گ گھ نگ چ چھ ج جھ نی ٹ ڈ ن ت تھ د دھ ن پ پھ ب بھ م ی ر ل و ش س ہ ل ژ ر ف ز',
      'ا آ اِ ای اُ او اے اے اَے او او اَو','_ ا ِ ی ُ و ے ے َی و و َو','','ڈاکٹر'),
    sd:script('ڪ ک گ گهه ڱ چ ڇ ج جهه ڃ ٽ ڊ ڻ ت ٿ د ڌ ن پ ڦ ب ڀ م ي ر ل و ش س ھ ڙ ژ ر ف ز',
      'ا آ اِ اي اُ او اي اي اَي او او اَو','_ ا ِ ي ُ و ي ي َي و و َو','','ڊاڪٽر')
  };
  scripts.as={...scripts.bn,letters:scripts.bn.letters.map(c=>c==='র'?'ৰ':c)};
  scripts.as.letters[consonants.indexOf('v')]='ৱ';
  scripts.ks={...scripts.ur,doctor:'ڈاکٹر'};
  const targetCode=code=>['hi','brx','doi','kok','mai','mr','ne','sa'].includes(code)?'hi':code;
  // Common spellings where the Latin letters alone don't encode length or pronunciation.
  const pronunciations=new Map(Object.entries({
    nila:'nilA',raman:'rAman',vaan:'vAn',clinic:'klinik',leela:'lIlA',rajan:'rAjan',
    mira:'mIrA',venn:'ven',hari:'hari',muthu:'muttu',aran:'araN',dev:'dEv',
    yazhini:'yAZini',tara:'tArA',ilan:'iLan',malini:'mAlini',das:'dAs',kavin:'kavin',velan:'vElan',
    mayilthari:'mayiltaRi',silks:'silks',kaveri:'kAvEri',crumb:'kramb',ilai:'ilW',
    tiffin:'Tipan',house:'hAus',aaram:'Aram',fine:'fWn',jewels:'juvels',
    techy:'Teki',solutions:'solyUSans',the:'da',river:'rivar',desk:'Desk',
    roam:'rOm',with:'vit',ravi:'ravi',mullai:'mullW',college:'kAlEj',trichy:'trici',pedals:'peDals',
    little:'liTTil',grove:'grOv',school:'skUl',semmalar:'semmalar',temple:'Tempil',siragu:'siRagu',trust:'TrasT',
    manikandan:'maNikaNDan',mani:'maNi',baskar:'bAskar',bhaskar:'BAskar',kumar:'kumAr',
    vijay:'vijay',arun:'aruN',priya:'priyA',lakshmi:'lakSmi',ram:'rAm',raja:'rAjA',karthik:'kArttik',
    kavitha:'kavitA',deepa:'dIpA',sharma:'SarmA',krishna:'kriSNA',suresh:'surES',ramesh:'ramES',
    mohan:'mOhan',murugan:'murugan',kallah:'kallA',india:'indiyA',bakery:'bEkari',studio:'sTUDiyO'
  }));
  const sounds=new Map(Object.entries({
    shri:'SrI',sri:'srI',chh:'C',tth:'tt',sch:'sk',ng:'x',ch:'c',sh:'S',zh:'Z',th:'t',
    dh:'d',bh:'B',ph:'f',kh:'K',gh:'G',jh:'J',gn:'Y',ck:'k',aa:'A',ee:'I',ii:'I',
    oo:'U',uu:'U',ai:'W',au:'Q',ow:'Q',ou:'Q',ay:'ay',qu:'kv',x:'ks',q:'k',w:'v'
  }));
  function soundOf(word){
    const s=word.toLowerCase();
    if(pronunciations.has(s))return pronunciations.get(s);
    let out='';
    for(let i=0;i<s.length;){
      let size=Math.min(4,s.length-i);
      while(size>1&&!sounds.has(s.slice(i,i+size)))--size;
      let value=sounds.get(s.slice(i,i+size))||s[i];
      if(size===1){
        if(value==='c')value=/[eiy]/.test(s[i+1]||'')?'s':'k';
        if(value==='a'&&i===s.length-1)value='A';
        if(value==='y'&&i===s.length-1&&i&&!vowels.includes(s[i-1]))value='i';
      }
      out+=value;i+=size;
    }
    return out;
  }
  const finals={ml:{n:'ൻ',N:'ൺ',r:'ർ',l:'ൽ',L:'ൾ',m:'ം'},
    mni:{n:'ꯟ',x:'ꯡ',k:'ꯛ',l:'ꯜ',t:'ꯠ',m:'ꯝ',p:'ꯞ',h:'ꯍ'}};
  const tamilSpellings=new Map(Object.entries({
    klinik:'கிளினிக்',trici:'திருச்சி',lakSmi:'லட்சுமி',
    dEv:'தேவ்',kAvEri:'காவேரி',klab:'கிளப்',skUl:'ஸ்கூல்',bEkari:'பேக்கரி',
    sTUDiyO:'ஸ்டுடியோ',solyUSans:'சொல்யூஷன்ஸ்',
    srI:'ஸ்ரீ',SrI:'ஸ்ரீ',kriSNA:'கிருஷ்ணா',Teki:'டெக்கி',vijay:'விஜய்',
    rAjA:'ராஜா',TrasT:'டிரஸ்ட்',juvels:'ஜுவல்ஸ்',Tipan:'டிபன்',kramb:'க்ரம்ப்',
    siRagu:'சிறகு',vidyA:'வித்யா'
  }));
  function writeSounds(phones,tag){
    if(tag==='gu'&&phones.endsWith('i'))phones=phones.slice(0,-1)+'I';
    if(tag==='hi'){
      if(phones.endsWith('i')&&!['hari','ravi'].includes(phones))phones=phones.slice(0,-1)+'I';
      phones=phones.replaceAll('Z','L');
      if(phones==='Tipan')phones='Tifin';
      if(phones==='fWn')phones='fAin';
    }
    if(tag==='ta'&&tamilSpellings.has(phones))return tamilSpellings.get(phones);
    const t=scripts[tag];
    let result='';
    for(let i=0;i<phones.length;i++){
      const p=phones[i],next=phones[i+1]||'',v=vowels.indexOf(p);
      if(v>=0){result+=t.independent[v];continue}
      let c=t.letters[consonants.indexOf(p)];
      if(!c)return '';
      if(tag==='ta'){
        if(p==='n'&&i&&!['t','d','H','F'].includes(next))c='ன';
        if(!i&&p==='s'&&next&&vowels.includes(next))c='ச';
      }
      if((tag==='te'||tag==='kn')&&((p==='N'&&['T','D'].includes(next))||(p==='n'&&['t','d'].includes(next)))){
        result+=tag==='te'?'ం':'ಂ';continue;
      }
      if(!next&&finals[tag]?.[p]){result+=finals[tag][p];continue}
      if(tag==='mni'&&next&&!vowels.includes(next)&&finals.mni[p]){result+=finals.mni[p];continue}
      if(tag==='pa'&&next===p){result+='ੱ';continue}
      result+=c;
      if(next&&vowels.includes(next)){
        const sign=t.signs[vowels.indexOf(next)];
        const medial=(tag==='ur'||tag==='ks')&&i+2<phones.length;
        result+=medial&&sign==='ے'?'ی':sign;
        i++;
      }else if(next||['ta','ml','te','kn','mni'].includes(tag))result+=t.stop;
    }
    return result;
  }
  // A Tamil spelling may be the only value on a published profile. Prefer known
  // pronunciations when reversing that script, which has shared letters for k/g etc.
  const tamilWords=new Map();
  for(const [word,sound] of pronunciations){
    const spelling=writeSounds(sound,'ta');
    if(!tamilWords.has(spelling))tamilWords.set(spelling,{word,sound});
  }
  function fromTamil(word,tag){
    if(tag==='ta')return word;
    if(word==='டாக்டர்')return tag==='en'?'Dr.':scripts[tag].doctor;
    const known=tamilWords.get(word);
    let phones=known?.sound||'';
    if(!known){
      const t=scripts.ta,letters=Array.from(word.normalize('NFC'));
      for(let i=0;i<letters.length;i++){
        const ch=letters[i],v=t.independent.indexOf(ch);
        if(v>=0){phones+=vowels[v];continue}
        const index=t.letters.indexOf(ch),next=letters[i+1];
        if(ch==='ன')phones+='n';
        else if(index>=0)phones+=consonants[index];
        else return word;
        if(next===t.stop){i++;continue}
        const mark=t.signs.indexOf(next);
        phones+=mark>0?vowels[mark]:'a';
        if(mark>0)i++;
      }
    }
    if(tag!=='en')return writeSounds(phones,tag)||word;
    const latin={A:'a',I:'ee',U:'oo',E:'e',O:'o',W:'ai',Q:'au',x:'ng',Y:'ny',c:'ch',S:'sh',Z:'zh'};
    const text=known?.word||Array.from(phones,p=>latin[p]||p.toLowerCase()).join('');
    return text.charAt(0).toUpperCase()+text.slice(1);
  }
  function romanName(word,tag){
    const lower=word.toLowerCase();
    // Preserve initials, abbreviated credentials and mixed-case brands.
    if(word.length<=1||(!pronunciations.has(lower)&&(/^[A-Z]{2,5}$/.test(word)||/[a-z][A-Z]/.test(word))))return word;
    const phones=soundOf(word);
    return writeSounds(phones,tag)||word;
  }
  return function(value,language){
    const tag=targetCode(language);
    if(!value||(tag!=='en'&&!Object.hasOwn(scripts,tag)))return value;
    return value.replace(/https?:\/\/\S+|[\w.+-]+@[\w.-]+|[\p{L}\p{M}\d_]+\.?/gu,token=>{
      if(/^[\u0b80-\u0bff]+\.?$/u.test(token)){
        const end=token.endsWith('.')?'.':'';
        return fromTamil(end?token.slice(0,-1):token,tag)+end;
      }
      if(tag==='en'||!/^[a-z]+\.?$/i.test(token))return token;
      if(/^dr\.?$/i.test(token))return scripts[tag].doctor;
      const dot=token.endsWith('.');
      return romanName(dot?token.slice(0,-1):token,tag)+(dot?'.':'');
    });
  };
})();

// Never transliterate a spelling supplied by the owner, even an intentional Latin brand.
function namesForCard(record,profile,activeRole,language){
  const localized=(text,path)=>record.translations?.some(row=>
    row.locale===language&&row.path===path&&typeof row.text==='string'
  )?text:cardNameForScript(text,language);
  const index=record.roles.findIndex(item=>item.id===activeRole.id);
  return {
    name:localized(profile.name,'/common/name'),
    company:localized(activeRole.company,'/roles/'+index+'/company')
  };
}
let displayIdentity;

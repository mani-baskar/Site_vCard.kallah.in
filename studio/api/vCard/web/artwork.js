// This runs in the rendered card, including previews. Only the active design is present.
function picture(slot, fallback, alt, style) {
  const own=common[slot], sample=source.card_id==='preview_'+source.template_id;
  const starter=common['starter_'+slot.replace('_url','')];
  const original=(sample||starter)?art[fallback]:'';
  const url=(sample?'':(own?.startsWith('data:image/webp;base64,')?own:web(own)))||original;
  if(!url)return null;
  const img=photo(url,alt||'',style);
  img.dataset.slot=slot;
  const frame=common.framing?.[slot];
  if(frame){
    img.style.objectFit=frame.fit;
    img.style.objectPosition=frame.x+'% '+frame.y+'%';
  }
  img.onerror=()=>img.remove();
  return img;
}

function decorateHeader(h,back,intro){
  const cover=picture('banner_url','banner',common.banner_alt,'hero-frame');
  const accent=art.dual?picture('accent_url','accent','','edge-art'):null;
  if(cover||accent){
    h.append(back);
    if(cover){
      cover.fetchPriority='high';
      back.append(cover);
    }
    if(accent)back.append(accent);
    if(art.dual&&accent&&cover)h.classList.add('paired');
  }else h.classList.add('plain');
  const brand=picture('logo_url','emblem',common.logo_alt,'emblem');
  const person=picture('profile_url','portrait',common.profile_alt,'portrait');
  {
    const row=el('div','brand-lockup');
    if(brand)row.append(brand);
    else if(!person){
      const company=role.company||common.name;
      const initials=company.trim().split(/\s+/).slice(0,2).map(word=>Array.from(word)[0]).join('').toUpperCase();
      const monogram=el('span','brand-initial',initials||'K');
      monogram.dataset.slot='logo_url';monogram.setAttribute('aria-hidden','true');row.append(monogram)
    }
    if(person)row.append(person);
    intro.append(row);
  }
}

function finishArt(main,foot){
  if(!art.dual){
    const story=main.querySelector('.profile-story');
    const detail=picture('accent_url','accent','','story-art');
    if(detail&&story){
      detail.loading='lazy';
      story.append(detail);
    }
  }
  const image=picture('footer_url','footer','','foot-art');
  if(image){
    image.loading='lazy';
    foot.querySelector('.visit').prepend(image);
  }
  if(!business()){
    main.classList.add('portfolio');
    const story=main.querySelector('.profile-story');
    if(story)main.prepend(story);
  }
}

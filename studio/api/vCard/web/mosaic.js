// The server identifies ambiguous /p/ links. The original URL remains the cache key.
function mediaRef(item){
  return post(sourceFor(item)?.canonical||item.url);
}
function wallShape(item){
  const state=sourceFor(item), key=platform(item);
  if(state?.mode==='photo')return 'square';
  if(key==='youtube')return /\/shorts\//.test(item.url)?'tall':'wide';
  if(state?.width&&state?.height){
    const ratio=state.width/state.height;
    return ratio<.86?'tall':ratio>1.16?'wide':'square';
  }
  if(key==='instagram')return /\/reels?\//.test(item.url)||state?.kind==='video'?'tall':'square';
  if(key==='facebook'&&/\/reel\//.test(item.url))return 'tall';
  if(key==='linkedin'||state?.mode==='clip'||/\/(?:watch|videos|plugins\/video\.php)/.test(item.url))return 'wide';
  return 'square';
}
function isFilm(item){
  const state=sourceFor(item);
  if(state?.mode==='photo')return false;
  if(platform(item)==='instagram')return !!state?.video||state?.kind==='video'||/\/(?:reels?|tv)\//.test(item.url);
  return !!state?.video||platform(item)==='youtube'||['video','reel'].includes(item.kind);
}
function setShape(tile){
  const shape=wallShape(tile.entry);
  if(tile.dataset.shape===shape)return;
  tile.dataset.shape=shape;
  if(tile.isConnected)wall?.layout();
}
function measureClip(tile,video){
  const state=sourceFor(tile.entry);
  if(!state||!video.videoWidth||!video.videoHeight)return;
  state.width=video.videoWidth;state.height=video.videoHeight;
  setShape(tile);
}

// Photos may fill one spare cell beside a film. Never stretch the media itself.
// Try both source order and paired portraits, keeping the first equally dense result.
function packTiles(shapes,cols,firstShort){
  const count=s=>shapes.filter(v=>v===s).length;
  const ids=shapes.map((_,i)=>i), photos=ids.filter(i=>shapes[i]==='square');
  const variants=[shapes];
  if(photos.length&&count('tall')%2&&photos.length%2){
    const paired=shapes.slice();
    paired[photos[0]]='tall';
    variants.push(paired);
  }
  let best;
  for(const sequence of variants){
    for(const paired of [false,true]){
      const cells=[], slots=[];
      const rank=i=>2*Math.floor(i/pageSize)+(sequence[i]==='tall'?-1:0);
      const order=paired?ids.slice().sort((a,b)=>rank(a)-rank(b)):ids;
      let cost=0;
      for(const i of order){
        const w=sequence[i]==='wide'?2:1, h=sequence[i]==='tall'?2:1;
        let p=0;
        while(p%cols+w>cols||cells[p]||w===2&&cells[p+1]||h===2&&cells[p+cols]||i===firstShort&&p%cols!==0)p++;
        cells[p]=true;
        if(w===2)cells[p+1]=true;
        if(h===2)cells[p+cols]=true;
        slots[i]={x:p%cols+1,y:Math.floor(p/cols)+1,w,h};
        cost+=Math.abs(p-i*2);
      }
      // Prefer holes at the very end to holes between unrelated posts.
      const gaps=cells.length-cells.filter(Boolean).length;
      const penalty=Math.ceil(cells.length/cols)*100000+gaps*5000+cost+(sequence!==shapes?10:0);
      if(!best||penalty<best.penalty)best={penalty,slots};
    }
  }
  return best.slots;
}
// A filtered pair can leave half the wall empty in the square-cell layout.
// Stack mixed formats on phones and size the desktop tracks by media aspect.
function layoutGroupPair(grid,tiles,shapes,width,gap){
  if(!grid.classList.contains('group-results')||tiles.length!==2||shapes[0]===shapes[1]||!shapes.includes('wide')){
    grid.style.gridTemplateRows='';
    return false;
  }
  const stacked=width<680;
  const ratios=shapes.map(s=>s==='wide'?16/9:s==='tall'?9/16:1);
  grid.style.gridTemplateColumns=stacked?'minmax(0,1fr)':ratios.map(n=>'minmax(200px,'+n+'fr)').join(' ');
  grid.style.gridTemplateRows=stacked?
    ratios.map(n=>'minmax('+Math.min(width/n,520)+'px,auto)').join(' '):
    'minmax('+Math.min((width-gap)/(ratios[0]+ratios[1]),560)+'px,auto)';
  tiles.forEach((tile,i)=>{
    tile.style.gridColumn=String(stacked?1:i+1);
    tile.style.gridRow=String(stacked?i+1:1);
  });
  return true;
}
function layoutMosaic(grid){
  const tiles=Array.from(grid.children);
  if(!grid.isConnected||!tiles.length)return;
  const shapes=tiles.map(t=>t.dataset.shape);
  const gap=parseFloat(getComputedStyle(grid).columnGap)||0;
  const wide=shapes.includes('wide'), tall=shapes.includes('tall');
  const short=tiles.findIndex(t=>t.dataset.shape==='tall'&&platform(t.entry)==='youtube');
  grid.classList.toggle('portrait-only',tall&&!wide);
  const w=grid.clientWidth;
  if(layoutGroupPair(grid,tiles,shapes,w,gap)){scheduleLoops();return}
  const units=shapes.reduce((n,s)=>n+(s==='square'?1:2),0);
  let cols=w>=1210&&tiles.length>=6&&units>8?6:w>=720&&units>=4?4:2;
  if(short>=0&&w<4*200+3*gap)cols=w>=606&&tiles.length>=3?3:2;
  if(!wide&&tiles.length<cols)cols=tiles.length;
  if(tiles.length===1)cols=wide?2:1;
  const unit=(w-(cols-1)*gap)/cols;
  const narrow=short>=0&&cols===2&&unit<200&&w>=303;
  grid.style.setProperty('--columns',cols);
  grid.style.setProperty('--row',unit+'px');
  grid.style.gridTemplateColumns=narrow?'200px minmax(0,1fr)':'';
  const slots=packTiles(shapes,cols,narrow?short:-1);
  for(const [i,tile] of tiles.entries()){
    const {x,y,w,h}=slots[i];
    tile.style.gridColumn=x+' / span '+w;
    tile.style.gridRow=y+' / span '+h;
  }
  scheduleLoops();
}

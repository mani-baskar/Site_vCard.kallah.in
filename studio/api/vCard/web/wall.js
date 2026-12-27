  function layout(){
    if(!stopped)layoutMosaic(grid);
  }
  function syncItems(){
    const cards=Array.from(grid.children);
    queue=cards.filter(t=>platform(t.entry)==='youtube');
    if(queue.length){
      if(!stopLoops&&!document.hidden)youtubeAPI();
      if(!observer&&window.IntersectionObserver){
        observer=new IntersectionObserver(scheduleLoops,{threshold:[0,.45,.5,.55,.65,1]});
      }
      for(const film of queue)observer?.observe(film);
    }
    grid.classList.toggle('single',cards.length===1);
    if(!resize&&window.ResizeObserver){
      resize=new ResizeObserver(layout);
      resize.observe(grid);
    }
    queueMicrotask(layout);
  }
  function visible(tile){
    if(!tile?.isConnected||stopped||stopLoops||popup.open||document.hidden)return false;
    const r=tile.getBoundingClientRect();
    const h=r.height-(parseFloat(getComputedStyle(grid).getPropertyValue('--rail'))||48);
    if(r.width<200||h<200)return false;
    const overlap=(a,b,max)=>Math.max(0,Math.min(b,max)-Math.max(a,0));
    return overlap(r.left,r.right,innerWidth)*overlap(r.top,r.top+h,innerHeight)>r.width*h*.5;
  }
  function eligible(){
    return visible(lead);
  }
  function halt(){
    const was=active;active=null;
    if(!was)return;
    clearTimeout(was.deadline);clearTimeout(was.next);
    clearTimeout(was.check);clearTimeout(was.recheck);
    was.cancel.abort();
    try{was.player?.destroy()}catch{}
    slot.replaceChildren();
    lead.classList.remove('has-frame');
    delete lead.dataset.playback;updateToggle();
  }
  function selectFilm(tile){
    if(lead===tile)return;
    halt();
    lead?.classList.remove('featured');
    slot.remove();controls.remove();
    lead=tile;
    if(!lead)return;
    lead.classList.add('featured');
    lead.append(slot,controls);
    caption();
  }
  function advance(manual=false,broken=false){
    if(!lead||stopped)return;
    const i=queue.indexOf(lead);
    const rest=queue.slice(i+1).concat(queue.slice(0,i));
    const next=rest.find(t=>visible(t)&&(manual||!faults.has(t.entry.id)))||(manual?rest[0]:null);
    if(!next){
      if(!broken&&active?.started&&!active.hold){
        if(active.player?.getPlayerState?.()===0&&active.player.isMuted())active.player.playVideo();
        clearTimeout(active.next);
        active.next=setTimeout(advance,4500);
      }
      return;
    }
    if(!manual&&!broken&&(document.fullscreenElement||document.activeElement===active?.frame||
       (matchMedia('(hover: hover)').matches&&(next.matches(':hover')||controls.matches(':hover'))))){
      if(active)active.next=setTimeout(advance,2400);
      return;
    }
    if(manual){
      faults.delete(next.entry.id);
      if(!visible(next))next.scrollIntoView({behavior:'instant',block:'center'});
      if(!visible(next)){openTile(next.entry);return}
    }
    selectFilm(next);
    scheduleLoops();
  }
  function sync(){
    if(!eligible()||faults.has(lead.entry.id)){
      selectFilm(queue.find(t=>visible(t)&&!faults.has(t.entry.id))||null);
    }
    if(!lead||active)return;
    skip.hidden=queue.length<2;

// Share the allowlisted player and public-link parser between the editor and all designs.
function post(value, nested=false){
  if(!value||value.length>1500)return null;
  let u;
  try{u=new URL(value)}catch{return null}
  if(u.protocol!=='https:'||u.port||u.username||u.password)return null;
  const host=u.hostname.replace(/^(www|m)\./,''), path=u.pathname;
  const result=(key,href,src='')=>({key,href,src});
  let m;
  if(host==='instagram.com'&&(m=/^\/(p|reels?|tv)\/([\w-]{3,64})(?:\/embed(?:\/captioned)?)?\/?$/.exec(path))){
    const base='https://www.instagram.com/'+(m[1]==='reels'?'reel':m[1])+'/'+m[2]+'/';
    return result('instagram',base,base+'embed/');
  }
  if(['youtube.com','youtu.be','youtube-nocookie.com'].includes(host)){
    const id=host==='youtu.be'?path.split('/')[1]:path==='/watch'?u.searchParams.get('v'):path.match(/^\/(?:shorts|live|embed)\/([\w-]+)\/?$/)?.[1];
    if(/^[\w-]{11}$/.test(id||'')){
      const player=new URL('https://www.youtube-nocookie.com/embed/'+id);
      for(const key of ['start','end'])if(/^\d{1,7}$/.test(u.searchParams.get(key)||''))player.searchParams.set(key,u.searchParams.get(key));
      return result('youtube','https://www.youtube.com/watch?v='+id,player.href);
    }
  }
  if(host==='facebook.com'){
    if(!nested&&/^\/plugins\/(video|post)\.php$/.test(path)){
      const inner=post(u.searchParams.get('href'),true);
      if(inner?.key!=='facebook'||!inner.src)return null;
      return result('facebook',inner.href,'https://www.facebook.com'+path+'?href='+encodeURIComponent(inner.href));
    }
    let base='https://www.facebook.com', video=false;
    if((m=/^\/([\w.-]+)\/(posts|videos)\/([\w-]+)\/?$/.exec(path))){
      base+='/'+m[1]+'/'+m[2]+'/'+m[3];video=m[2]==='videos';
    }else if(/^\/watch\/?$/.test(path)&&/^\d+$/.test(u.searchParams.get('v')||'')){
      base+='/watch/?v='+u.searchParams.get('v');video=true;
    }else if(/^\/reel\/\d+\/?$/.test(path)){
      base+=path;video=true;
    }else if(/^\/(permalink|story)\.php$/.test(path)&&/^\d+$/.test(u.searchParams.get('id')||'')&&/^[\w-]+$/.test(u.searchParams.get('story_fbid')||'')){
      base+='/permalink.php?story_fbid='+u.searchParams.get('story_fbid')+'&id='+u.searchParams.get('id');
    }else if(/^\/share\/(?:[prv]\/)?[\w-]+\/?$/.test(path)){
      return result('facebook',base+path);
    }else return null;
    return result('facebook',base,'https://www.facebook.com/plugins/'+(video?'video':'post')+'.php?href='+encodeURIComponent(base)+'&show_text=true');
  }
  if(host==='linkedin.com'||/^[a-z]{2}\.linkedin\.com$/.test(host)){
    let urn=path.match(/^\/(?:embed\/)?feed\/update\/urn:li:((?:share|activity|ugcPost):\d{10,22})\/?$/)?.[1];
    const id=path.match(/^\/posts\/[^/]+-activity-(\d{10,22})(?:-[\w-]+)?\/?$/)?.[1];
    if(id)urn='activity:'+id;
    if(urn)return result('linkedin','https://www.linkedin.com'+(id?path:'/feed/update/urn:li:'+urn+'/'),'https://www.linkedin.com/embed/feed/update/urn:li:'+urn+(u.searchParams.get('compact')==='1'?'?compact=1':''));
  }
  return null;
}

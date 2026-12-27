"""Bounded metadata for known post hosts only. Never proxy arbitrary article URLs."""
from functools import lru_cache
from html.parser import HTMLParser
import json
import time
import re
import hashlib
import os
import secrets
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from .model import THEMES, check, post_url

HOSTS={'www.instagram.com':('.cdninstagram.com','.fbcdn.net'),
       'www.facebook.com':('.fbcdn.net',),'www.linkedin.com':('.licdn.com',)}


class Meta(HTMLParser):
    def __init__(self, linkedin_embed=False):
        super().__init__()
        self.tags={}
        self.linkedin_embed=linkedin_embed
        self.player_seen=False

    def handle_starttag(self, tag, attrs):
        if tag=='meta':
            a=dict(attrs)
            self.tags.setdefault(a.get('property'),a.get('content',''))
        elif tag=='video' and self.linkedin_embed and not self.player_seen:
            # Only the public player in this post's own embed. Do not follow scripts or redirects.
            self.player_seen=True
            a=dict(attrs)
            self.tags['player:poster']=a.get('poster') or ''
            raw=a.get('data-sources') or ''
            try:
                variants=json.loads(raw) if len(raw)<65536 else []
            except (ValueError,RecursionError):
                return
            if not isinstance(variants,list):
                return
            for option in variants[:12]:
                if not isinstance(option,dict) or option.get('type')!='video/mp4':
                    continue
                url=option.get('src')
                if isinstance(url,str) and re.fullmatch(r'https://[a-zA-Z0-9.-]+\.licdn\.com/[^\\\s"<>]{1,4000}',url):
                    self.tags['player:clip']=url
                    break


def instagram_media(page, shortcode):
    """Read only the requested top-level post. An album can itself contain clips."""
    # Some embeds carry the media object in a JSON string inside the HTML.
    for depth in range(2):
        m=re.search(r'"shortcode_media"\s*:\s*\{',page)
        if m:
            try:
                media=json.JSONDecoder().raw_decode(page[m.end()-1:])[0]
            except (ValueError,RecursionError):
                return {}
            if media.get('shortcode') != shortcode:
                return {}
            break
        if depth==0 and r'\"shortcode_media\"' in page:
            page=page.replace(r'\"','"').replace('\\\\','\\')
        else:
            return {}
    else:
        return {}
    result={}
    def unescape(value):
        if isinstance(value,str) and value.startswith(r'https:\/\/'):
            try:
                return json.loads('"'+value+'"')
            except ValueError:
                return None
        return value
    poster=unescape(media.get('display_url'))
    if isinstance(poster,str) and re.fullmatch(r'https://[a-zA-Z0-9.-]+\.(?:cdninstagram\.com|fbcdn\.net)/[^\s"<>\\]{1,4000}',poster):
        result['src']=poster
    kind=media.get('__typename')
    if kind=='GraphSidecar' or media.get('edge_sidecar_to_children'):
        return dict(result,mode='photo',kind='carousel')
    if kind=='GraphImage' or media.get('is_video') is False:
        return dict(result,mode='photo',kind='photo')
    if kind!='GraphVideo' and media.get('is_video') is not True:
        return result
    result.update(kind='video',canonical=post_url('https://www.instagram.com/reel/'+shortcode+'/'))
    dims=media.get('dimensions')
    if isinstance(dims,dict):
        w,h=dims.get('width'),dims.get('height')
        if type(w) is int and type(h) is int and 0<min(w,h)<=max(w,h)<=32768:
            result.update(width=w,height=h)
    if 'Watch on Instagram' in page:
        return dict(result,mode='external')
    url=unescape(media.get('video_url'))
    if isinstance(url,str) and len(url)<=4096 and re.fullmatch(
            r'https://[a-zA-Z0-9.-]+\.cdninstagram\.com/[^?#\s\\]+\.mp4(?:\?[^\\\s"<>]+)?',url):
        result.update(mode='clip',video=url)
    return result


def public_reel(post):
    """Use only a playable source supplied by this exact public embed."""
    from requests import get
    m=re.fullmatch(r'/(reel|p|tv)/([a-zA-Z0-9_-]{3,64})/?',urlsplit(post_url(post)).path)
    if not m:
        return {}
    url='https://www.instagram.com/'+m[1]+'/'+m[2]+'/embed/'
    try:
        with get(url,timeout=(1.5,3),allow_redirects=False,stream=True,
                 headers={'User-Agent':'KallahVCard/1.0 (+https://vcard.kallah.in/)'}) as response:
            if response.status_code!=200 or 'text/html' not in response.headers.get('Content-Type',''):
                return {}
            chunks=[]
            start=time.monotonic()
            for i,part in enumerate(response.iter_content(32768)):
                if i>150 or time.monotonic()-start>4:
                    return {}
                chunks.append(part)
        page=b''.join(chunks).decode('utf8','replace')
        return instagram_media(page,m[2])
    except Exception:
        return {}


@lru_cache(320)
def lookup(url, window):
    from requests import get
    u=urlsplit(url)
    if u.hostname=='www.facebook.com' and u.path in ('/plugins/video.php','/plugins/post.php'):
        u=urlsplit(parse_qs(u.query).get('href',[''])[0])
        check(u.hostname in ('www.facebook.com','m.facebook.com','facebook.com'),'POST_URL')
    host='www.'+u.hostname.removeprefix('www.').removeprefix('m.')
    check(host in HOSTS and u.path.startswith('/') and not u.username and not u.password,'POST_URL')
    result={'mode':'unknown','post':url}
    if host=='www.instagram.com':
        result.update(public_reel(url))
        if result.get('src') and result.get('kind'):
            return result
    try:
        with get('https://'+host+u.path+('?' + u.query if u.query else ''),timeout=(1.4,2),
                 allow_redirects=False,stream=True,headers={'Accept':'text/html'}) as r:
            if r.status_code!=200 or 'text/html' not in r.headers.get('content-type',''):
                return result
            linkedin = host=='www.linkedin.com' and bool(re.fullmatch(
                r'/embed/feed/update/urn:li:(?:ugcPost|activity|share):\d{10,22}/?',u.path))
            parser=Meta(linkedin)
            started=time.monotonic()
            for i,chunk in enumerate(r.iter_content(16384)):
                parser.feed(chunk.decode('utf8','replace'))
                if i>=24 or (parser.player_seen if linkedin else b'</head>' in chunk) or time.monotonic()-started>2:
                    break
            for k,tag in [('src','og:image'),('video','og:video:secure_url'),('video','og:video'),
                          ('src','player:poster'),('video','player:clip')]:
                if k=='video' and host=='www.instagram.com':
                    continue
                link=parser.tags.get(tag,'')
                parsed=urlsplit(link)
                if (link.startswith('https://') and parsed.hostname and parsed.hostname.endswith(HOSTS[host])
                        and not parsed.username and not parsed.password and not parsed.port
                        and '\r' not in link and '\n' not in link and len(link)<4096 and link.isascii()):
                    result[k]=link
            if 'video' in result:
                result['mode']='clip'
    except Exception:
        pass
    return result


def metadata(site, session_id, route, headers):
    parts=route.split('/')
    check(len(parts)==5,'NOT_FOUND',404)
    _,kind,view,code,item=parts
    if view=='sample' and code in THEMES:
        doc=json.loads((site.assets/(code+'.json')).read_text())
    elif view.startswith('try') and view[3:] in THEMES:
        from .starter import starter, retheme
        from .model import render_record
        with site.db.transaction() as q:
            row=site.db.owned(q,site.db.session(q,session_id),code)
            data=retheme(site.db.current(row, with_artwork=True),starter(site.assets,view[3:],row['plan']))
            doc=render_record(row['code'],row['plan'],data,site.db.address(row))
    else:
        doc=site.db.record(session_id,code,view=='draft')
    entry=next((p for p in doc['items'] if p['id']==item),None)
    check(entry and kind in ('media','video','check'),'NOT_FOUND',404)
    site.db.throttle('meta:'+session_id,500)
    url=post_url(entry['url'])
    check(isinstance(url,str) and url.startswith('https://') and urlsplit(url).hostname,'POST_URL')
    # DEV may run a fresh Python interpreter per request. Cache only metadata, never video bytes.
    now=int(time.time())
    cache=site.assets.parent/'post-cache' if site.secure else None
    obj=None
    if cache:
        cache.mkdir(mode=0o700,exist_ok=True)
        path=cache/hashlib.sha256(('ig3:'+url if urlsplit(url).hostname in ('instagram.com','www.instagram.com','m.instagram.com') else 'player2:'+url if 'linkedin.com/embed/' in url else url).encode()).hexdigest()
        try:
            saved=json.loads(path.read_text())
            ttl=1200 if saved.get('mode')=='clip' else 90
            if saved.get('post')==url and path.stat().st_mtime>now-ttl:
                obj=saved
        except (OSError,ValueError):
            pass
    if obj is None:
        obj=lookup(url,now//90)
        if cache:
            tmp=path.with_suffix('.'+secrets.token_hex(8))
            tmp.write_text(json.dumps(obj))
            os.replace(tmp,path)
    if kind=='media':
        check(obj.get('src'),'NO_PREVIEW',404)
        headers.append(('Location',obj['src']))
        return 'redirect',b''
    if kind=='check':
        state='external' if obj.get('mode')=='external' else 'ready' if obj.get('src') or obj.get('video') else 'unknown'
        return 'json',dict(state=state,post=entry['url'])
    # Sample records and already open tabs compare the exact item URL. Keep the cache canonical.
    return 'json',dict(obj,post=entry['url'])


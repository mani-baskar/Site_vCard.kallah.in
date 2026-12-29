import csv
import json
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from .support import fixture
from ..model import Denied, anniversary, code_of, display, token, slug_of, quote, draft
from ..stock import reserve, sell


class VCardTests(unittest.TestCase):
    def setUp(self):
        import os
        self.tmp,self.site=fixture(os.environ['VCARD_SCHEMA'],'.')
        self.addCleanup(self.tmp.cleanup)
        self.db=self.site.db
        self.now=1771190400
        self.db.clock=lambda:self.now
        self.sid=self.new()
        out=Path(self.tmp.name)/'items.csv'
        reserve(self.db,'batch','business',3,2,out,['8K2-M7X','9KG-2XU'])
        with out.open() as f:
            self.items=list(csv.DictReader(f))
        self.key=self.items[0]['private_activation_key']
        self.code=self.items[0]['visiting_id']

    def new(self):
        return self.db.mac('session',self.db.open_session()[0])

    def call(self,action,sid=None,**data):
        return self.db.action(sid or self.sid,action,data,'test')

    def auth(self,mode='login',mobile='9876543210',**data):
        self.call('begin',purpose=mode,mobile=mobile,**data)
        r=self.call('verify',otp='4821')
        self.sid=self.db.mac('session',r['_cookie'])
        return r['code']

    def buy(self,**args):
        return self.auth('purchase',plan='individual',theme='t001',years=1,**args)

    def test_print_and_web(self):
        out=Path(self.tmp.name)/'more.csv'
        reserve(self.db,'more','individual',1,100,out)
        with out.open() as f:
            items=list(csv.DictReader(f))
        self.assertEqual(len(set(x['visiting_id'] for x in items)),100)
        self.assertTrue(all(x['private_activation_key'] not in x['dev_scan_url'] for x in items))
        self.assertNotIn(display(self.buy()),[i['visiting_id'] for i in items+self.items])

    def test_claim(self):
        self.assertEqual(self.call('scan',code='8k2m7x')['screen'],'setup')
        with self.assertRaises(Denied):
            self.call('key',code=self.code,key=self.key)
        sell(self.db,self.code,'flipkart-1')
        with self.assertRaises(Denied):
            self.call('key',code=self.code,key=self.items[1]['private_activation_key'])
        self.call('key',code=self.code,key=self.key)
        with self.assertRaisesRegex(Denied,'PREPAID'):
            self.buy()
        c=self.auth('claim',plan='individual',years=1)
        self.assertEqual(c,'8K2M7X')
        row=self.call('me')['cards'][0]
        self.assertEqual((row['plan'],row['years'],row['first_publish']),('business',3,None))
        with self.db.transaction() as q:
            self.assertIsNone(q.one('SELECT * FROM vc_orders'))
            self.assertIsNone(q.one('SELECT key_mac FROM vc_cards WHERE code=?',c)['key_mac'])
        with self.assertRaises(Denied):
            self.call('key',code=self.code,key=self.key)

    def test_race(self):
        sell(self.db,self.code,'market-1')
        ids=[self.sid,self.new()]
        for i,s in enumerate(ids):
            self.call('key',s,code=self.code,key=self.key)
            self.call('begin',s,purpose='claim',mobile='912345678'+str(i))
        def attempt(s):
            try:return self.call('verify',s,otp='4821')['code']
            except Denied:return 'rejected'
        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(list(pool.map(attempt,ids)),['8K2M7X','rejected'])

    def test_otp_binding(self):
        args=dict(purpose='purchase',mobile='9876543210',theme='t007',plan='business',years=3,slug='mani-baskar')
        ticket=self.call('begin',**args)
        self.assertNotIn('proof',ticket)
        with self.assertRaises(Denied):
            self.call('verify',otp='1111')
        with self.assertRaises(Denied):
            self.call('verify',self.new(),otp='4821')
        self.assertFalse(self.call('me')['cards'])
        self.call('verify',otp='4821',plan='individual',amount=0)
        with self.assertRaises(Denied):
            self.call('verify',otp='4821')
        with self.db.transaction() as q:
            r=q.one('SELECT quote_json FROM vc_orders')
        self.assertEqual(json.loads(r['quote_json'])['total'],159300)

    def test_draft_and_term(self):
        code=self.buy(slug='mani-baskar')
        self.assertEqual(self.call('scan',sid=self.new(),code=code)['screen'],'waiting')
        self.now+=86400*7
        self.sid=self.new()
        self.auth()
        profile=dict(name='Arun',theme='t005',phone='9876543210')
        self.call('save',code=code,revision=0,data=profile)
        self.assertIsNone(self.call('me')['cards'][0]['expires'])
        with self.assertRaisesRegex(Denied,'CONFLICT'):
            self.call('save',code=code,revision=0,data=profile)
        r=self.call('publish',code=code,revision=1)
        self.assertEqual(r['first_publish'],self.now)
        self.assertEqual(r['expires'],anniversary(self.now,1))
        self.now+=30
        self.call('save',code=code,revision=1,data=dict(profile,name='Kavin',theme='t014'))
        for addr in [code,display(code).lower(),'Mani-Baskar']:
            self.assertEqual(self.db.record(self.new(),addr,False)['common']['name'],'Arun')
        self.assertEqual(self.db.record(self.sid,code,True)['common']['name'],'Kavin')
        for _ in range(2):
            self.assertEqual(self.call('publish',code=code,revision=2)['expires'],r['expires'])
        self.now=r['expires']
        self.assertEqual(self.call('scan',self.new(),code=code)['screen'],'expired')

    def test_alias(self):
        c=self.buy()
        self.auth('alias',code=c,slug='mani-baskar')
        self.assertEqual(self.call('me')['cards'][0]['permanent'],self.db.cfg['url']+display(c))
        with self.assertRaisesRegex(Denied,'TAKEN'):
            self.buy(slug='MANI-BASKAR')
        with self.assertRaisesRegex(Denied,'HAS_SLUG'):
            self.auth('alias',code=c,slug='another-one')
        for s in ('8K2-M7X','api','admin','Abc-def','my..link','test/foo','%2e','t001?a','a--b'):
            with self.assertRaises(Denied):
                slug_of(s)

    def test_closed_and_private(self):
        c=self.buy()
        with self.assertRaises(Denied):
            self.db.record(self.new(),c,True)
        self.sid=self.new()
        self.auth(mobile='9123456789')
        with self.assertRaises(Denied):
            self.call('save',code=c,revision=0,data={})
        self.now+=1799
        self.assertTrue(self.call('me')['logged'])
        self.now+=1
        with self.assertRaisesRegex(Denied,'LOCKED'):
            self.call('me')

    def test_content(self):
        data=dict(theme='t014',phone='9876543210',name='Test',owner='not-public',
                  posts=[dict(title='One',category='Cakes',url='https://youtu.be/3Ev17QAWWaE',
                              number='007',details='Business only')])
        self.assertEqual(draft(data,'individual')['posts'][0]['details'],'')
        self.assertNotIn('owner',draft(data,'business'))
        with self.assertRaises(Denied):
            draft(dict(data,website='javascript:alert(1)'),'business')
        with self.assertRaises(Denied):
            draft(dict(data,posts=data['posts']*2),'business')

    def test_leap(self):
        import datetime as dt
        self.assertEqual(dt.datetime.fromtimestamp(anniversary(1709164800,1),dt.timezone.utc).date().isoformat(),'2025-02-28')


    def test_contact_reuse_and_independent_expiry(self):
        c=self.buy()
        self.call('cancel')
        self.now+=320
        self.call('begin',purpose='alias',slug='sample-alias',code=c)
        with self.db.transaction() as q:
            stored=self.db.session(q,self.sid)['operation']
            self.assertNotIn('9876543210',stored)
        self.now+=301
        with self.assertRaisesRegex(Denied,'RESTART'):
            self.call('verify',otp='4821')
        self.call('begin',purpose='purchase',plan='individual',years=1,theme='t007',mobile='9012345678')
        result=self.call('verify',otp='4821')
        self.sid=self.db.mac('session',result['_cookie'])
        self.assertEqual(len(self.call('me')['cards']),2)

    def test_gate_and_redirect(self):
        import io
        host=self.site
        def unlock(key):
            body=json.dumps({'key':key}).encode()
            headers=[]
            result=host.handle(dict(REQUEST_METHOD='POST',PATH_INFO='/unlock',HTTP_X_VCARD='1',
                                CONTENT_LENGTH=str(len(body)),CONTENT_TYPE='application/json',
                                **{'wsgi.input':io.BytesIO(body)}),headers)
            return result,headers
        for bad in ('12345','1234567','12345a','１２３４５６'):
            with self.assertRaisesRegex(Denied,'ACCESS'):
                unlock(bad)
        result,headers=unlock('123456')
        self.assertEqual(result[1]['ends'],self.now+1800)
        self.assertIn('Max-Age=1800',str(headers))
        self.db.cfg['front']='test-only'
        from .. import URL
        headers=[]
        self.assertEqual(host.handle(dict(REQUEST_METHOD='GET',PATH_INFO='/8K2-M7X'),headers)[0],'redirect')
        self.assertEqual(headers,[('Location',URL+'8K2-M7X')])

    def test_invalid_photos(self):
        for bad in ['data:image/svg+xml;base64,AAAA','data:image/webp;base64,AAAA','data:image/webp;base64,!!!!']:
            with self.assertRaisesRegex(Denied,'PHOTO'):
                draft(dict(theme='t001',logo_url=bad),'individual')

    def test_template_defaults(self):
        import os
        from ..starter import starter, retheme
        from ..model import ready
        if not os.getenv('VCARD_ASSETS'):
            self.skipTest('Set VCARD_ASSETS to check private themes')
        assets=Path(os.environ['VCARD_ASSETS'])
        for plan in ('business','individual'):
            for n in range(1,22):
                doc=starter(assets,f't{n:03}',plan)
                self.assertTrue(doc['name'] and doc['posts'] and doc['social'])
                self.assertIn('name',doc['defaults'])
                self.assertTrue(any(post.get('subcategory') for post in doc['posts']),doc['theme'])
                ready(doc,plan)
                doc['name']='Custom'
                doc['about']=''
                doc['posts']=[]
                doc['defaults']=[x for x in doc['defaults'] if x not in ('name','about')]
                changed=retheme(doc,starter(assets,'t021',plan))
                self.assertEqual((changed['name'],changed['about'],changed['posts']),('Custom','',[]))

    def test_artwork_stays_with_card_and_design(self):
        code=self.buy()
        current=self.call('me')['cards'][0]
        def edit(action,**args):
            nonlocal current
            current=self.call(action,code=code,revision=current['revision'],**args)
            self.assertNotIn('_artwork',current['data'])
            return current['data']
        urls={k+'_url':'https://example.com/'+k+'.jpg' for k in ('banner','accent','footer','logo','profile')}
        crop={'banner_url':dict(x=18,y=75,fit='contain')}
        edit('save',data=dict(current['data'],name='Asha',phone='9876543210',framing=crop,defaults=[],**urls))
        changed=edit('design',theme='t021')
        self.assertTrue(all(not changed[k] for k in urls))
        self.assertEqual(changed['name'],'Asha')
        self.assertFalse(changed['framing'])
        self.assertNotIn('example.com/banner',json.dumps(self.db.record(self.sid,code,True)))
        # New photos are scoped, too. An incoming archive must be ignored.
        edit('save',data=dict(changed,banner_url='https://example.com/new.png',_artwork={'t001':{}}))
        edit('publish')
        with self.db.transaction() as q:
            row=q.one('SELECT snapshot FROM vc_cards WHERE code=?',code.replace('-',''))
            self.assertNotIn('_artwork',row['snapshot'])
            self.assertNotIn('example.com/banner',row['snapshot'])
        restored=edit('design',theme='t001')
        self.assertEqual(restored['framing'],crop)
        for k,v in urls.items():
            self.assertEqual(restored[k],v)
        self.assertEqual(edit('design',theme='t021')['banner_url'],'https://example.com/new.png')

    def test_bad_framing(self):
        for invalid in ({'x':-1,'y':40,'fit':'cover'},{'x':40,'y':None,'fit':'contain'},
                        {'x':40,'y':40,'fit':'url(https://example.com/)'}):
            with self.assertRaisesRegex(Denied,'PHOTO'):
                draft(dict(theme='t001',framing={'accent_url':invalid}),'individual')

    def test_all_image_references_and_showcase(self):
        import os
        if not os.getenv('VCARD_ASSETS'):
            self.skipTest('Set VCARD_ASSETS to test image guides')
        from ..starter import starter,retheme
        from ..model import SLOTS,render_record
        assets=Path(os.environ['VCARD_ASSETS'])
        for n in range(1,22):
            theme=f't{n:03}'
            refs=json.loads((assets/theme/'guides.json').read_text())
            self.assertEqual(set(refs),set(SLOTS))
            for key,ref in refs.items():
                self.assertTrue((assets/theme/ref['file']).is_file())
                self.assertIn(theme,ref['text'])
                self.assertTrue(ref['prompt'].startswith(ref['file']+'.'))
            initial=starter(assets,theme,'individual')
            initial['banner_url']='https://example.com/custom.jpg'
            initial['defaults'].remove('banner_url')
            target='t001' if n==21 else 't021'
            preview=retheme(initial,starter(assets,target,'individual'))
            self.assertFalse(preview['banner_url'])
            self.assertIn('banner_url',preview['defaults'])
            doc=render_record('8K2M7X','individual',preview,'https://example.com/')
            self.assertNotIn('custom.jpg',json.dumps(doc))
            self.assertEqual(doc['outbound']['default_plan'],'showcase')
            self.assertTrue(all(not item['tags'] and not item['facts'] for item in doc['items']))

    def test_instagram_post_permalinks(self):
        from ..model import post_url, ready, render_record
        url='https://www.instagram.com/reel/ExAmpLe_001/?utm_source=ig_embed'
        shared='https://www.instagram.com/reels/ExAmpLe_001/'
        for link in [url,shared,shared+'?igsh=share#fragment','https://instagram.com/reel/ExAmpLe_001']:
            self.assertEqual(post_url(link),url)
        for link in ['https://www.instagram.com/p/EXAMple/','https://www.instagram.com/reels/',
                     'https://instagram.com.example.org/reels/ExAmpLe_001/', 'https://youtu.be/3Ev17QAWWaE']:
            self.assertEqual(post_url(link),link)
        for plan in ('individual','business'):
            doc=draft(dict(name='Example',email='a@example.org',theme='t021',
                           posts=[dict(title='Clip',url=shared,number='001')]),plan)
            self.assertEqual(doc['posts'][0]['url'],url)
            doc['posts'][0]['url']=shared  # Existing snapshot
            ready(doc,plan)
            self.assertEqual(render_record('8K2M7X',plan,doc,'')['items'][0]['url'],url)

    def test_instagram_sample_lookup(self):
        from unittest.mock import patch
        from ..metadata import metadata
        short='https://www.instagram.com/reels/ExAmpLe_001/'
        expected='https://www.instagram.com/reel/ExAmpLe_001/?utm_source=ig_embed'
        doc={'items':[dict(id='p001',url=short)]}
        with patch.object(self.db,'record',return_value=doc), patch('vCard.metadata.lookup') as get:
            get.return_value=dict(post=expected,mode='clip',src='https://test.cdninstagram.com/example.jpg')
            _,reply=metadata(self.site,self.sid,'meta/video/card/8K2M7X/p001',[])
            self.assertEqual(get.call_args.args[0],expected)
            self.assertEqual(reply['post'],short)
            headers=[]
            metadata(self.site,self.sid,'meta/media/card/8K2M7X/p001',headers)
            self.assertEqual(get.call_args.args[0],expected)
            self.assertEqual(headers,[('Location',get.return_value['src'])])

    def test_showcase_category_titles(self):
        code=self.buy()
        posts=[dict(title='Example',url='https://youtu.be/3Ev17QAWWaE',number=f'{i:03}',category=c)
               for i,c in enumerate(['படைப்புகள்','News','படைப்புகள்'],1)]
        data=dict(name='Test',theme='t001',email='a@example.org',collection='Portfolio',
                  all_title='Everything',posts=posts)
        row=self.call('save',code=code,revision=0,data=data)
        self.call('publish',code=code,revision=row['revision'])
        doc=self.db.record(self.new(),code,False)
        self.assertEqual(doc['roles'][0]['collection_label']['en'],'Portfolio')
        self.assertEqual([c['title'] for c in doc['categories']],['Everything','படைப்புகள்','News'])
        self.assertEqual(doc['categories'][1]['item_ids'],['p001','p003'])
        self.assertEqual([x['id'] for x in doc['items']],['p001','p002','p003'])

    def test_nested_categories_save_preview_and_publish(self):
        code=self.buy()
        posts=[dict(title='Example',url='https://youtu.be/3Ev17QAWWaE',number=f'{i:03}',
                    category=c,subcategory=sub)
               for i,(c,sub) in enumerate([('Cakes',' Chocolate '),('Cookies','Chocolate'),
                                           ('Cakes','Chocolate'),('Cakes',''),('','No parent')],1)]
        data=dict(name='Test',theme='t002',email='a@example.org',posts=posts)
        row=self.call('save',code=code,revision=0,data=data)
        self.assertEqual(row['data']['posts'][4]['subcategory'],'')
        preview=self.db.record(self.sid,code,True)
        self.call('publish',code=code,revision=row['revision'])
        published=self.db.record(self.new(),code,False)
        self.assertEqual(preview['categories'],published['categories'])
        all_posts,cakes,cookies=published['categories']
        self.assertEqual(len(all_posts['item_ids']),5)
        self.assertEqual(cakes['item_ids'],['p001','p003','p004'])
        self.assertEqual(cakes['subcategories'],[dict(title='Chocolate',item_ids=['p001','p003'])])
        self.assertEqual(cookies['subcategories'],[dict(title='Chocolate',item_ids=['p002'])])
        posts[0]['subcategory']='x'*51
        with self.assertRaisesRegex(Denied,'CHECK_FIELDS'):
            draft(data,'business')

    def test_legacy_and_edited_business_groups(self):
        from ..model import render_record
        from ..starter import retheme
        p=dict(title='Test',url='https://youtu.be/3Ev17QAWWaE',number='007',category='Sarees')
        data=draft(dict(theme='t001',posts=[p]),'business')
        del data['posts'][0]['subcategory']
        def render(doc):
            return render_record('123456','business',doc,'https://example.org/123-456')
        self.assertNotIn('subcategories',render(data)['categories'][1])
        data['posts'][0]['subcategory']='பட்டு & Silk'
        doc=retheme(data,draft(dict(theme='t005'),'business'))
        result=render(doc)
        self.assertEqual(result['categories'][1]['subcategories'],[dict(title='பட்டு & Silk',item_ids=['p007'])])
        self.assertEqual(result['items'][0]['tags'],['product:007'])

    def test_theme_palette_isolated_and_restored(self):
        from ..starter import retheme
        from ..appearance import palette,luminance
        card=draft(dict(theme='t021',theme_color='#E96919'),'individual')
        other=retheme(card,draft(dict(theme='t001'),'individual'))
        self.assertEqual(other['theme_color'],'')
        self.assertEqual(retheme(other,draft(dict(theme='t021'),'individual'))['theme_color'],'#e96919')
        del other['_artwork']['t021']['theme_color']
        self.assertEqual(retheme(other,draft(dict(theme='t021'),'individual'))['theme_color'],'')
        for invalid in ['#123','red','#ab12cd;background:red',{},None]:
            with self.assertRaisesRegex(Denied,'COLOUR'):
                draft(dict(theme='t001',theme_color=invalid),'business')
        for colour in ['#000000','#ffffff','#bbbbbb','#e96919','#777777','#00ff00','#00305d']:
            p=palette(colour)
            for a,b in [('fg','bg'),('ink','paper'),('buttonInk','button'),('cream','green')]:
                x,y=sorted([luminance(p[a]),luminance(p[b])])
                self.assertGreaterEqual((y+.05)/(x+.05),4.5)

    def test_colour_prompt_downloads(self):
        import os,base64,io,zipfile
        if not os.getenv('VCARD_ASSETS'):
            self.skipTest('Set VCARD_ASSETS to test image prompts')
        self.site.assets=Path(os.environ['VCARD_ASSETS'])
        token=self.db.open_session()[0]
        def get(route):
            return self.site.handle(dict(REQUEST_METHOD='GET',PATH_INFO='/'+route,
                                    HTTP_COOKIE='local-test='+token),[])[1]
        for i in range(1,22):
            theme=f't{i:03}'
            guides=get('palette/'+theme+'/e96919')
            self.assertIn('--bg:#e96919;',guides['css'])
            self.assertEqual(len(guides['slots']),5)
            for slot,g in guides['slots'].items():
                prompt=g['text']
                self.assertIn('#e96919',prompt)
                self.assertIn(str(g['width']),prompt)
                self.assertIn(str(g['height']),prompt)
                self.assertNotIn('teal',prompt)
                kit=get('kit/'+theme+'/'+slot+'/e96919')
                with zipfile.ZipFile(io.BytesIO(base64.b64decode(kit['zip']))) as z:
                    self.assertEqual(z.read(g['prompt']).decode(),prompt)
                    self.assertEqual(z.read(g['file']),(self.site.assets/theme/g['file']).read_bytes())
        with self.assertRaises(Denied):
            get('palette/t021/invalid')

    def test_embed_links_and_public_source(self):
        from ..metadata import Meta
        from ..model import ready
        linkedin='https://www.linkedin.com/embed/feed/update/urn:li:ugcPost:1234567890123456789?compact=1'
        yt='https://www.youtube.com/embed/UsI5U9WBMyU?start=8'
        fb='https://www.facebook.com/plugins/video.php?href=https%3A%2F%2Fwww.facebook.com%2Fexample%2Fvideos%2F1234567'
        ig='https://www.instagram.com/reel/ExAmpLe_001/embed/'
        for plan in ('individual','business'):
            data=draft(dict(theme='t021',name='Example',email='a@example.org',
                        posts=[dict(number=f'{i:03}',title='Test',url=u)
                               for i,u in enumerate((linkedin,yt,fb,ig),1)]),plan)
            ready(data,plan)
            links=[x['url'] for x in data['posts']]
            self.assertEqual(links,[linkedin,yt+'&autoplay=1&mute=1&playsinline=1',
                                    fb+'&autoplay=true&show_text=false',
                                    'https://www.instagram.com/reel/ExAmpLe_001/?utm_source=ig_embed'])
            self.assertEqual(draft(data,plan)['posts'],data['posts'])
        parser=Meta(True)
        parser.feed("""<video data-sources='[{"type":"video/mp4","src":"https://other.example/bad"},{"type":"video/mp4","src":"https://dms.licdn.com/demo?v=1&amp;x=3"}]'></video>""")
        self.assertEqual(parser.tags['player:clip'],'https://dms.licdn.com/demo?v=1&x=3')
        parser=Meta(True)
        parser.feed('<video data-sources="invalid"></video>')
        self.assertNotIn('player:clip',parser.tags)
        with self.assertRaises(Denied):
            draft(dict(theme='t021',posts=[dict(number='001',title='Bad',url=fb.replace('www.facebook.com%2F','attacker.example%2F'))]),'business')

    def test_carousel_is_not_a_reel(self):
        from ..metadata import instagram_media
        clip={'__typename':'GraphVideo','is_video':True,'shortcode':'Short_123',
              'video_url':'https://demo.cdninstagram.com/clip.mp4?x=2'}
        item={'__typename':'GraphSidecar','is_video':False,'shortcode':'Album_123',
              'display_url':'https://demo.cdninstagram.com/photo.jpg?x=1',
              'edge_sidecar_to_children':{'edges':[{'node':clip}]}}
        for kind, name in [('GraphSidecar','carousel'),('GraphImage','photo')]:
            item['__typename']=kind
            if name=='photo':
                item.pop('edge_sidecar_to_children')
            body=json.dumps(dict(shortcode_media=item, related=clip))
            for encoded in [body, json.dumps(body)]:
                result=instagram_media(encoded,'Album_123')
                self.assertEqual(result,dict(src=item['display_url'],kind=name,mode='photo'))
                self.assertEqual(instagram_media(encoded,'Another_id'),{})

    def test_verified_post_orientation(self):
        from ..metadata import instagram_media
        code='Reel_123'
        clip={'__typename':'GraphVideo','shortcode':code,'is_video':True,
              'display_url':r'https:\/\/example.cdninstagram.com\/frame.jpg',
              'video_url':'https://example.cdninstagram.com/clip.mp4?i=1',
              'dimensions':{'width':720,'height':1280}}
        def load(extra=''):
            return instagram_media(json.dumps(json.dumps({'shortcode_media':clip}))+extra,code)
        result=load()
        self.assertEqual(result['mode'],'clip')
        self.assertEqual(result['canonical'],'https://www.instagram.com/reel/Reel_123/?utm_source=ig_embed')
        self.assertEqual(result['src'],'https://example.cdninstagram.com/frame.jpg')
        self.assertEqual((result['width'],result['height']),(720,1280))
        self.assertEqual(load(' Watch on Instagram')['mode'],'external')
        clip['video_url']='https://bad.example/clip.mp4'
        self.assertNotIn('video',load())
        self.assertEqual(instagram_media('{"shortcode_media":{',code),{})

    def test_short_links_survive_publishing(self):
        from ..model import render_record, ready
        for plan in ['individual','business']:
            url='https://www.youtube.com/shorts/UsI5U9WBMyU'
            card=draft(dict(theme='t002',name='Example',email='a@example.org',
                            posts=[dict(title='Test',number='007',url=url)]),plan)
            ready(card,plan)
            self.assertEqual(render_record('8K2M7X',plan,card,'')['items'][0]['url'],url)

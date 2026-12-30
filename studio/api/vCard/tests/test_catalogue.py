"""The visiting ID, server plan and published snapshot are authoritative."""
import json
import os
from pathlib import Path
import unittest
from .support import fixture
from ..model import draft, ready, Denied, quote, display
from ..catalogue import image_body, CAP


class Catalogue(unittest.TestCase):
    def setUp(self):
        tmp,self.site=fixture(Path(__file__).with_name('fixture.ddl'),Path('.'))
        self.addCleanup(tmp.cleanup)
        self.db=self.site.db
        self.db.assets=Path(tmp.name)/'assets'
        self.sid=self.session()
        self.guest=self.session()

    def session(self):
        return self.db.mac('session',self.db.open_session()[0])

    def call(self, action, **data):
        return self.db.action(self.sid,action,data,'test')

    def buy(self,plan):
        self.call('begin',purpose='purchase',mobile='9876543210',theme='t001',
                  plan=plan,years=2 if plan=='connect' else 1)
        result=self.call('verify',otp='4821')
        self.sid=self.db.mac('session',result['_cookie'])
        return result['code']

    def test_design_removal_preserves_id_content_and_paid_dates(self):
        code=self.buy('business')
        self.call('save',code=code,revision=0,data=dict(theme='t001',name='Shop',phone='9876543210',
                  whatsapp='9876543210',products=[dict(sku='MY1',name='Coffee')],articles=[dict(title='Our cafe',url='https://example.org/shop')]))
        first=self.call('publish',code=code,revision=1)
        change=dict(code=code,revision=1,confirmation='DELETE')
        with self.assertRaises(Denied):
            self.db.action(self.guest,'remove-design',change,'test')
        for invalid in (dict(confirmation=''),dict(confirmation='delete'),dict(revision=0)):
            with self.assertRaises(Denied):
                self.call('remove-design',**{**change,**invalid})
        self.assertEqual(self.call('scan',code=code)['screen'],'public')
        removed=self.call('remove-design',**change)
        self.assertTrue(removed['needs_design'])
        self.assertFalse(removed['live'])
        self.assertEqual(self.call('scan',code=code)['screen'],'updating')
        with self.assertRaises(Denied):
            self.db.record(self.guest,code,False)
        with self.assertRaisesRegex(Denied,'NO_DESIGN'):
            self.call('publish',code=code,revision=2)
        self.db.assets=Path(os.environ['VCARD_ASSETS'])
        selected=self.call('design',code=code,revision=2,theme='t007')
        self.assertFalse(selected['needs_design'])
        self.assertEqual(self.call('scan',code=code)['screen'],'updating')
        last=self.call('publish',code=code,revision=selected['revision'])
        for k in ('permanent','address','plan','years','expires','first_publish','slug'):
            self.assertEqual(first[k],last[k],k)
        self.assertEqual(last['data']['name'],'Shop')
        self.assertEqual(last['data']['theme'],'t007')
        self.assertEqual(last['data']['products'][0]['sku'],'MY1')
        self.assertEqual(last['data']['articles'][0]['title'],'Our cafe')
        self.assertEqual(self.call('scan',code=code)['screen'],'public')

    def test_terms_are_explicit_versioned_and_scoped(self):
        from ..terms import VERSION, accepted, LIFETIME
        code=self.buy('connect')
        self.call('save',code=code,revision=0,data=dict(theme='t001',name='Shop',phone='9876543210'))
        self.call('publish',code=code,revision=1)
        fields=dict(scope='samples',lang='ta',version=VERSION,accept=True)
        for invalid in (dict(accept=False),dict(version='expired'),dict(lang='unknown')):
            with self.assertRaises(Denied):
                self.call('terms',**{**fields,**invalid})
        proof=self.call('terms',**fields)['receipt']
        body=dict(receipt=proof,scope=code,version=VERSION)
        self.assertFalse(self.db.action(self.guest,'terms',body,'test')['confirmed'])
        body['scope']='samples'
        self.assertTrue(self.db.action(self.guest,'terms',body,'test')['confirmed'])
        with self.db.transaction() as q:
            self.assertTrue(accepted(self.db,q,self.guest,'samples'))
            self.assertFalse(accepted(self.db,q,self.guest,code))
            row=q.one('SELECT * FROM vc_terms_acceptance')
            self.assertNotEqual(row['receipt'],proof)
            self.assertEqual(row['lang'],'ta')
            q.execute('UPDATE vc_terms_acceptance SET accepted_at=?', self.db.now()-LIFETIME)
        self.assertFalse(self.db.action(self.guest,'terms',body,'test')['confirmed'])
        self.assertTrue(self.call('terms',**{**fields,'scope':code})['confirmed'])

    def test_plans(self):
        for plan,years,price in [('connect',2,199),('showcase',1,399),('business',1,699)]:
            self.assertEqual(quote(plan,years,'',1800)['total'],price*100)
            with self.assertRaises(Denied):
                quote(plan,3-years,'',1800)
            rows=[dict(sku=str(i),name='Sample') for i in range(CAP[plan]+1)]
            self.assertEqual(len(draft(dict(theme='t001',products=rows[:-1]),plan)['products']),CAP[plan])
            with self.assertRaisesRegex(Denied,'PRODUCT_LIMIT'):
                draft(dict(theme='t001',products=rows),plan)
        code=self.buy('connect')
        with self.assertRaisesRegex(Denied,'PRODUCT_LIMIT'):
            self.call('save',code=code,plan='business',revision=0,data=dict(theme='t001',products=[{}]))
        for extra in ({'posts':[dict(title='Post')]}, {'collection':'My store'}, {'store_title':'Buy'}):
            with self.assertRaisesRegex(Denied, 'CONNECT_ONLY'):
                self.call('save',code=code,plan='business',revision=0,data=dict(theme='t001',**extra))
        self.call('save',code=code,revision=0,data=dict(theme='t001',name='Shop',phone='9876543210',
                  social={'instagram':'https://www.instagram.com/shop/'},about='A family business',
                  services=[dict(title='Fittings')],faq=[dict(title='How?',details='Visit us')],
                  articles=[dict(title='News',url='https://example.org/story')],callback=True,
                  address='Trichy',map_url='https://maps.google.com/?q=Trichy',offer='This week',
                  review_url='https://maps.google.com/review',brochure='https://example.org/menu.pdf',
                  booking='https://example.org/visit',week=[dict(start='09:00',end='19:30')],
                  sections=['articles','posts','map','products','about']))
        self.call('publish',code=code,revision=1)
        public=self.db.record(self.guest,code,False)
        self.assertEqual(public['outbound']['default_plan'],'connect')
        self.assertEqual(public['articles'][0]['title'],'News')
        self.assertEqual(public['items'],[])
        common=public['common']
        self.assertEqual(common['products'],[])
        self.assertEqual(common['sections'],['articles','map','about'])
        for f in ('map_url','address','callback','faq','about','offer','week','review_url','booking','brochure','services'):
            self.assertTrue(common[f],f)
        self.assertEqual(common['social_links'][0]['platform'],'instagram')
        self.assertNotIn('collection',public['roles'][0]['actions'])
        self.db.action(self.guest,'count',dict(code=code,event='saves'),'test')
        self.db.action(self.guest,'callback',dict(code=code,phone='9876543210',consent=True),'test')
        metrics=self.call('activity')['cards'][display(code)]
        self.assertEqual((metrics['saves'],metrics['callbacks']),(1,1))
        self.assertEqual(len(self.call('inbox',code=code)['requests']),1)

    def test_connect_hidden_sections_and_consent(self):
        code=self.buy('connect')
        self.call('save',code=code,revision=0,data=dict(theme='t001',name='Shop',phone='9876543210',
            about='Private',articles=[dict(title='Private',url='https://example.org/private')],
            hidden=['articles','map','links','services','faq','about','offer','callback','week','posts'],
            services=[dict(title='Private')],faq=[dict(title='Private')],callback=True,
            map_url='https://maps.google.com/?q=Private',website='https://example.org/Private',
            offer='Private',week=[dict(start='09:00',end='19:30')]))
        self.call('publish',code=code,revision=1)
        card=self.db.record(self.guest,code,False)
        self.assertNotIn('Private',json.dumps(card))
        self.assertFalse(card['common']['week'])
        self.assertFalse(card['common']['callback'])
        with self.assertRaises(Denied):
            self.db.action(self.guest,'callback',dict(code=code,phone='9876543210',consent=True),'test')

    def test_connect_legacy_content_and_retheme(self):
        code=self.buy('connect')
        old=draft(dict(theme='t001',name='Shop',phone='9876543210',callback=True,
                  posts=[dict(title='Private reel',url='https://www.instagram.com/reel/Abc123/',number='001')],
                  products=[dict(sku='KEEP',name='Private product')],collection='Private collection',
                  articles=[dict(title='Published story',url='https://example.org/story')]),'showcase')
        with self.db.transaction() as q:
            q.execute('UPDATE vc_cards SET draft=?,snapshot=?,first_publish=?,expires=? WHERE code=?',
                      json.dumps(old),json.dumps(old),self.db.now(),self.db.now()+86400,code)
        for who,private in [(self.sid,True),(self.guest,False)]:
            record=self.db.record(who,code,private)
            self.assertNotIn('Private',json.dumps(record))
            self.assertEqual(record['articles'][0]['title'],'Published story')
        changed=self.call('design',code=code,revision=0,theme='t007')['data']
        self.assertEqual(changed['articles'][0]['title'],'Published story')
        changed['articles'][0]['title']='Edited story'
        fresh=self.call('save',code=code,revision=1,data=changed)
        self.assertEqual(fresh['data']['posts'],[])
        self.assertEqual(fresh['data']['products'],[])
        self.assertEqual(fresh['data']['articles'][0]['title'],'Edited story')
        self.assertEqual(self.db.record(self.guest,code,False)['articles'][0]['title'],'Published story')
        self.call('publish',code=code,revision=2)
        with self.db.transaction() as q:
            row=q.one('SELECT draft,snapshot FROM vc_cards WHERE code=?',code)
        self.assertIn('Private reel',row['draft'])
        self.assertIn('Private product',row['draft'])
        self.assertIn('Edited story',row['snapshot'])
        self.assertNotIn('Private',row['snapshot'])

    @unittest.skipUnless(os.getenv('VCARD_ASSETS'), 'Build the theme assets first')
    def test_connect_artwork_payload(self):
        from ..starter import starter
        from ..model import render_record
        import base64
        assets=Path(os.environ['VCARD_ASSETS'])
        self.site.assets=assets
        for n in range(1,22):
            theme=f't{n:03}'
            data=starter(assets,theme,'connect')
            self.assertFalse(data['posts'] or data['products'])
            self.assertEqual(data['articles'], json.loads((assets/(theme+'.json')).read_text()).get('articles',[]))
            doc=render_record('ABC234','connect',data,'https://example.org/ABC234')
            full=self.site.render(doc,1800000000)
            doc['common']['banner_url']='https://example.org/my-cover.webp'
            custom=self.site.render(doc,1800000000)
            meta=json.loads((assets/theme/'guides.json').read_text())
            for slot,entry in meta.items():
                if not entry['original']:
                    continue
                img=base64.b64encode((assets/theme/entry['file']).read_bytes()).decode()
                self.assertTrue(img in full,(theme,slot))
                self.assertEqual(img in custom,slot!='banner_url',(theme,slot))

    def test_rich_plans_include_posts_and_articles(self):
        for plan in ('showcase','business'):
            code=self.buy(plan)
            data=dict(theme='t021',name='Shop',whatsapp='9876543210',
                posts=[dict(title='Reel',url='https://www.instagram.com/reel/Abc123/',number='001')],
                articles=[dict(title='Story',url='https://example.org/story')])
            self.call('save',code=code,revision=0,data=data)
            self.call('publish',code=code,revision=1)
            public=self.db.record(self.guest,code,False)
            self.assertEqual(public['items'][0]['title'],'Reel')
            self.assertEqual(public['articles'][0]['title'],'Story')

    def test_catalogue_and_hidden(self):
        for plan in ('showcase','business'):
            code=self.buy(plan)
            product=dict(name='Red',sku='p1',price='100',category='Clothes',subcategory='Silk')
            doc=dict(theme='t001',name='Sample',whatsapp='9876543210',hidden=['faq','links'],
                     products=[product,dict(name='Private',sku='p2',hidden=True)],
                     faq=[dict(title='Private')],brochure='https://example.org/Private')
            self.call('save',revision=0,code=code,data=doc)
            self.call('design',revision=1,code=code,theme='t007')
            self.call('publish',revision=2,code=code)
            public=self.db.record(self.guest,code,False)
            self.assertNotIn('Private',json.dumps(public))
            self.assertEqual(public['outbound']['default_plan'],plan)
            self.assertEqual([p['sku'] for p in public['common']['products']],['P1'])
            self.assertEqual(len(self.db.record(self.sid,code,True)['common']['products']),1)

    def test_variants(self):
        row=dict(sku='a1',name='Tea',price='150',variants=[dict(name='Large',price='180')])
        doc=dict(theme='t021',name='Cafe',phone='9876543210',products=[row])
        ready(draft(doc,'showcase'),'showcase')
        with self.assertRaisesRegex(Denied,'QUOTE_DESTINATION'):
            ready(draft(doc,'business'),'business')
        row['variants'].append(dict(name='large'))
        with self.assertRaisesRegex(Denied,'PRODUCT_REQUIRED'):
            ready(draft(doc,'showcase'),'showcase')
        doc['products'].append(dict(sku='A1'))
        with self.assertRaisesRegex(Denied,'SKU'):
            draft(doc,'showcase')

    def test_photos(self):
        import os
        gallery=Path(os.environ['VCARD_ASSETS'])/'gallery.json'
        photo=json.loads(gallery.read_text())['cards'][0]['preview']
        code=self.buy('business')
        args=dict(code=code,profile_url=photo)
        image=self.call('product-image',**args)['image']
        self.assertEqual(self.call('product-image',**args)['image'],image)
        doc=dict(theme='t021',whatsapp='9876543210',name='Test',products=[dict(sku='b',name='Bread',image=image)])
        with self.assertRaises(Denied):
            self.db.action(self.guest,'product-image',args,'test')
        self.call('save',code=code,revision=0,data=doc)
        def get(sid):
            with self.db.transaction() as q:
                return image_body(self.db,q,self.db.session(q,sid),'photo/'+display(code)+'/'+image)['src']
        self.assertEqual(get(self.sid),photo)
        with self.assertRaises(Denied):
            get(self.guest)
        self.call('publish',code=code,revision=1)
        self.assertEqual(get(self.guest),photo)
        doc['hidden']=['products']
        self.call('save',code=code,revision=1,data=doc)
        self.call('publish',code=code,revision=2)
        with self.assertRaises(Denied):
            get(self.guest)
        with self.assertRaisesRegex(Denied,'PHOTO'):
            self.call('save',code=self.buy('showcase'),revision=0,data=doc)

    def test_owner_only_inbox(self):
        code=self.buy('showcase')
        request=dict(code=code,phone='9123456789',note='Sample callback',consent=True)
        def guest(action,**data):
            return self.db.action(self.guest,action,data,'test')
        with self.assertRaises(Denied):
            guest('callback',**request)
        self.call('save',code=code,revision=0,data=dict(theme='t001',name='One',phone='9876543210',callback=True))
        self.call('publish',code=code,revision=1)
        guest('count',code=code,event='opens')
        self.call('count',code=code,event='opens')
        with self.assertRaises(Denied):
            guest('callback',**dict(request,consent=False))
        guest('callback',**request)
        with self.assertRaises(Denied):
            guest('inbox',code=code)
        with self.db.transaction() as q:
            self.assertNotIn(request['phone'],q.one('SELECT details FROM vc_callbacks')['details'])
        metrics=self.call('activity')['cards'][display(code)]
        self.assertEqual((metrics['opens'],metrics['callbacks']),(1,1))
        row=self.call('inbox',code=code)['requests'][0]
        self.assertEqual(row['phone'],request['phone'])
        self.assertNotIn(row['phone'],json.dumps(self.db.record(self.guest,code,False)))
        self.assertEqual(self.call('dismiss',code=code,ref=row['ref'])['requests'],[])

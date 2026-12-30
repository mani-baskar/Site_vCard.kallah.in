"""The visiting ID, server plan and published snapshot are authoritative."""
import json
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
        self.call('save',code=code,revision=0,data=dict(theme='t001',name='Shop',phone='9876543210',
                  articles=[dict(title='Update',url='https://example.org/update')]))
        self.call('publish',code=code,revision=1)
        public=self.db.record(self.guest,code,False)
        self.assertEqual(public['articles'][0]['title'],'Update')
        self.assertEqual(public['common']['products'],[])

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
        code=self.buy('connect')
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

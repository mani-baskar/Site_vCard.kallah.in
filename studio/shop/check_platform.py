"""Opt-in paired integration check. Run as a separate process against the DEV source.
Use PYTHONPATH with the V05 API first, then studio/api and the vCard repository root.
Requires the isolated VCARD_ASSETS fixture. No requests leave Flask's test client.
"""
if __name__ == "__main__":
    import base64,os,secrets,json,re
    from pathlib import Path
    from flask import Flask
    from sqlalchemy import create_engine,insert
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives import hashes,serialization
    from app.modules.platform_admin import tables as t,service,crypto as c
    from app.modules.platform_admin.routes import blueprint
    from app.core.errors import register_error_handlers
    from studio.shop.test_manager import Operations,manager,co
    os.environ.update(KALLAH_DEPLOY_ENV="dev",R2_BUCKET="kallah-dev")
    fixture=Operations()
    fixture.setUp()
    store=fixture.db
    manager.connect=lambda:store
    rid=fixture.finish(fixture.begin())["receipt"]
    single=fixture.finish(fixture.begin(co.GOODS,mobile=None))["receipt"]
    digital=fixture.finish(fixture.begin(co.WEB,mobile=None))["receipt"]
    engine=create_engine("sqlite://")
    t.metadata.create_all(engine)
    app=Flask(__name__)
    host='https://api.kallah.in'
    origin='https://admin.kallah.in'
    app.config.update(TESTING=True,PLATFORM_ADMIN_ENABLED=True,ADMIN_TEST_ENGINE=engine,ADMIN_CODE_SECRET=secrets.token_hex(32),ADMIN_ALLOWED_ORIGINS=[origin])
    register_error_handlers(app)
    app.register_blueprint(blueprint,url_prefix="/api/v1/admin")
    phone=ec.generate_private_key(ec.SECP256R1())
    with app.test_request_context(),engine.begin() as db:
        did=c.uid()
        db.execute(insert(t.admins).values(admin_id=1,status='active',schema_version=5,created_at=c.now()))
        db.execute(insert(t.devices).values(installation_id=did,admin_id=1,status='active',created_at=c.now(),label="fixture",fingerprint=c.digest("fixture"),public_key=phone.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)))
        session=service.new_session(db,"browser",did,"fixture")
        mobile=service.new_session(db,"mobile",did,"fixture")
    web=app.test_client()
    web.set_cookie('__Host-kallah_workspace','dev.'+session['token'],secure=True,domain='api.kallah.in')
    headers={'Origin':origin,'X-Kallah-Env':'dev','X-Kallah-Admin-UI':'scoped','X-CSRF-Token':session['csrf_token']}
    def request(path,body=None,from_phone=False,header=headers,client=web,expect=200):
        hd={'Authorization':'Bearer '+mobile['token'],'X-Kallah-Env':'dev'} if from_phone else header
        res=client.open('/api/v1/admin'+path,method='POST' if body is not None else 'GET',json=body,headers=hd,base_url=host)
        if res.status_code!=expect:raise AssertionError((path,res.status_code,res.json.get('error')))
        if path.startswith('/vcard-shop/stand'):
            assert res.headers.get('Cache-Control') == 'no-store'
        return res.json.get("data")
    def approve(id):
        ref='/approvals/'+id
        proof=request(ref+'/challenge',{'decision':'approve'},True)
        signature=phone.sign(proof['signing_payload'].encode(),ec.ECDSA(hashes.SHA256()))
        return request(ref+'/decide',dict(decision="approve",challenge_id=proof['challenge_id'],signature=base64.b64encode(signature).decode()),True)["code"]
    def tests():
        req=dict(resource="vcard-dispatch",operation="update",target_id=rid,expected_revision=0,idempotency_key=c.uid(),changes=dict(state="dispatched",tracking="QRT-1456",courier="Parcel Express"))
        url='/vcard-shop/orders'
        request(url,client=app.test_client(),expect=401)
        request(url,from_phone=True,expect=403)
        request(url,header={**headers,'Origin':'https://example.invalid'},expect=403)
        request('/approvals',req,header={**headers,'X-CSRF-Token':'invalid'},expect=403)
        assert request(url)['counts']=={'new':2,'digital':1}
        assert request('/vcard-shop/detail?receipt='+rid)['address']['pin']=='620001'
        assert all(row['mobile_last4']=='6789' for row in request(url)['orders'])
        assert '9123456789' not in json.dumps(request(url))
        for receipt in (rid,single,digital):
            path='/vcard-shop/detail?receipt='+receipt
            request(path,client=app.test_client(),expect=401)
            assert request(path)['customer_mobile']=='9123456789'
        query=dict(search='+91 91234 56789',status='all',page=0)
        request(url,query,client=app.test_client(),expect=401)
        request(url,query,from_phone=True,expect=403)
        request(url,query,header={**headers,'X-CSRF-Token':'invalid'},expect=403)
        assert len(request(url,query)['orders'])==3
        assert not request(url,dict(search='9234567890'))['orders']
        upload='/vcard-shop/product-approval'
        images=['data:image/webp;base64,'+base64.b64encode((co.HERE/'images'/f'{sku}.webp').read_bytes()).decode()
                for sku in ('violet','pocket')]
        item=dict(name='Acrylic',category='stands',price=419,finish='Matt',detail='Desk',
                  active=True,photos=images,videos=['https://youtu.be/123456789AB'])
        product=dict(resource='vcard-products',operation='create',target_id='sample-stand',
                     changes=item,expected_revision=0,idempotency_key=c.uid())
        request(upload,req,expect=400)
        request('/approvals',product,expect=413)
        request(upload,product,from_phone=True,expect=403)
        ticket=request(upload,product)
        assert 'base64' not in json.dumps(ticket)
        aid=ticket['approval_id']
        assert request('/approvals/'+aid+'/commit',dict(code=approve(aid)))['status']=='completed'
        new=next(x for x in manager.read(store,'products',{})['items'] if x['id']=='sample-stand')
        assert all(x['id']!='sample-stand' for x in fixture.call('shop-catalog')['items'])
        assert [new['image'],*new['gallery']]==images and new['youtube']==['123456789AB']
        payload=request('/approvals',req)
        assert payload['status']=='pending' and request('/approvals',req)==payload
        aid=payload['approval_id']
        ref='/approvals/'+aid+'/commit'
        request(ref,dict(code='123456'),expect=409)
        assert not manager.read(store,'detail',dict(receipt=rid))['shipment']['tracking']
        code=approve(aid)
        assert request(ref,dict(code=code))['status']=='completed'
        request(ref,dict(code=code),expect=409)
        assert 'QRT-1456' in json.dumps(fixture.call("shop-orders"))
        request('/approvals',{**req,"idempotency_key":c.uid()},expect=409)
        fixture.batch()
        listing, detail, reveal = ['/vcard-shop/'+s for s in ('stands','stand-detail','stand-key')]
        lookup = dict(code='ABC-234')
        for path in (listing, detail, reveal):
            body = {} if path == listing else lookup
            request(path, body, client=app.test_client(), expect=401)
            request(path, body, from_phone=True, expect=403)
            request(path, body, header={**headers,'X-CSRF-Token':'bad'}, expect=403)
            request(path, body, header={**headers,'Origin':'https://example.invalid'}, expect=403)
            request(path, expect=404)
        assert request(listing,dict(search='abc234'))['counts']=={'stock':1}
        key=request(reveal,lookup)['activation_key']
        assert key not in json.dumps(request(detail,lookup))
        sale=dict(resource=manager.STAND,operation='update',target_id='ABC-234',
                  expected_revision=0,idempotency_key=c.uid(),changes={'sale_ref':'TEST-01'})
        request('/approvals',sale,from_phone=True,expect=403)
        ticket=request('/approvals',sale)
        assert ticket==request('/approvals',sale) and key not in json.dumps(ticket)
        aid=ticket['approval_id']
        ref='/approvals/'+aid+'/commit'
        request(ref,dict(code='123456'),expect=409)
        assert request(detail,lookup)['state']=='stock'
        code=approve(aid)
        assert request(ref,dict(code=code))['status']=='completed'
        request(ref,dict(code=code),expect=409)
        assert request(detail,lookup)['state']=='sold'
        assert request(reveal,lookup)['activation_key']==key
        fixture.call('key',code='ABC234',key=key)
        fixture.call('begin',purpose='claim')
        fixture.call('verify',otp='4821')
        claimed=request(detail,lookup)
        assert claimed['state']=='claimed' and claimed['customer_mobile']=='9123456789'
        request(reveal,lookup,expect=409)
        with engine.connect() as db:
            rows=db.execute(t.audit.select().where(t.audit.c.event=='vcard.stand.key')).mappings().all()
            assert len(rows)==2 and all(x['target_id']=='ABC-234' for x in rows)
            assert key not in str(rows)
        print('Stand scope, no-store, key audit, approved sale, OTP claim and retirement PASS')
        print('Admin auth, CSRF, duplicate, detail, signed approval, commit, replay, customer tracking and stale revision PASS')
        from studio.shop.test_printing import setup,example,request as make_request
        from vCard.shop import printing
        setup(store)
        url='/vcard-shop/print/'
        request(url+'templates',client=app.test_client(),expect=401)
        request(url+'templates',from_phone=True,expect=403)
        request(url+'approval',{},header={**headers,'X-CSRF-Token':'invalid'},expect=403)
        def print_change(kind,details):
            body=make_request(kind,details)
            a=request(url+'approval',body)
            assert 'png' not in json.dumps(a) and 'url_box' not in json.dumps(a)
            if kind==printing.TEMPLATE:
                assert request(url+'approval',body)['approval_id']==a['approval_id']
            aid=a['approval_id']
            path='/approvals/'+aid+'/commit'
            confirmation=dict(code=approve(aid))
            result=request(path,confirmation)
            assert result['status']=='completed'
            if kind==printing.TEMPLATE:
                request(path,confirmation,expect=409)
            return result['target_id']
        # The shared host refuses a single upload above 2 MiB even before Flask.
        from PIL import Image
        app.config.update(MAX_CONTENT_LENGTH=2*1024*1024)
        sample=example()
        png=printing.art.png(Image.frombytes("RGB",(1100,880),os.urandom(1100*880*3)))
        sample["png"]=base64.b64encode(png).decode()
        assert len(sample["png"])>app.config["MAX_CONTENT_LENGTH"]
        request('/approvals',make_request(printing.TEMPLATE,sample),expect=413)
        request(url+'approval',make_request(printing.TEMPLATE,sample),expect=413)
        encoded=sample.pop("png")
        sample["chunks"]=[request(url+'chunk',dict(block=encoded[i:i+1600000]))["ticket"]
                          for i in range(0,len(encoded),1600000)]
        tpl=print_change(printing.TEMPLATE,sample)
        assert request(url+'config?id='+tpl)['qr']['margin']==4
        assert request(url+'symbol',dict(url=example()['url']))['matrix']
        batch=print_change(printing.BATCH,dict(template_id=tpl,revision=1,mode='new',count=2,plan='individual',years=1))
        assert request(url+'advance',dict(id=batch))['counts']['ready']==2
        job=request(url+'batch?id='+batch)
        assert job['items'][0]['inventory']=='stock'
        request(url+'files/output/'+batch+'/1',client=app.test_client(),expect=401)
        for kind,id_,prefix in [('base',tpl,b'\x89PNG'),('output',batch,b'\x89PNG'),('zip',batch,b'PK')]:
            with web.get('/api/v1/admin'+url+'files/'+kind+'/'+id_+'/1',headers=headers,base_url=host) as result:
                assert result.status_code==200 and result.get_data().startswith(prefix)
                if kind=='base':
                    assert result.get_data()==png
                assert result.headers['Cache-Control']=='no-store' and 'attachment' in result.headers['Content-Disposition']
        sale=print_change(printing.SALE,dict(batch_id=batch,seqs=[1],channel='dealer',dealer='Fixture',order_ref='W-1',gross=20000))
        print_change(printing.PAYMENT,dict(batch_id=batch,sale_id=sale,amount=10000,previous=0))
        assert request(url+'sale?id='+sale)['received']==10000
        assert request(url+'history',dict(search='W-1'))['totals']['units']==1
        print('Print template, batch, signed sale and payment, protected PNG and ZIP, replay PASS')
    tests()
    fixture.doCleanups()

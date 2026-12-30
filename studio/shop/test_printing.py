"""Isolated production workflow tests. No private art, live keys or customer data."""
import base64
import hashlib
from io import BytesIO
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import uuid
from zipfile import ZipFile
from PIL import Image
import zxingcpp

from . import test_manager as ops
from vCard.model import Denied
from vCard.shop import printing as p, artwork as art

def setup(store):
    with store.transaction() as q:
        for command in Path(p.__file__).with_name("printing.sql").read_text().split(";"):
            if command.strip():
                q.execute(command.split(" ENGINE=")[0])


def example():
    base=Image.new("RGBA",(700,560),"#fefdfa")
    base.putpixel((0,0),(50,150,170,120))
    return dict(name="Test · கல்லா",category="qr-code",design_id="027",url="https://example.org/a?x=1&b=2",
                png=base64.b64encode(art.png(base)).decode(),
                qr=dict(corners=[[.24,.18],[.71,.18],[.71,.7675],[.24,.7675]],margin=4,rotation=0,scale=1,
                        foreground="#10233d",background="#ffffff",transparent=False))


def request(kind,details,target=None,rev=0):
    return dict(resource=kind,operation="update" if rev else "create",target_id=target or uuid.uuid4().hex,
                expected_revision=rev,changes=details,idempotency_key=str(uuid.uuid4()))


class Printing(TestCase):
    new,call,begin,finish=ops.Operations.new,ops.Operations.call,ops.Operations.begin,ops.Operations.finish

    def setUp(self):
        ops.Operations.setUp(self)
        setup(self.db)
        home=patch.object(ops.manager,"HOME",Path(self.tmp.name))
        home.start()
        self.addCleanup(home.stop)
        self.details=example()
        self.tpl=self.save(p.TEMPLATE,self.details)

    def save(self,*args):
        change=p.prepare(self.db,request(*args))
        self.assertNotIn("base64",json.dumps(change))
        approval=str(uuid.uuid4())
        result=p.execute(self.db,change,approval)
        self.assertEqual(result,p.execute(self.db,change,approval))
        return result["target_id"]

    def job(self,**kw):
        return self.save(p.BATCH,dict(template_id=self.tpl,revision=1,**kw))

    def frosted(self):
        return dict(self.details["qr"], background="#edd6e8", margin=2,
                    frost=dict(frame=[.20,.14,.76,.82],opacity=60,zoom=100,
                               diamond=False,auto=True,shade="near"))

    def test_translucent_opening_and_independent_zoom(self):
        base=base64.b64decode(self.details["png"])
        spec=art.placement(self.frosted(),700,560)
        proof=art.load_png(art.render(base,spec,self.details["url"]))
        self.assertEqual(proof.getpixel((150,100)),(237,214,232,153))
        self.assertEqual(proof.getpixel((0,0)),(50,150,170,120))
        self.assertEqual(proof.getpixel((130,100)),art.load_png(base).getpixel((130,100)))
        self.assertEqual(art.load_png(base).getpixel((150,100)),(254,253,250,255))
        spec["frost"]["zoom"]=90
        smaller=art.load_png(art.render(base,spec,self.details["url"]))
        self.assertEqual(smaller.getpixel((150,100))[3],0)
        self.assertEqual(proof.crop((168,101,497,430)).tobytes(),smaller.crop((168,101,497,430)).tobytes())
        for invalid in (dict(frame=[.1,.1,.1,.4]),dict(zoom=45),dict(opacity=float('nan')),
                        dict(auto=1),dict(diamond="false"),dict(shade="unknown")):
            with self.subTest(invalid=invalid), self.assertRaises(Denied):
                art.placement(dict(spec,frost=dict(spec["frost"],**invalid)),700,560)

    def test_white_underbase_is_local_and_scene_independent(self):
        spec=self.frosted()
        spec["frost"]["underbase"]=True
        base=base64.b64decode(self.details["png"])
        proof=art.load_png(art.render(base,spec,self.details["url"]))
        self.assertEqual(proof.getpixel((0,0)),(50,150,170,120))
        self.assertEqual(proof.getpixel((150,100)),(244,230,241,255))
        self.assertEqual(proof.crop((168,101,497,430)).getchannel("A").getextrema(),(255,255))
        spec["frost"]["zoom"]=60
        small=art.load_png(art.render(base,spec,self.details["url"]))
        self.assertEqual(small.getpixel((150,100))[3],0)
        self.assertEqual(small.getpixel((169,102)),(255,255,255,255))
        spec["transparent"]=True
        clear=art.load_png(art.render(base,spec,self.details["url"]))
        self.assertEqual(clear.getpixel((169,102))[3],0)
        spec["frost"]["underbase"]="yes"
        with self.assertRaises(Denied):
            art.placement(spec,700,560)

    def test_shade_priority_and_manual_choice(self):
        spec=self.frosted()
        for fails,expected in [(0,"near"),(1,"tint"),(2,"safe")]:
            with patch.object(art,"render",side_effect=[Denied("PRINT_SCAN")]*fails+[b"ok"]) as attempt:
                result,proof=art.verified_proof(b"",spec,self.details["url"])
                self.assertEqual(proof,b"ok")
                self.assertEqual(attempt.call_count,fails+1)
                self.assertEqual(result["frost"]["shade"],expected)
                if fails:
                    self.assertEqual(attempt.call_args_list[1].args[1]["background"],"#e7e9ec")
        spec["frost"]["auto"]=False
        with patch.object(art,"render",side_effect=Denied("PRINT_SCAN")) as attempt, self.assertRaises(Denied):
            art.verified_proof(b"",spec,self.details["url"])
        self.assertEqual(attempt.call_count,1)

    def test_matching_stand_revision(self):
        link=dict(template_id=self.tpl,revision=1)
        keychain=dict(self.details,category="keychain",qr=dict(self.frosted(),stand=link))
        pending=p.prepare(self.db,request(p.TEMPLATE,keychain))
        self.save(p.TEMPLATE,self.details,self.tpl,1)
        with self.assertRaises(Denied):
            p.execute(self.db,pending,str(uuid.uuid4()))
        with self.assertRaises(Denied):
            p.prepare(self.db,request(p.TEMPLATE,keychain))
        link["revision"]=2
        item=self.save(p.TEMPLATE,keychain)
        config=p.view(self.db,"config",{"id":item})
        self.assertEqual((config["stand_id"],config["stand_revision"]),(self.tpl,2))
        self.assertEqual(config["qr"]["frost"],keychain["qr"]["frost"])

    def test_shop_original_private_and_pinned(self):
        folder=ops.manager.HOME/"print-originals-v1"
        with self.assertRaises(Denied):
            p.download(self.db,"original","001",0)
        folder.mkdir()
        index={}
        for k,color in [("001","#fffefa"),("k001","#defedf")]:
            b=BytesIO()
            Image.new("RGBA",(1024,1536),color).save(b,format="WEBP",lossless=True)
            payload=b.getvalue()
            (folder/(k+".webp")).write_bytes(payload)
            index[k]=dict(name=p.DESIGNS["001"]["name"],x=343,y=746,s=592,
                          sha256=hashlib.sha256(payload).hexdigest())
        (folder/"index.json").write_text(json.dumps(index))
        design=next(r for r in p.view(self.db,"templates",{})["designs"] if r["id"]=="001")
        original=design["original"]
        self.assertEqual(original["x"],343)
        data,_=p.download(self.db,"original","001",0)
        self.assertEqual(art.load_png(data).size,(1024,1536))
        self.assertNotEqual(p.download(self.db,"original","001",1)[0],data)
        # The optional preview must never be used as the saved print base.
        self.assertNotIn("preview_base",original)
        self.assertEqual(p.download(self.db,"quick","001",0)[0],data)
        previews=ops.manager.HOME/"print-previews-v1"
        previews.mkdir()
        fast=base64.b64decode(self.details["png"])
        sha=original["sha256"]
        manifest={sha:dict(base=hashlib.sha256(data).hexdigest(),digest=hashlib.sha256(fast).hexdigest())}
        (previews/"index.json").write_text(json.dumps(manifest))
        (previews/(sha+".png")).write_bytes(fast)
        record=next(r for r in p.view(self.db,"templates",{})["designs"] if r["id"]=="001")
        self.assertEqual(record["original"]["preview_base"],manifest[sha]["base"])
        self.assertNotIn("preview_base",record["keychain"])
        self.assertEqual(p.download(self.db,"quick","001",0)[0],fast)
        self.assertNotEqual(p.download(self.db,"quick","001",1)[0],fast)
        self.assertEqual(p.download(self.db,"original","001",0)[0],data)
        details=dict(self.details,design_id="001",original_sha256=original["sha256"])
        details.pop("png")
        template=self.save(p.TEMPLATE,details)
        self.assertEqual(p.download(self.db,"base",template,0)[0],data)
        for invalid in (dict(category="keychain"),dict(original_sha256="0"*64),
                        dict(design_id="../001"),dict(png=""),dict(design_id="002")):
            with self.assertRaises(Denied):
                p.source_png(None,dict(details,**invalid))
        for key,seq in (("001",2),("000",0),("../001",0),("k001",1)):
            with self.assertRaises(Denied):
                p.download(self.db,"original",key,seq)
            with self.assertRaises(Denied):
                p.download(self.db,"quick",key,seq)
        (previews/(sha+".png")).write_bytes(b"wrong image")
        self.assertEqual(p.download(self.db,"quick","001",0)[0],data)
        (previews/"index.json").write_text("[]")
        self.assertEqual(p.preview_index(),{})
        (folder/"001.webp").write_bytes(b"corrupt")
        with self.assertRaises(Denied):
            p.download(self.db,"original","001",0)
        self.assertEqual(p.download(self.db,"base",template,0)[0],data)

    def render(self,key):
        while p.advance(self.db,key)["counts"].get("queued"):
            pass
        return p.view(self.db,"batch",dict(id=key))["items"]

    def test_full_hundred(self):
        key=self.job(mode="new",count=100,plan="business",years=1,print_cost=54000,print_paid=40000)
        rows=self.render(key)
        self.assertEqual(len({x['link_id'] for x in rows}),100)
        stream,_=p.download(self.db,"zip",key,0)
        with ZipFile(BytesIO(b"".join(stream))) as z:
            self.assertEqual(len(z.namelist()),100)
            for row in rows:
                self.assertEqual(row['state'],'ready')
                data=z.read(row["link_id"]+".png")
                with Image.open(BytesIO(data)) as im:
                    self.assertEqual(im.size,(700,560))
                    self.assertEqual(im.getpixel((0,0)),(50,150,170,120))
                    self.assertEqual(zxingcpp.read_barcode(im).text,row["url"])
        code=rows[0]["link_id"]
        self.assertTrue(ops.manager.read(self.db,"stand-key",{"code":code})["activation_key"])
        sale=dict(batch_id=key,channel="dealer",dealer="Trichy",seqs=[1,2],order_ref="DL-1",gross=140000,received=100000)
        self.save(p.SALE,sale)
        history=p.view(self.db,"history",{"search":code})
        self.assertEqual(history["totals"]["gross"],140000)
        self.assertEqual(history["totals"]["print_paid"],40000)
        self.assertEqual(ops.manager.read(self.db,"stand-detail",dict(code=code))["state"],"sold")
        with self.assertRaises(Denied):
            self.save(p.SALE,dict(sale,order_ref="DL-2"))
        with self.assertRaises(Denied):
            self.save(p.SALE,dict(sale,seqs=[3]))
        self.assertEqual(p.view(self.db,"batch",dict(id=key))["items"][2]["inventory"],"stock")

    def test_copy_edit_archive_old_revision(self):
        key=self.job(mode="links",links=[self.details["url"]])
        spec={k:v for k,v in self.details.items() if k!="png"}
        spec.update(source=self.tpl,source_revision=1,category="keychain",name="Copy")
        self.save(p.TEMPLATE,spec)
        spec["category"]="qr-code"
        self.save(p.TEMPLATE,spec,self.tpl,1)
        with self.assertRaises(Denied):
            self.save(p.TEMPLATE,spec,self.tpl,1)
        self.save(p.TEMPLATE,dict(delete=True),self.tpl,2)
        self.assertEqual(len(p.view(self.db,"templates",{})["templates"]),1)
        self.assertEqual(self.render(key)[0]["state"],"ready")
        self.assertEqual(p.download(self.db,"output",key,1)[0],
                         art.render(base64.b64decode(self.details["png"]),self.details["qr"],self.details["url"]))

    def test_number_identity_and_signed_revision(self):
        cfg=lambda:p.view(self.db,"config",dict(id=self.tpl))
        self.assertEqual(cfg()["name"],p.DESIGNS["027"]["name"])
        with self.assertRaises(Denied):
            self.save(p.TEMPLATE,self.details)
        for change in (dict(category="keychain"),dict(design_id="001")):
            with self.assertRaises(Denied):
                self.save(p.TEMPLATE,dict(self.details,**change),self.tpl,1)
        revised=dict(self.details,name="Accidental rename",qr=dict(self.details["qr"],margin=6))
        self.save(p.TEMPLATE,revised,self.tpl,1)
        self.assertEqual((cfg()["revision"],cfg()["name"],cfg()["qr"]["margin"]),
                         (2,p.DESIGNS["027"]["name"],6))
        self.assertEqual(len(p.view(self.db,"templates",{})["templates"]),1)
        self.save(p.TEMPLATE,dict(self.details,category="keychain"))
        self.assertEqual(len(p.view(self.db,"templates",{})["templates"]),2)

    def test_last_plus_one_archives_duplicates_and_stale_approval(self):
        next_id=lambda:p.view(self.db,"templates",{})["next_design_id"]
        first=f"{max(map(int,p.DESIGNS))+1:03d}"
        self.assertEqual(next_id(),first)
        spec=dict(self.details,design_id=first,name="Private original")
        stale=p.prepare(self.db,request(p.TEMPLATE,dict(spec,category="keychain")))
        key=self.save(p.TEMPLATE,spec)
        with self.assertRaises(Denied):
            p.execute(self.db,stale,str(uuid.uuid4()))
        with self.assertRaises(Denied):
            self.save(p.TEMPLATE,dict(spec,design_id="999"))
        self.save(p.TEMPLATE,dict(spec,name="Renamed"),key,1)
        cfg=p.view(self.db,"config",dict(id=key))
        self.assertEqual((cfg["name"],cfg["design_id"]),("Private original",first))
        copy=dict(spec,design_id="",category="keychain",source=key,source_revision=2,name="Copy")
        del copy["png"]
        dup=self.save(p.TEMPLATE,copy)
        self.assertEqual(int(p.view(self.db,"config",dict(id=dup))["design_id"]),int(first)+1)
        self.assertEqual(p.download(self.db,"base",key,0)[0],p.download(self.db,"base",dup,0)[0])
        self.save(p.TEMPLATE,dict(delete=True),dup,1)
        self.assertEqual(int(next_id()),int(first)+2)

    def test_invalid(self):
        for link in ("javascript:alert(1)","https://bad host","https://a:b@example.org","https://vcard.kallah.in/ABC-234"):
            with self.assertRaises(Denied):
                self.job(mode="links",links=[link])
        for override in ({"corners":[[.1,.1]]*4},{"foreground":"#ffffff"},{"margin":-1},{"scale":False}):
            with self.assertRaises(Denied):
                self.save(p.TEMPLATE,dict(self.details,qr=dict(self.details["qr"],**override)))
        with self.assertRaises(Denied):
            art.load_png(b"fake.png")
        with self.assertRaises(Denied):
            p.asset("../config.json")

    def test_perspective_transparent(self):
        q=dict(self.details["qr"],transparent=True,rotation=9,corners=[[.28,.10],[.77,.21],[.67,.89],[.15,.72]])
        k=self.save(p.TEMPLATE,dict(self.details,design_id="",qr=q))
        self.assertEqual(p.download(self.db,"base",k,0)[0],base64.b64decode(self.details["png"]))
        self.assertEqual(p.view(self.db,"config",dict(id=k))["qr"]["corners"],q["corners"])

    def test_inventory_and_stale_sale(self):
        ops.Operations.batch(self)
        key=self.job(mode="inventory",links=["ABC234","ABC-235"])
        with self.assertRaises(Denied):
            p.download(self.db,"zip",key,0)
        self.render(key)
        sale=request(p.SALE,dict(batch_id=key,channel="flipkart",order_ref="OD-123",gross=80000,seqs=[1,2]))
        prepared=p.prepare(self.db,sale)
        with self.db.transaction() as q:
            q.execute("UPDATE vc_cards SET state='sold',sale_ref='Other' WHERE code='ABC235'")
        with self.assertRaises(Denied):
            p.execute(self.db,prepared,str(uuid.uuid4()))
        self.assertEqual(ops.manager.read(self.db,"stand-detail",dict(code="ABC234"))["state"],"stock")

    def test_linked_order(self):
        receipt=self.finish(self.begin())["receipt"]
        k=self.job(mode="shop",receipt=receipt,line_no=0)
        self.assertEqual(self.render(k)[0]["inventory"],"claimed")
        with self.assertRaises(Denied):
            self.job(mode="shop",receipt=receipt,line_no=1)
        req=dict(batch_id=k,seqs=[1],order_ref="ignored",channel="shop",gross=1)
        sid=self.save(p.SALE,req)
        sale=p.view(self.db,"sale",dict(id=sid))
        self.assertEqual(sale["gross"],ops.manager.read(self.db,"detail",dict(receipt=receipt))["quote"]["items"][0]["amount"])
        self.assertEqual(self.render(k)[0]["inventory"],"claimed")

    def test_partial_payments_and_concurrent_approval(self):
        key=self.job(mode="links",links=["https://example.com/service"],print_cost=9000,print_paid=4500)
        self.render(key)
        sid=self.save(p.SALE,dict(batch_id=key,seqs=[1],channel="amazon",order_ref="AMZ-42",gross=67500,received=30000))
        printer=dict(batch_id=key,previous=4500,amount=3500,note="Receipt 2")
        stale=p.prepare(self.db,request(p.PAYMENT,printer))
        self.save(p.PAYMENT,printer)
        with self.assertRaises(Denied):
            p.execute(self.db,stale,str(uuid.uuid4()))
        with self.assertRaises(Denied):
            self.save(p.PAYMENT,dict(printer,previous=8000))
        self.save(p.PAYMENT,dict(batch_id=key,sale_id=sid,previous=30000,amount=37500))
        receipt=p.view(self.db,"sale",dict(id=sid))
        self.assertEqual(receipt["received"],67500)
        self.assertEqual(len(receipt["payments"]),1)
        info=p.view(self.db,"batch",dict(id=key))["job"]
        self.assertEqual(info["print_paid"],8000)
        self.assertEqual(info["payments"][0]["note"],"Receipt 2")

    def test_url_with_category_and_stock_transition(self):
        ops.Operations.batch(self)
        link=p.DOMAIN+"ABC-234?category=gold&sub=short"
        key=self.job(mode="links",links=[link])
        self.assertEqual(self.render(key)[0]["url"],link)
        with self.db.transaction() as q:
            q.execute("INSERT INTO vc_accounts VALUES('o1','p1',42)")
            q.execute("UPDATE vc_cards SET state='claimed',owner_id='o1',key_mac=NULL WHERE code='ABC234'")
        with self.assertRaises(Denied):
            self.save(p.SALE,dict(batch_id=key,seqs=[1],channel="local",order_ref="POS-56",gross=1000))

    def test_pasted_hundred_resume_and_scan_failure(self):
        links=["https://example.org/products/"+str(i) for i in range(100)]
        k=self.job(mode="links",links=links,job_ref="BILL-123")
        with patch.object(p.time,"monotonic",side_effect=(0,10)):
            counts=p.advance(self.db,k)["counts"]
        self.assertEqual(counts,dict(ready=1,queued=99))
        self.assertEqual(p.view(self.db,"history",dict(search="bill-123"))["jobs"][0]["batch_id"],k)
        rows=self.render(k)
        self.assertEqual([x["url"] for x in rows],links)
        self.assertTrue(all(x["state"]=="ready" for x in rows))
        fail=self.job(mode="links",links=["https://example.org/"+"x"*950])
        self.assertEqual(self.render(fail)[0]["state"],"failed")
        for kind in ("zip","output"):
            with self.assertRaises(Denied):
                p.download(self.db,kind,fail,1)

    def test_high_resolution_lossless(self):
        base=Image.new("RGBA",(2400,3600),(250,241,225,203))
        base.info.update(dpi=(600,600),srgb=0,gamma=0.45455)
        qr=dict(self.details["qr"],corners=[[.20,.30],[.80,.30],[.80,.70],[.20,.70]])
        data=art.render(art.png(base),qr,self.details["url"])
        with Image.open(BytesIO(data)) as final:
            self.assertEqual(final.size,base.size)
            self.assertAlmostEqual(final.info["dpi"][0],600,places=1)
            self.assertEqual((final.info["gamma"],final.info["srgb"]),(0.45455,0))
            for bounds in ((0,0,2400,1080),(0,1080,480,2520),(1920,1080,2400,2520),(0,2520,2400,3600)):
                self.assertEqual(final.crop(bounds).tobytes(),base.crop(bounds).tobytes())

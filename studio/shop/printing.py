"""Private, signed DEV production jobs. Import only from scoped Admin handlers."""
import base64
import binascii
import csv
import hashlib
import io
import json
import os
import re
import secrets
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile, ZIP_STORED

from . import DESIGNS, FIELDS, RECEIPTS, manager
from . import artwork as art
from ..model import Denied, check, code_of, display, dump, text, token

TEMPLATE = "vcard-template"
BATCH = "vcard-batch"
SALE = "vcard-print-sale"
PAYMENT = "vcard-print-payment"
TABLES = {TEMPLATE: ("vc_print_templates","template_id"), BATCH: ("vc_print_batches","batch_id"),
          SALE: ("vc_print_sales","sale_id"), PAYMENT: ("vc_print_payments","payment_id")}
CHANNELS = ("online","flipkart","amazon","meesho","dealer","local","other","shop")
DOMAIN = "https://vcard.kallah.in/"
ID = r"[0-9a-f]{32}"


def identifier(raw):
    check(isinstance(raw,str) and re.fullmatch(ID,raw),"PRINT_ID")
    return raw


def money(row, name):
    n=row.get(name,0)
    check(type(n) is int and 0 <= n <= 100000000000, "PRINT_MONEY")
    return n


def private(store, data):
    return store.delivery_box().encrypt(dump(data).encode()).decode()


def unpack(store, box):
    return json.loads(store.delivery_box().decrypt(box.encode()).decode())


def asset(relative):
    # Only registered, server-generated relative paths can reach this function.
    root=(manager.HOME/"storage").resolve()
    path=(root/relative).resolve()
    check(path.is_relative_to(root) and not Path(relative).is_absolute(), "PRINT_PATH")
    return path


def write(path, data):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
        tmp=Path(file.name)
        try:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)


def template(q, key, lock=False):
    row=q.one("SELECT * FROM vc_print_templates WHERE template_id=? AND archived=0",identifier(key),lock=lock)
    check(row,"PRINT_TEMPLATE",404)
    return row


def next_design(q, lock=False):
    """Both products share the catalogue sequence. Archived numbers stay used."""
    row=q.one("SELECT design_id FROM vc_print_templates WHERE design_id<>'' ORDER BY design_id DESC LIMIT 1",
              lock=lock)
    last=max(max(map(int,DESIGNS),default=0),int(row["design_id"]) if row else 0)
    return f"{last+1:03d}" if last<999 else None


def design_identity(q, data, old=None, lock=False):
    """Resolve the same identity before approval and at commit."""
    design=text(data,"design_id",3)
    category=data["category"]
    if old:
        check((design,category)==(old["design_id"],old["category"]),"STALE_REVISION",409)
        return design,old["name"]
    if design in DESIGNS:
        check(not q.one("""SELECT template_id FROM vc_print_templates
                        WHERE category=? AND design_id=? AND archived=0 LIMIT 1""",
                        category,design,lock=lock),"STALE_REVISION",409)
        return design,DESIGNS[design]["name"]
    expected=next_design(q,lock)
    check(expected,"PRINT_DESIGN",409)
    check(not design or design==expected,"STALE_REVISION",409)
    return expected,manager.clean(data,"name",90)


def preview_index():
    """Optional private 640 x 960 proofs keyed by the original WebP digest."""
    try:
        items=json.loads((manager.HOME/"print-previews-v1"/"index.json").read_bytes())
    except (OSError,ValueError):
        return {}
    if not isinstance(items,dict):
        return {}
    return {k:item for k,item in items.items() if isinstance(item,dict) and
            all(isinstance(v,str) and re.fullmatch("[0-9a-f]{64}",v)
                for v in (k,item.get("base"),item.get("digest")))}


def frost_index():
    """Colour and aperture measurements for the exact private numbered masters."""
    try:
        items=json.loads((manager.HOME/"print-frost-v1"/"index.json").read_bytes())
    except (ValueError,OSError):
        return {}
    if not isinstance(items,dict):
        return {}
    result={}
    for key,v in items.items():
        if not isinstance(v,dict) or v.get("default") not in ("near","tint","safe"):
            continue
        if not all(isinstance(v.get(k),str) and re.fullmatch("#[0-9a-f]{6}",v[k])
                   for k in ("fg","near","tint")):
            continue
        frame=v.get("frame")
        if (not isinstance(frame,list) or len(frame)!=4 or
                not all(type(n) in (int,float) and 0<=n<=1 for n in frame) or
                frame[2]<=frame[0] or frame[3]<=frame[1] or type(v.get("diamond")) is not bool or
                type(v.get("opacity")) is not int or not 0<v["opacity"]<=100):
            continue
        result[key]={k:v.get(k) for k in ("fg","near","tint","opacity","frame","diamond","default","sha256")}
    return result


def originals():
    """Optional DEV pack, outside both web roots. Never use a customer preview."""
    folder=manager.HOME/"print-originals-v1"
    try:
        items=json.loads((folder/"index.json").read_bytes())
    except (OSError,ValueError):
        return {}
    if not isinstance(items,dict):
        return {}
    result={}
    for key,item in items.items():
        if not re.fullmatch(r"k?[0-9]{3}",key) or not isinstance(item,dict):
            continue
        if key[-3:] not in DESIGNS or item.get("name")!=DESIGNS[key[-3:]]["name"]:
            continue
        x,y,s=(item.get(a) for a in ("x","y","s"))
        sha=item.get("sha256")
        if (all(type(n) is int for n in (x,y,s)) and min(x,y)>=0 and s>0
                and x+s<=1024 and y+s<=1536 and isinstance(sha,str) and re.fullmatch(r"[a-f0-9]{64}",sha)):
            result[key]=dict(x=x,y=y,s=s,sha256=sha)
    return result


def shop_png(design,category,expected):
    # Only these two product choices and registered numeric codes can select files.
    check(isinstance(design,str) and design in DESIGNS and category in ("qr-code","keychain"),"PRINT_DESIGN")
    records=originals()
    key="k"+design if category=="keychain" and "k"+design in records else design
    item=records.get(key)
    check(item,"PRINT_UNAVAILABLE",404)
    check(expected==item["sha256"],"STALE_REVISION",409)
    try:
        raw=(manager.HOME/"print-originals-v1"/(key+".webp")).read_bytes()
        check(hashlib.sha256(raw).hexdigest()==expected,"PRINT_UNAVAILABLE",409)
        with art.Image.open(io.BytesIO(raw),formats=["WEBP"]) as image:
            check(image.size==(1024,1536) and not getattr(image,"is_animated",False),"PRINT_PNG")
            return art.png(image.convert("RGBA"))
    except (OSError,ValueError):
        raise Denied("PRINT_UNAVAILABLE",404) from None


def source_png(q, data):
    if "original_sha256" in data:
        check(not any(k in data for k in ("source","png","chunks")),"PRINT_PNG")
        return shop_png(data.get("design_id"),data.get("category"),data["original_sha256"])
    if "png" in data:
        raw=data["png"]
        check(isinstance(raw,str) and len(raw) <= 28000000, "PRINT_PNG")
        try:
            return base64.b64decode(raw,validate=True)
        except (ValueError,binascii.Error):
            raise Denied("PRINT_PNG") from None
    src=template(q,data.get("source"))
    check(src["revision"]==data.get("source_revision"),"STALE_REVISION",409)
    return asset(src["base_path"]).read_bytes()


def configuration(q, key, revision, data, folder, old=None):
    design,name=design_identity(q,data,old)
    base=source_png(q,data)
    width,height=art.load_png(base).size
    qr=art.placement(data.get("qr"),width,height)
    url=art.website(data.get("url"))
    qr,proof=art.verified_proof(base,qr,url)
    cfg=dict(version=1,template_id=key,name=name,category=data["category"],design_id=design,
             revision=revision+1,base_path=folder+"/base.png",config_path=folder+"/config.json",
             preview_path=folder+"/preview.png",base_sha256=hashlib.sha256(base).hexdigest(),
             original_width=width,original_height=height,output_width=width,output_height=height,
             coordinates="normalized TL TR BR BL, rotation and scale baked into corners",
             qr=qr,url=url)
    # Provenance only. The link never grants access to a source or updates another product.
    ref=data["qr"].get("stand")
    if ref is not None:
        check(cfg["category"]=="keychain" and design and isinstance(ref,dict)
              and type(ref.get("revision")) is int,"PRINT_DESIGN")
        stand=template(q,identifier(ref.get("template_id")))
        check(stand["category"]=="qr-code" and stand["design_id"]==design and
              stand["revision"]==ref["revision"],"STALE_REVISION",409)
        cfg.update(stand_id=stand["template_id"],stand_revision=stand["revision"])
    return cfg,base,proof


def lookup_line(q, receipt, index):
    row=q.one(f"SELECT {FIELDS} FROM {RECEIPTS} WHERE r.receipt=?",identifier(receipt))
    check(row and row["physical"], "PRINT_ORDER")
    items=json.loads(row["quote_json"])["items"]
    check(type(index) is int and 0<=index<len(items),"PRINT_ORDER")
    item=items[index]
    check(item.get("product_category") in ("stands","keys") and item.get("design_id"),"PRINT_ORDER")
    return row["code"], item


def links(q, data, tpl):
    mode=text(data,"mode",12)
    receipt=text(data,"receipt",32)
    index=data.get("line_no",-1)
    count=data.get("count")
    entries=[]
    if mode=="new":
        check(data.get("plan") in ("individual","business") and type(data.get("years")) is int
              and data["years"] in (1,3) and type(count) is int and 1<=count<=1000,"PRINT_QUANTITY")
    elif mode=="shop":
        code,item=lookup_line(q,receipt,index)
        check(code and item["design_id"]==tpl["design_id"] and
              tpl["category"]==("keychain" if item["product_category"]=="keys" else "qr-code"),"PRINT_ORDER")
        count=item["count"]
        entries=[display(code)]
    else:
        check(mode in ("links","inventory") and isinstance(data.get("links"),list)
              and 1<=len(data["links"])<=1000,"PRINT_QUANTITY")
        entries=data["links"]
        count=len(entries)
    result=[]
    seen=set()
    for raw in entries:
        raw=text({"item":raw},"item",1024)
        code=code_of(raw)
        url=DOMAIN+display(code) if code else art.website(raw)
        target=urlsplit(url)
        if target.hostname=="vcard.kallah.in":
            candidate=code_of(target.path.strip("/"))
            if candidate:
                check(target.netloc.lower()=="vcard.kallah.in","PRINT_URL")
                code=candidate
        was_stock=False
        if code:
            card=q.one("SELECT state,channel FROM vc_cards WHERE code=?",code)
            check(card and card["state"]!="void","VISITING_ID")
            was_stock=card["state"]=="stock"
            if mode=="inventory":
                check(card["channel"]=="stand" and card["state"]=="stock","NOT_IN_STOCK",409)
            label=display(code)
        else:
            check(mode=="links","VISITING_ID")
            label="url-"+hashlib.sha256(url.encode()).hexdigest()[:20]
        check(label not in seen,"PRINT_DUPLICATE")
        seen.add(label)
        result.append([label,code or None,url,was_stock])
    return dict(mode=mode,count=count,entries=result,plan=data["plan"] if mode=="new" else None,
                years=data["years"] if mode=="new" else None,receipt=receipt if mode=="shop" else "",
                line_no=index if mode=="shop" else -1)


def batch_request(q, data):
    tpl=template(q,data.get("template_id"))
    check(tpl["revision"]==data.get("revision"),"STALE_REVISION",409)
    job=links(q,data,tpl)
    cost,paid=money(data,"print_cost"),money(data,"print_paid")
    check(paid<=cost,"PRINT_MONEY")
    return dict(job,template_id=tpl["template_id"],revision=tpl["revision"],name=tpl["name"],
                design_id=tpl["design_id"],category=tpl["category"],config_path=tpl["config_path"],
                print_cost=cost,print_paid=paid,printer=text(data,"printer",100),
                job_ref=text(data,"job_ref",90))


def batch(q, key, lock=False):
    row=q.one("SELECT * FROM vc_print_batches WHERE batch_id=?",identifier(key),lock=lock)
    check(row,"PRINT_BATCH",404)
    return row


def sale_request(q,data,lock=False):
    job=batch(q,data.get("batch_id"),lock)
    seqs=data.get("seqs")
    check(isinstance(seqs,list) and 1<=len(seqs)<=1000 and all(type(i) is int for i in seqs)
          and len(set(seqs))==len(seqs),"PRINT_QUANTITY")
    rows=q.all("SELECT seq,code,state,sale_id,link_id,was_stock FROM vc_print_items WHERE batch_id=? ORDER BY seq",job["batch_id"])
    wanted=set(seqs)
    items=[r for r in rows if r["seq"] in wanted]
    check(len(items)==len(wanted) and all(i["state"]=="ready" and not i["sale_id"] for i in items),
          "PRINT_UNAVAILABLE",409)
    channel=text(data,"channel",16)
    check(channel in CHANNELS and (channel=="shop")==bool(job["receipt"]),"PRINT_CHANNEL")
    ref=text(data,"order_ref",90)
    check(re.fullmatch(r"[A-Za-z0-9_./:-]{1,90}",ref),"ORDER_REFERENCE")
    quantity=len(items)
    gross=money(data,"gross")
    if channel=="shop":
        code,line=lookup_line(q,job["receipt"],job["line_no"])
        check(items[0]["code"]==code and line["design_id"]==job["design_id"],"PRINT_ORDER")
        ref=job["receipt"]+"-"+str(job["line_no"])
        quantity,gross=line["count"],line["amount"]
    line_ref=channel+"-"+ref.upper()
    check(not q.one("SELECT sale_id FROM vc_print_sales WHERE line_ref=?",line_ref),"DUPLICATE_SALE",409)
    changes=[]
    for item in sorted(items,key=lambda i:i["link_id"]):
        if not item["code"]:
            continue
        row=q.one("SELECT channel,state,owner_id,key_mac,sale_ref FROM vc_cards WHERE code=?",item["code"],lock=lock)
        check(row and row["state"]!="void","VISITING_ID")
        if row["state"]=="claimed":
            check(not item["was_stock"],"NOT_IN_STOCK",409)
            continue
        check(row["channel"]=="stand" and row["state"]=="stock" and row["key_mac"]
              and not row["owner_id"] and not row["sale_ref"],"NOT_IN_STOCK",409)
        changes.append(item["code"])
    received=money(data,"received")
    check(received<=gross,"PRINT_MONEY")
    fields={k:text(data,k,n) for k,n in (("buyer",100),("mobile",20),("address",500),("dealer",100),
                                        ("platform",70),("notes",500))}
    check(not fields["mobile"] or re.fullmatch(r"[0-9+ ()-]{7,20}",fields["mobile"]),"MOBILE")
    check(channel!="dealer" or fields["dealer"],"PRINT_DEALER")
    check(channel!="other" or fields["platform"],"PRINT_CHANNEL")
    return dict(batch_id=job["batch_id"],seqs=sorted(seqs),channel=channel,order_ref=ref,line_ref=line_ref,
                quantity=quantity,gross=gross,received=received,fees=money(data,"fees"),
                delivery=money(data,"delivery"),stock=changes,**fields)


def payment_request(q,data,lock=False):
    job=batch(q,data.get("batch_id"),lock)
    sale_id=data.get("sale_id")
    if sale_id is not None:
        row=q.one("SELECT gross,received,order_ref FROM vc_print_sales WHERE sale_id=? AND batch_id=?",
                  identifier(sale_id),job["batch_id"],lock=lock)
        check(row,"PRINT_UNAVAILABLE",409)
        total,paid,ref=row["gross"],row["received"],row["order_ref"]
    else:
        total,paid,ref=job["print_cost"],job["print_paid"],job["name"]
    amount=money(data,"amount")
    check(money(data,"previous")==paid,"STALE_REVISION",409)
    check(0<amount<=total-paid,"PRINT_MONEY")
    return dict(batch_id=job["batch_id"],sale_id=sale_id,order_ref=ref,amount=amount,
                previous=paid,note=text(data,"note",160))


def apply_payment(store,q,key,p,approval,now):
    check(payment_request(q,p,True)==p,"STALE_REVISION",409)
    q.execute("""INSERT INTO vc_print_payments(payment_id,batch_id,sale_id,amount,created,note_box,change_id)
                 VALUES(?,?,?,?,?,?,?)""",key,p["batch_id"],p["sale_id"],p["amount"],now,private(store,p["note"]),approval)
    if p["sale_id"]:
        q.execute("UPDATE vc_print_sales SET received=received+? WHERE sale_id=?",p["amount"],p["sale_id"])
    else:
        q.execute("UPDATE vc_print_batches SET print_paid=print_paid+? WHERE batch_id=?",p["amount"],p["batch_id"])


def payments(store,q,job,sale_id=None):
    condition="sale_id=?" if sale_id else "batch_id=? AND sale_id IS NULL"
    rows=q.all("SELECT amount,created,note_box FROM vc_print_payments WHERE "+condition+" ORDER BY created",sale_id or job)
    for row in rows:
        row["note"]=unpack(store,row.pop("note_box"))
    return rows


def discard_upload(folder):
    for name in ("base.png","preview.png","config.json"):
        (folder/name).unlink(missing_ok=True)
    try:
        folder.rmdir()
    except OSError:
        pass


def cleanup(store,q):
    for row in q.all("SELECT ticket FROM vc_print_pending WHERE deadline<? LIMIT 10",store.now()):
        ticket=identifier(row["ticket"])
        if q.execute("DELETE FROM vc_print_pending WHERE ticket=? AND deadline<?",ticket,store.now()):
            discard_upload(asset("pending/"+ticket))


def prepare(store, body):
    kind=body["resource"]
    key=identifier(body.get("target_id"))
    data=body.get("changes")
    rev=body.get("expected_revision")
    check(isinstance(data,dict) and type(rev) is int and rev>=0 and
          body.get("operation")==("update" if rev else "create"))
    ticket=secrets.token_hex(16)
    with store.transaction() as q:
        cleanup(store,q)
        table,field=TABLES[kind]
        old=q.one(f"SELECT * FROM {table} WHERE {field}=?",key)
        check((not old and rev==0) or (kind==TEMPLATE and old and not old["archived"]
              and old["revision"]==rev),"STALE_REVISION",409)
        if kind==TEMPLATE:
            if data.get("delete") is True:
                check(old and set(data)=={"delete"})
                payload=dict(delete=True)
                reason="Archive template · "+old["name"]
            else:
                category=text(data,"category",12)
                check(category in ("qr-code","keychain"),"PRINT_CATEGORY")
                folder=f"templates/{category}/{key}/r{rev+1}"
                payload,base,proof=configuration(q,key,rev,data,folder,old)
                pending=asset("pending/"+ticket)
                try:
                    write(pending/"base.png",base)
                    write(pending/"preview.png",proof)
                    write(pending/"config.json",dump(payload).encode())
                except BaseException:
                    discard_upload(pending)
                    raise
                reason="Save "+category+" #"+payload["design_id"]+" · "+payload["name"]
        elif kind==BATCH:
            payload=batch_request(q,data)
            reason=f'{payload["count"]} × {payload["name"]} · {payload["mode"]}'
        elif kind==PAYMENT:
            payload=payment_request(q,data)
            reason=("Customer receipt" if payload["sale_id"] else "Printer payment")+f' · INR {payload["amount"]/100:.2f}'
        else:
            payload=sale_request(q,data)
            reason=f'{payload["channel"]} · {payload["order_ref"]} · {payload["quantity"]} units'
        # Only business totals, scope and a signed digest go to Platform Admin.
        summary={k:payload[k] for k in ("name","category","design_id","delete","base_sha256","mode","count",
            "plan","years","template_id","revision","receipt","line_no","print_cost","print_paid",
            "batch_id","channel","order_ref","quantity","gross","received","fees","delivery","sale_id","previous","amount") if k in payload}
        if kind==SALE:
            summary["stock_to_release"]=len(payload["stock"])
        summary.update(ticket=ticket,sha256=hashlib.sha256(dump(payload).encode()).hexdigest())
        q.execute("INSERT INTO vc_print_pending(ticket,deadline,request_box) VALUES(?,?,?)",
                  ticket,store.now()+600,private(store,payload))
        return dict(resource=kind,operation=body["operation"],target_id=key,expected_revision=rev,
                    before={"revision":rev},changes=summary,reason=reason)


def save_template(q,key,rev,p,ticket,approval,now):
    current=None
    if rev:
        current=template(q,key,True)
        check(current["revision"]==rev,"STALE_REVISION",409)
    if p.get("delete"):
        q.execute("UPDATE vc_print_templates SET archived=1,revision=?,change_id=?,updated=? WHERE template_id=?",
                  rev+1,approval,now,key)
        return
    check(design_identity(q,p,current,True)==(p["design_id"],p["name"]),"STALE_REVISION",409)
    if p.get("stand_id"):
        stand=template(q,p["stand_id"],True)
        check(stand["revision"]==p["stand_revision"],"STALE_REVISION",409)
    folder=asset(p["base_path"]).parent
    pending=asset("pending/"+ticket)
    check(hashlib.sha256((pending/"base.png").read_bytes()).hexdigest()==p["base_sha256"] and
          json.loads((pending/"config.json").read_bytes())==p,"PRINT_CHANGED",409)
    folder.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    args=(p["category"],p["name"],p["design_id"],p["base_path"],p["config_path"],p["preview_path"],
          rev+1,now,approval,key)
    if rev:
        q.execute("""UPDATE vc_print_templates SET category=?,name=?,design_id=?,base_path=?,config_path=?,
                  preview_path=?,revision=?,updated=?,change_id=? WHERE template_id=?""",*args)
    else:
        q.execute("""INSERT INTO vc_print_templates(category,name,design_id,base_path,config_path,preview_path,
                  revision,updated,change_id,template_id,archived) VALUES(?,?,?,?,?,?,?,?,?,?,0)""",*args)
    check(not folder.exists(),"PRINT_CHANGED",409)
    pending.rename(folder)


@contextmanager
def new_keys(path):
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    try:
        with os.fdopen(fd,"w",encoding="utf-8",newline="") as file:
            yield file
            file.flush()
            os.fsync(file.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def reserve(q,store,key,p):
    # Same file contract and verification keys as vCard.stock, in the job transaction.
    name="print-"+key
    rows=[]
    path=manager.HOME/(name+".csv")
    check(not q.one("SELECT code FROM vc_cards WHERE batch=?",name,lock=True),"PRINT_CHANGED",409)
    with new_keys(path) as f:
        out=csv.writer(f)
        out.writerow(["batch","plan","years","visiting_id","dev_scan_url","private_activation_key"])
        for _ in range(p["count"]):
            code=token(6)
            while q.one("SELECT code FROM vc_cards WHERE code=?",code):
                code=token(6)
            activation=token(16)
            q.execute("""INSERT INTO vc_cards(code,channel,plan,years,batch,key_mac,state,created)
                         VALUES(?,'stand',?,?,?,?,'stock',?)""",code,p["plan"],p["years"],name,
                      store.mac("stand:"+code,activation),store.now())
            label=display(code)
            url=DOMAIN+label
            rows.append([label,code,url,True])
            out.writerow([name,p["plan"],p["years"],label,url,
                          "-".join(activation[i:i+4] for i in range(0,16,4))])
    return rows


def save_batch(store,q,key,p,approval,now):
    tpl=template(q,p["template_id"],True)
    check(tpl["revision"]==p["revision"],"STALE_REVISION",409)
    q.execute("""INSERT INTO vc_print_batches(batch_id,template_id,revision,config_path,name,category,design_id,
              mode,quantity,receipt,line_no,created,print_cost,print_paid,job_mac,job_box,change_id)
              VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",key,tpl["template_id"],tpl["revision"],tpl["config_path"],
              tpl["name"],tpl["category"],tpl["design_id"],p["mode"],p["count"],p["receipt"],p["line_no"],now,
              p["print_cost"],p["print_paid"],store.mac("print-job",p["job_ref"].casefold()),
              private(store,{k:p[k] for k in ("printer","job_ref")}),approval)
    entries=reserve(q,store,key,p) if p["mode"]=="new" else p["entries"]
    for n,(label,code,url,was_stock) in enumerate(entries,1):
        if code and p["mode"]!="new":
            state=q.one("SELECT state FROM vc_cards WHERE code=?",code,lock=True)
            check(state and state["state"]!="void" and
                  (not was_stock or state["state"]=="stock"),"NOT_IN_STOCK",409)
        path=f"generated/{key}/{label}.png"
        q.execute("""INSERT INTO vc_print_items(batch_id,seq,link_id,code,was_stock,url_box,output_path,state,issue)
                     VALUES(?,?,?,?,?,?,?,'queued','')""",key,n,label,code,int(was_stock),private(store,url),path)


def sell(store,q,key,p,approval,now):
    verified=sale_request(q,p,True)
    check(p==verified,"STALE_REVISION",409)
    q.execute("""INSERT INTO vc_print_sales(sale_id,batch_id,channel,order_ref,line_ref,quantity,gross,
              received,fees,delivery,sale_box,created,change_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
              key,p["batch_id"],p["channel"],p["order_ref"],p["line_ref"],p["quantity"],
              p["gross"],p["received"],p["fees"],p["delivery"],
              private(store,{k:p[k] for k in ("buyer","mobile","address","dealer","platform","notes")}),now,approval)
    for seq in p["seqs"]:
        check(q.execute("""UPDATE vc_print_items SET sale_id=? WHERE batch_id=? AND seq=? AND state='ready'
                        AND sale_id IS NULL""",key,p["batch_id"],seq)==1,"PRINT_UNAVAILABLE",409)
    for code in p["stock"]:
        check(q.execute("""UPDATE vc_cards SET state='sold',sale_ref=? WHERE code=? AND channel='stand'
                      AND state='stock' AND owner_id IS NULL AND sale_ref IS NULL""",
                      "PRINT-"+key+"-"+code,code)==1,"NOT_IN_STOCK",409)


def execute(store,change,approval):
    kind,key,rev=change["resource"],identifier(change["target_id"]),change["expected_revision"]
    table,field=TABLES[kind]
    ticket=identifier(change["changes"]["ticket"])
    with store.transaction() as q:
        if kind==TEMPLATE and q.mysql:
            # Serialize even the first insert, when the registry is empty. Each
            # Store transaction closes its connection after commit or rollback,
            # releasing this database-specific lock. SQLite uses BEGIN IMMEDIATE.
            guard=q.one("SELECT GET_LOCK(CONCAT(DATABASE(),'.vc_print_templates'),5) AS acquired")
            check(guard["acquired"]==1,"STALE_REVISION",409)
        prior=q.one(f"SELECT {field} FROM {table} WHERE change_id=?",approval,lock=True)
        if prior:
            check(prior[field]==key,"PRINT_CHANGED",409)
            return dict(target_id=key,revision=rev+1)
        pending=q.one("SELECT * FROM vc_print_pending WHERE ticket=?",ticket,lock=True)
        check(pending and pending["deadline"]>=store.now(),"PRINT_CHANGED",409)
        p=unpack(store,pending["request_box"])
        check(hashlib.sha256(dump(p).encode()).hexdigest()==change["changes"]["sha256"],"PRINT_CHANGED",409)
        if kind==TEMPLATE:
            save_template(q,key,rev,p,ticket,approval,store.now())
        elif kind==BATCH:
            save_batch(store,q,key,p,approval,store.now())
        elif kind==PAYMENT:
            apply_payment(store,q,key,p,approval,store.now())
        else:
            sell(store,q,key,p,approval,store.now())
        q.execute("DELETE FROM vc_print_pending WHERE ticket=?",ticket)
        return dict(target_id=key,revision=rev+1)


def advance(store,key):
    """Bound each request. A browser can resume a committed job after disconnect."""
    with store.transaction() as q:
        job=batch(q,key)
    cfg=json.loads(asset(job["config_path"]).read_bytes())
    data=asset(cfg["base_path"]).read_bytes()
    check(cfg["template_id"]==job["template_id"] and cfg["revision"]==job["revision"]
          and hashlib.sha256(data).hexdigest()==cfg["base_sha256"],"PRINT_CHANGED",409)
    deadline=time.monotonic()+5
    while True:
        with store.transaction() as q:
            row=q.one("""SELECT * FROM vc_print_items WHERE batch_id=? AND state='queued'
                         ORDER BY seq LIMIT 1""",key,lock=True)
            if not row:
                break
            try:
                url=unpack(store,row["url_box"])
                output=art.render(data,cfg["qr"],url)
                write(asset(row["output_path"]),output)
                issue=""
            except Denied as err:
                issue=err.code
            q.execute("UPDATE vc_print_items SET state=?,issue=? WHERE batch_id=? AND seq=?",
                      "failed" if issue else "ready",issue,key,row["seq"])
        if time.monotonic()>=deadline:
            break
    with store.transaction() as q:
        counts={x["state"]:x["n"] for x in q.all(
            "SELECT state,COUNT(*) n FROM vc_print_items WHERE batch_id=? GROUP BY state",key)}
    return dict(counts=counts)


def upload_part(store,action,data):
    # Session-bound tickets reside only in the private DEV store. No URL or file name from the browser.
    owner=store.mac("print-upload",data["session"])
    with store.transaction() as q:
        if action=="chunk":
            block=data.get("block")
            check(isinstance(block,str) and 0<len(block)<=1600000 and block.isascii(),"PRINT_PNG")
            try:
                base64.b64decode(block,validate=True)
            except (ValueError,binascii.Error):
                raise Denied("PRINT_PNG") from None
            cleanup(store,q)
            ticket=secrets.token_hex(16)
            q.execute("INSERT INTO vc_print_pending(ticket,deadline,request_box) VALUES(?,?,?)",
                      ticket,store.now()+600,private(store,dict(owner=owner,block=block)))
            return dict(ticket=ticket)
        keys=data.get("chunks")
        check(isinstance(keys,list) and 1<=len(keys)<=18 and len({identifier(k) for k in keys})==len(keys),"PRINT_PNG")
        blocks=[]
        for ticket in keys:
            row=q.one("SELECT request_box FROM vc_print_pending WHERE ticket=? AND deadline>=?",ticket,store.now())
            check(row,"PRINT_CHANGED",409)
            entry=unpack(store,row["request_box"])
            check(entry.get("owner")==owner,"PRINT_CHANGED",409)
            blocks.append(entry["block"])
        return "".join(blocks)


def view(store,action,args):
    if action in ("chunk","assemble"):
        return upload_part(store,action,args)
    key=args.get("id")
    if action=="symbol":
        return dict(matrix=art.symbol(args.get("url")))
    if action=="advance":
        return advance(store,identifier(key))
    with store.transaction() as q:
        if action=="templates":
            pack=originals()
            proofs=preview_index()
            shades=frost_index()
            for key,original in pack.items():
                style=shades.get(key)
                if style and style["sha256"]==original["sha256"]:
                    original["style"]=style
                record=proofs.get(original["sha256"])
                if record:
                    # A saved design can reuse this proof only for that exact base PNG.
                    original["preview_base"]=record["base"]
            return dict(next_design_id=next_design(q),
                        templates=q.all("""SELECT template_id,category,name,design_id,revision,updated,
                        base_path,config_path,preview_path FROM vc_print_templates
                        WHERE archived=0 ORDER BY updated DESC,revision DESC,template_id"""),
                        designs=[dict(id=x,name=y["name"],original=pack.get(x),keychain=pack.get("k"+x))
                                 for x,y in sorted(DESIGNS.items())])
        if action=="config":
            row=template(q,key)
            return json.loads(asset(row["config_path"]).read_bytes())
        if action=="batch":
            job=batch(q,key)
            job.pop("job_mac")
            job.update(unpack(store,job.pop("job_box")))
            items=q.all("""SELECT i.seq,i.link_id,i.was_stock,i.output_path,i.state,i.issue,i.sale_id,i.url_box,
                        c.state AS inventory FROM vc_print_items i LEFT JOIN vc_cards c ON i.code=c.code
                        WHERE i.batch_id=? ORDER BY i.seq""",key)
            for item in items:
                item["url"]=unpack(store,item.pop("url_box"))
                if item["state"]=="ready":
                    item["size"]=asset(item["output_path"]).stat().st_size
            if job["receipt"]:
                _,line=lookup_line(q,job["receipt"],job["line_no"])
                job["line_amount"]=line["amount"]
            job["payments"]=payments(store,q,key)
            return dict(job=job,items=items)
        if action=="sale":
            row=q.one("SELECT * FROM vc_print_sales WHERE sale_id=?",identifier(key))
            check(row,"NOT_FOUND",404)
            row.update(unpack(store,row.pop("sale_box")))
            row["payments"]=payments(store,q,row["batch_id"],key)
            row["links"]=[r["link_id"] for r in q.all(
                "SELECT link_id FROM vc_print_items WHERE sale_id=? ORDER BY seq",key)]
            return row
        check(action=="history","NOT_FOUND",404)
        page=str(args.get("page",0))
        check(re.fullmatch("[0-9]{1,6}",page))
        offset=int(page)*30
        search=text(args,"search",90)
        term=search.replace("!","!!").replace("%","!%").replace("_","!_")
        like="%"+term+"%"
        channel=text(args,"channel",16)
        check(not channel or channel in CHANNELS)
        where=""" WHERE (b.name LIKE ? ESCAPE '!' OR b.receipt LIKE ? ESCAPE '!' OR b.batch_id LIKE ? ESCAPE '!'
                 OR b.job_mac=? OR EXISTS(SELECT 1 FROM vc_print_items i WHERE i.batch_id=b.batch_id AND i.link_id LIKE ? ESCAPE '!')
                 OR EXISTS(SELECT 1 FROM vc_print_sales s WHERE s.batch_id=b.batch_id AND s.order_ref LIKE ? ESCAPE '!'))"""
        jobs=q.all("""SELECT b.*,(SELECT COUNT(*) FROM vc_print_items i WHERE i.batch_id=b.batch_id AND i.state='ready') ready,
            (SELECT COUNT(*) FROM vc_print_items i WHERE i.batch_id=b.batch_id) files
            FROM vc_print_batches b"""+where+" ORDER BY b.created DESC,b.batch_id DESC LIMIT 31 OFFSET ?",
            like,like,like,store.mac("print-job",search.casefold()),like,like,offset)
        for row in jobs:
            row.pop("job_mac")
            row.update(unpack(store,row.pop("job_box")))
        where=""" WHERE (s.order_ref LIKE ? ESCAPE '!' OR b.name LIKE ? ESCAPE '!' OR s.batch_id LIKE ? ESCAPE '!'
             OR EXISTS(SELECT 1 FROM vc_print_items i WHERE i.sale_id=s.sale_id AND i.link_id LIKE ? ESCAPE '!'))"""
        params=[like]*4
        if channel:
            where+=" AND s.channel=?"
            params.append(channel)
        sales=q.all("""SELECT s.*,b.name,b.design_id FROM vc_print_sales s JOIN vc_print_batches b
                     ON b.batch_id=s.batch_id"""+where+" ORDER BY s.created DESC,s.sale_id DESC LIMIT 31 OFFSET ?",
                    *params,offset)
        for row in sales:
            row["dealer"]=unpack(store,row.pop("sale_box"))["dealer"]
        totals=q.one("""SELECT SUM(gross) gross,SUM(received) received,SUM(fees+delivery) expenses,
                        SUM(quantity) units FROM vc_print_sales""")
        totals.update(q.one("SELECT SUM(print_cost) print_cost,SUM(print_paid) print_paid FROM vc_print_batches"))
        return dict(jobs=jobs[:30],sales=sales[:30],more=max(len(jobs),len(sales))>30,totals=totals)


class ZipSink:
    """Unseekable writer for ZipFile. Keep at most one chunk and the directory in memory."""
    def __init__(self):
        self.buffer=bytearray()

    def write(self, data):
        self.buffer.extend(data)
        return len(data)

    def flush(self):
        pass

    def drain(self):
        chunk=bytes(self.buffer)
        self.buffer.clear()
        return chunk


def zip_chunks(files):
    sink=ZipSink()
    with ZipFile(sink,"w",compression=ZIP_STORED,allowZip64=True) as pack:
        for path in files:
            with path.open("rb") as original, pack.open(path.name,"w") as entry:
                while chunk:=original.read(256*1024):
                    entry.write(chunk)
                    yield sink.drain()
    yield sink.drain()


def download(store,which,key,seq):
    if which in ("original","quick"):
        check(seq in (0,1) and isinstance(key,str) and key in DESIGNS,"PRINT_DESIGN")
        category=("qr-code","keychain")[seq]
        pack=originals()
        meta=(pack.get("k"+key) if seq else None) or pack.get(key)
        check(meta,"PRINT_UNAVAILABLE",404)
        if which=="quick":
            sha=meta["sha256"]
            proof=preview_index().get(sha)
            if proof:
                try:
                    data=(manager.HOME/"print-previews-v1"/(sha+".png")).read_bytes()
                except OSError:
                    data=None
                if data and hashlib.sha256(data).hexdigest()==proof["digest"]:
                    return data,"quick-"+key+".png"
        # A stale or incomplete preview pack must never prevent editing.
        return shop_png(key,category,meta["sha256"]),category+"-"+key+".png"
    with store.transaction() as q:
        if which in ("base","preview","thumbnail"):
            tpl=template(q,key)
            data=asset(tpl["base_path" if which=="base" else "preview_path"]).read_bytes()
            return (art.thumb(data) if which=="thumbnail" else data),which+".png"
        batch(q,key)
        if which=="zip":
            rows=q.all("SELECT output_path,state FROM vc_print_items WHERE batch_id=? ORDER BY seq",key)
            check(rows and all(row["state"]=="ready" for row in rows),"PRINT_UNAVAILABLE",409)
            files=[asset(row["output_path"]) for row in rows]
            check(all(path.is_file() for path in files),"PRINT_UNAVAILABLE",409)
            return zip_chunks(files),key+".zip"
        check(which in ("output","small"),"NOT_FOUND",404)
        row=q.one("SELECT output_path FROM vc_print_items WHERE batch_id=? AND seq=? AND state='ready'",key,seq)
        check(row,"PRINT_UNAVAILABLE",409)
        path=asset(row["output_path"])
        data=path.read_bytes()
        return (art.thumb(data) if which=="small" else data),path.name

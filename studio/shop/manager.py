"""Shop operations called only from the authenticated DEV Platform Admin API."""
from hashlib import sha256
import csv
import hmac
import json
import os
import re
import stat
from urllib.parse import urlsplit, parse_qs
from cryptography.fernet import InvalidToken
from . import DESIGNS, COLLECTIONS, CATALOG, RECEIPTS, FIELDS, ShopStore, as_order, inventory
from .. import HOME, settings, mysql_connect
from ..model import ALPHABET, code_of, display, Denied, check, dump, photo, text

PRODUCT = "vcard-products"
SHIPMENT = "vcard-dispatch"
NEXT = {"new": ("packed", "dispatched"), "packed": ("dispatched",),
        "dispatched": ("dispatched", "delivered"), "delivered": ()}
SKU = r"[a-z][a-z0-9-]{1,39}"
OID = r"[0-9a-f]{32}"


def connect():
    cfg = settings()
    return ShopStore(lambda: mysql_connect(cfg), cfg, None)


# Admin-only projection. A legacy order can use a verified purchase with the
# same owner, never an editable profile field, a sample number or a pending OTP.
ADMIN_FIELDS = FIELDS + ",r.owner_id,a.phone_lookup,b.mobile_box"
ADMIN_ROWS = RECEIPTS + """ JOIN vc_accounts a ON a.owner_id=r.owner_id
    LEFT JOIN vc_order_contacts b ON b.owner_id=r.owner_id"""


def buyer(store, q, row):
    owner = row["owner_id"]
    try:
        if row["mobile_box"]:
            number = store.buyer_box(owner).decrypt(row["mobile_box"].encode()).decode()
        else:
            prior = q.one("""SELECT delivery_box FROM vc_shop_orders WHERE owner_id=?
                             ORDER BY approved DESC LIMIT 1""", owner)
            if not prior:
                return None
            raw = store.delivery_box().decrypt(prior["delivery_box"].encode())
            number = json.loads(raw)["mobile"]
        if (isinstance(number, str) and re.fullmatch(r"[6-9][0-9]{9}", number)
                and store.mac("owner", number) == row["phone_lookup"]):
            return number
    except (InvalidToken, ValueError, KeyError, TypeError):
        pass
    return None


def listing(store, q, args):
    status = text(args, "status", 16) or "all"
    term = text(args, "search", 64)
    page = str(args.get("page", "0"))
    check(page.isascii() and page.isdigit() and len(page) <= 6)
    check(status in (*NEXT, "digital", "all"))
    state = "CASE WHEN r.physical IS NULL THEN 'digital' ELSE COALESCE(d.state,'new') END"
    where, params = [], []
    # A number identifies one verified owner. Never use a partial phone, a
    # display contact or a match on someone else's numeric tracking reference.
    number = re.sub(r"[ ()-]", "", term)
    match = re.fullmatch(r"(?:(?:[+]?91|0091)|0)?([6-9][0-9]{9})", number)
    if match:
        where.append("a.phone_lookup=?")
        params.append(store.mac("owner", match[1]))
    elif term:
        check(re.fullmatch(r"[a-zA-Z0-9# ./_-]+", term))
        term = term.lstrip("#").replace("_", "!_").upper()
        check(term)
        where.append("""(UPPER(r.receipt) LIKE ? ESCAPE '!' OR UPPER(r.code) LIKE ? ESCAPE '!'
                         OR UPPER(d.tracking) LIKE ? ESCAPE '!')""")
        params += [term+"%", term.replace("-", "")+"%", term+"%"]
    source = ADMIN_ROWS + (" WHERE " + " AND ".join(where) if where else "")
    counts = {r["stage"]: r["n"] for r in q.all(
        f"SELECT {state} AS stage,COUNT(*) AS n FROM {source} GROUP BY {state}", *params)}
    sql = f"SELECT {ADMIN_FIELDS} FROM {source}"
    if status != "all":
        sql += (" AND " if where else " WHERE ") + state + "=?"
        params.append(status)
    rows = q.all(sql + " ORDER BY r.approved DESC,r.receipt DESC LIMIT 21 OFFSET ?", *params, int(page)*20)
    orders = []
    for row in rows[:20]:
        number = buyer(store, q, row)
        orders.append(dict(as_order(row), mobile_last4=number[-4:] if number else None))
    return dict(orders=orders, more=len(rows)>20, counts=counts)


# Only authenticated Platform Admin calls reach these functions. Printable keys
# stay in the operator's private batch file. No inventory list reads those files.
STAND = "vcard-stand-sale"
STAND_STATES = ("stock", "sold", "claimed", "void")
STAND_COLUMNS = "code,plan,years,batch,state,first_publish,expires,created"


def visiting_id(raw):
    code = code_of(raw.strip().replace(" ", "")) if isinstance(raw, str) else ""
    check(code, "VISITING_ID")
    return code


def stand_list(q, args):
    check(set(args) <= {"page", "status", "search", "plan"})
    status = text(args, "status", 12) or "all"
    plan = text(args, "plan", 12) or "all"
    check(plan in ("all", "business", "individual"))
    page = str(args.get("page", 0))
    check(status in ("all", *STAND_STATES) and re.fullmatch(r"[0-9]{1,6}", page))
    term = text(args, "search", 24).replace(" ", "")
    base, values = " FROM vc_cards WHERE channel='stand'", []
    if plan != "all":
        base += " AND plan=?"
        values.append(plan)
    if term:
        check(term.isascii(), "VISITING_ID")
        term = term.upper()
        check(re.fullmatch(f"[{ALPHABET}]{{1,2}}|[{ALPHABET}]{{3}}-?[{ALPHABET}]{{0,3}}", term),
              "VISITING_ID")
        code = term.replace("-", "")
        base += " AND code=?" if len(code) == 6 else " AND code LIKE ?"
        values.append(code if len(code) == 6 else code + "%")
    counts = {r["state"]:r["total"] for r in q.all(
        "SELECT state,COUNT(*) AS total"+base+" GROUP BY state", *values)}
    if status != "all":
        base += " AND state=?"
        values.append(status)
    rows = q.all("SELECT "+STAND_COLUMNS+base+" ORDER BY created DESC,code LIMIT 21 OFFSET ?",
                 *values, int(page)*20)
    return dict(counts=counts, more=len(rows)>20,
                stands=[dict(r,code=display(r["code"])) for r in rows[:20]])


def stand_row(q, code, lock=False):
    row = q.one("SELECT "+STAND_COLUMNS+",sale_ref,owner_id,key_mac FROM vc_cards "
                "WHERE channel='stand' AND code=?", code, lock=lock)
    check(row, "STAND_MISSING", 404)
    return row


def stand_detail(store, q, row):
    out = {k:row[k] for k in ("plan","years","batch","state","sale_ref","first_publish","expires","created")}
    out.update(code=display(row["code"]), can_reveal=bool(row["state"] in ("stock","sold")
               and not row["owner_id"] and row["key_mac"]))
    if row["state"] == "claimed":
        account = q.one("""SELECT a.owner_id,a.phone_lookup,b.mobile_box
                           FROM vc_accounts a LEFT JOIN vc_order_contacts b ON a.owner_id=b.owner_id
                           WHERE a.owner_id=?""", row["owner_id"])
        check(account, "STAND_MISSING", 404)
        # A profile can show somebody else's name. Use the verified account as
        # identity and label the published display name separately.
        snap = q.one("SELECT snapshot FROM vc_cards WHERE code=?", row["code"])["snapshot"]
        name = json.loads(snap).get("name") if snap else None
        out.update(account_id=account["owner_id"], customer_mobile=buyer(store,q,account),
                   profile_name=name if isinstance(name,str) else None)
    return out


def stand_key(store, row):
    code, batch = row["code"], row["batch"]
    check(row["state"] in ("stock","sold") and not row["owner_id"] and row["key_mac"],
          "KEY_RETIRED",409)
    check(isinstance(batch,str) and re.fullmatch(r"[A-Za-z0-9_-]{1,40}",batch),"KEY_OFFLINE",409)
    path = HOME / (batch + ".csv")
    try:
        # The filename is derived only from the stored batch, never the request.
        check(stat.S_ISREG(path.lstat().st_mode), "KEY_OFFLINE", 409)
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        with os.fdopen(os.open(path, flags), "r",
                       encoding="utf-8-sig", newline="") as stream:
            check(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "KEY_OFFLINE", 409)
            for record in csv.DictReader(stream, strict=True):
                if (record.get("batch") != batch or code_of(record.get("visiting_id")) != code
                        or record.get("plan") != row["plan"] or record.get("years") != str(row["years"])):
                    continue
                key = (record.get("private_activation_key") or "").replace("-", "").strip().upper()
                if (re.fullmatch(f"[{ALPHABET}]{{16}}",key)
                        and hmac.compare_digest(row["key_mac"],store.mac("stand:"+code,key))):
                    return dict(code=display(code), activation_key="-".join(key[i:i+4] for i in range(0,16,4)))
    except (OSError, UnicodeError, csv.Error):
        pass
    raise Denied("KEY_OFFLINE",409)


def sale_request(store, body):
    check(set(body) <= {"resource","operation","target_id","changes","expected_revision","idempotency_key"})
    code = visiting_id(body.get("target_id"))
    changes = body.get("changes")
    check(isinstance(changes,dict) and set(changes)=={"sale_ref"}
          and body.get("operation")=="update" and type(body.get("expected_revision")) is int
          and body["expected_revision"]==0)
    ref = text(changes,"sale_ref",90)
    check(re.fullmatch(r"[a-zA-Z0-9_./:-]{3,90}",ref),"ORDER_REFERENCE")
    with store.transaction() as q:
        row = stand_row(q,code)
        check(row["state"]=="stock" and not row["owner_id"] and not row["sale_ref"]
              and row["key_mac"],"NOT_IN_STOCK",409)
        check(not q.one("SELECT code FROM vc_cards WHERE sale_ref=?",ref),"DUPLICATE_SALE",409)
        before = {k:row[k] for k in ("state","batch","plan","years")}
    return dict(resource=STAND, target_id=code, operation="update", expected_revision=0,
                reason="Mark stand "+display(code)+" sold · "+ref, before=before,
                changes=dict(state="sold",sale_ref=ref))


def sell_stand(store, change):
    code = visiting_id(change["target_id"])
    ref = change["changes"]["sale_ref"]
    check(change["changes"].get("state")=="sold" and re.fullmatch(r"[a-zA-Z0-9_./:-]{3,90}",ref),
          "ORDER_REFERENCE")
    result = dict(target_id=code,revision=1)
    with store.transaction() as q:
        row = stand_row(q,code,True)
        # A retry after the store committed must never reset a claimed card.
        if row["sale_ref"]==ref and row["state"] in ("sold","claimed"):
            return result
        check(row["state"]=="stock" and not row["owner_id"] and row["key_mac"]
              and change["before"]=={k:row[k] for k in ("state","batch","plan","years")},
              "NOT_IN_STOCK",409)
        check(not q.one("SELECT code FROM vc_cards WHERE sale_ref=?",ref),"DUPLICATE_SALE",409)
        check(q.execute("""UPDATE vc_cards SET state='sold',sale_ref=? WHERE code=? AND
                           channel='stand' AND state='stock' AND owner_id IS NULL AND sale_ref IS NULL""",
                        ref,code)==1,"NOT_IN_STOCK",409)
    return result


def read(store, view, args):
    if view == "stand-key":
        store.throttle("admin-stand-reveal", 12, 300)
    with store.transaction() as q:
        if view == "stands":
            return stand_list(q,args)
        if view in ("stand-detail","stand-key"):
            check(set(args)=={"code"})
            row = stand_row(q,visiting_id(args["code"]),view=="stand-key")
            return stand_key(store,row) if view=="stand-key" else stand_detail(store,q,row)
        if view == "products":
            return dict(items=inventory(q, True), categories=CATALOG["categories"],
                        designs=[{"id":d["id"],"name":d["name"]} for d in DESIGNS.values()])
        if view == "orders":
            return listing(store, q, args)
        rid = text(args, "receipt", 32)
        check(view == "detail" and re.fullmatch(OID, rid))
        row = q.one(f"SELECT {ADMIN_FIELDS} FROM {ADMIN_ROWS} WHERE r.receipt=?", rid)
        check(row, "NOT_FOUND", 404)
        result = dict(as_order(row), revision=row["revision"] or 0, customer_mobile=buyer(store, q, row))
        if row["physical"]:
            box = q.one("SELECT delivery_box FROM vc_shop_orders WHERE receipt=?", rid)
            try:
                data = json.loads(store.delivery_box().decrypt(box["delivery_box"].encode()))
                result["address"] = {k: data[k] for k in ("name", "mobile", "street", "city", "state", "pin")}
            except (InvalidToken, KeyError, ValueError):
                raise Denied("ADDRESS_UNAVAILABLE", 503) from None
        return result


def current(q, kind, key, lock=False):
    if kind == PRODUCT:
        check(re.fullmatch(SKU, key) and key not in ("cover","all","constructor","prototype"))
        row = q.one("SELECT * FROM vc_shop_products WHERE sku=?", key, lock=lock)
        if row:
            return json.loads(row["record_json"]), row["revision"], row["change_id"]
        seed = next((p for p in CATALOG["items"] if p["id"] == key), None)
        return (dict(seed, active=True) if seed else None), 0, None
    check(kind == SHIPMENT and re.fullmatch(OID, key))
    check(q.one("SELECT receipt FROM vc_shop_orders WHERE receipt=?", key, lock=lock), "NOT_FOUND", 404)
    row = q.one("SELECT * FROM vc_shop_dispatch WHERE receipt=?", key, lock=lock)
    if not row:
        return dict(state="new", courier="", tracking="", shipped=None), 0, None
    return {k: row[k] for k in ("state","courier","tracking","shipped")}, row["revision"], row["change_id"]


def clean(data, field, n):
    value = text(data, field, n)
    check(value and value.isprintable(), "CHECK_FIELDS")
    return value


def youtube_id(url):
    check(isinstance(url,str) and len(url)<=512 and url.isascii() and url.isprintable(), "VIDEO")
    try:
        parsed = urlsplit(url.strip())
    except ValueError:
        raise Denied("VIDEO") from None
    host, path = parsed.netloc.lower(), parsed.path.rstrip("/")
    check(parsed.scheme == "https", "VIDEO")
    if host == "youtu.be":
        clip = path[1:]
    else:
        check(host in ("www.youtube.com","youtube.com","m.youtube.com","music.youtube.com",
                       "www.youtube-nocookie.com","youtube-nocookie.com"), "VIDEO")
        if path == "/watch":
            values = parse_qs(parsed.query,keep_blank_values=True).get("v",[])
            check(len(values)==1, "VIDEO")
            clip = values[0]
        else:
            match = re.fullmatch(r"/(?:shorts|embed|live)/([^/]+)", path)
            check(match, "VIDEO")
            clip = match[1]
    check(re.fullmatch(r"[A-Za-z0-9_-]{11}",clip), "VIDEO")
    return clip


def valid_photos(key, images):
    # An empty slot represents the original built-in WebP for an existing seed.
    check(isinstance(images,list) and 1 <= len(images) <= 5, "PHOTO")
    for art in images:
        if art == "" and any(p["id"]==key for p in CATALOG["items"]):
            continue
        check(isinstance(art,str) and art.startswith("data:image/webp;base64,")
              and len(art)<=25000, "PHOTO")
        photo({"logo_url":art},"logo_url")
    check(sum(map(len,images))<=49000 and len(set(images))==len(images), "PHOTO")


def photo_digests(images):
    return [sha256(art.encode()).hexdigest() if art else "original" for art in images]


def prepare(store, body):
    kind = body.get("resource")
    if kind == STAND:
        return sale_request(store,body)
    key = text(body, "target_id", 40)
    req = body.get("changes")
    check(isinstance(req, dict))
    with store.transaction() as q:
        old, revision, _ = current(q, kind, key)
    check(type(body.get("expected_revision")) is int and body["expected_revision"] == revision
          and body.get("operation") == ("update" if old else "create"), "STALE_REVISION", 409)
    art = None
    if kind == PRODUCT:
        check(set(req) <= {"name","category","price","finish","detail","active","image","photos","videos","spotlight"})
        item = {k: clean(req, k, limit) for k, limit in (
            ("name", 72), ("category", 40), ("finish", 72), ("detail", 360))}
        check(item["category"] in {x["id"] for x in CATALOG["categories"]})
        price = req.get("price")
        check(type(price) is int and 1 <= price <= 1000000 and type(req.get("active")) is bool)
        item.update(price=price, active=req["active"])
        if "spotlight" in req:
            promo = req["spotlight"]
            check(isinstance(promo,dict) and set(promo)=={"mode","ids"} and
                  promo["mode"] in ("auto","trending","off"), "PROMO")
            ids = promo["ids"]
            group = item["category"]
            check(isinstance(ids,list) and len(ids)<=6 and
                  all(isinstance(k,str) and k in DESIGNS for k in ids)
                  and len(ids)==len(set(ids)), "PROMO")
            if group in COLLECTIONS:
                check(key==COLLECTIONS[group][0] and bool(ids)==(promo["mode"]=="trending"), "PROMO")
            else:
                check(not ids, "PROMO")
            if (old or {}).get("spotlight",{"mode":"auto","ids":[]}) != promo:
                item["spotlight"] = promo
        previous = [old.pop("image",""), *old.pop("gallery",[])] if old else []
        if old:
            old["photo_sha256"] = photo_digests(previous)
            old.setdefault("youtube",[])
        if "videos" in req:
            videos = req["videos"]
            check(isinstance(videos,list) and len(videos)<=3, "VIDEO")
            clips = [youtube_id(link) for link in videos]
            check(len(set(clips))==len(clips), "VIDEO")
            item["youtube"] = clips
        if "photos" in req or "image" in req:
            check(not ("photos" in req and "image" in req), "PHOTO")
            images = req["photos"] if "photos" in req else [req["image"], *previous[1:]]
            valid_photos(key,images)
            if images != previous:
                art = images
                item["photo_sha256"] = photo_digests(art)
        check(old or art, "PHOTO")
        if old:
            check(any(old.get(k) != v for k,v in item.items()), "NO_CHANGE")
        reason = "VCard product · " + item["name"]
        if "spotlight" in item:
            reason += " · " + item["spotlight"]["mode"]
    else:
        check(set(req) == {"state","courier","tracking"})
        state = clean(req, "state", 12)
        check(state in NEXT[old["state"]], "TRANSITION", 409)
        courier, tracking = text(req,"courier",64), text(req,"tracking",64)
        if state == "packed":
            check(not courier and not tracking)
        else:
            check(len(courier)>=2 and courier.isprintable()
                  and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9./_-]{2,63}", tracking), "TRACKING")
        if state == "delivered":
            check((courier,tracking)==(old["courier"],old["tracking"]), "TRACKING")
        item = dict(state=state, courier=courier, tracking=tracking)
        check(any(old[k]!=v for k,v in item.items()), "NO_CHANGE")
        reason = "VCard order " + key[:10].upper() + " · " + state
    payload = dict(resource=kind, target_id=key, operation=body["operation"], expected_revision=revision,
                   reason=reason, before=old, changes=item)
    if art:
        payload["_shop_image"] = art
    # The existing signed platform approval is stored in a MySQL TEXT column.
    check(len(json.dumps(payload,ensure_ascii=True,separators=(",",":"))) <= 65000, "PHOTO")
    return payload


def execute(store, change, approval):
    """Run after the platform verifies browser code and immutable signed payload.
    Keep an approval ID on each row so a retried platform commit cannot apply twice.
    """
    kind, key = change["resource"], change["target_id"]
    if kind == STAND:
        return sell_stand(store, change)
    with store.transaction() as q:
        old, rev, last = current(q, kind, key, True)
        if last == approval:
            return dict(target_id=key, revision=rev)
        check(rev == change["expected_revision"] and bool(old)==(change["operation"]=="update"),
              "STALE_REVISION",409)
        data = dict(change["changes"])
        now = store.now()
        if kind == PRODUCT:
            if "_shop_image" in change:
                images = change["_shop_image"]
                if isinstance(images,str):  # pending single-image approval from the previous release
                    check(data.pop("photo_sha256") == sha256(images.encode()).hexdigest())
                    data["image"] = images
                else:
                    valid_photos(key,images)
                    check(data.pop("photo_sha256") == photo_digests(images), "PHOTO")
                    data.update(image=images[0], gallery=images[1:])
            if not old:
                data["added_at"]=now
            if "spotlight" in data:
                data["featured_at"]=now
            record = dump({**(old or {}), **data, "id":key})
            if rev:
                q.execute("UPDATE vc_shop_products SET record_json=?,revision=?,change_id=? WHERE sku=?",
                          record, rev+1, approval, key)
            else:
                q.execute("INSERT INTO vc_shop_products(sku,record_json,revision,change_id) VALUES(?,?,1,?)",
                          key, record, approval)
        else:
            check(data["state"] in NEXT[old["state"]], "TRANSITION", 409)
            shipped = old["shipped"] or (now if data["state"]=="dispatched" else None)
            args = (data["state"],data["courier"],data["tracking"],shipped,now,rev+1,approval,key)
            if rev:
                q.execute("""UPDATE vc_shop_dispatch SET state=?,courier=?,tracking=?,shipped=?,updated=?,
                             revision=?,change_id=? WHERE receipt=?""", *args)
            else:
                q.execute("""INSERT INTO vc_shop_dispatch(state,courier,tracking,shipped,updated,revision,
                             change_id,receipt) VALUES(?,?,?,?,?,?,?,?)""", *args)
        return dict(target_id=key, revision=rev+1)

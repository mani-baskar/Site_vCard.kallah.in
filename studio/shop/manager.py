"""Shop operations called only from the authenticated DEV Platform Admin API."""
from hashlib import sha256
import json
import re
from cryptography.fernet import InvalidToken
from . import CATALOG, RECEIPTS, FIELDS, ShopStore, as_order, inventory
from .. import settings, mysql_connect
from ..model import Denied, check, dump, photo, text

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
    counts = {r["stage"]: r["n"] for r in q.all(
        f"SELECT {state} AS stage,COUNT(*) AS n FROM {RECEIPTS} GROUP BY {state}")}
    where, params = [], []
    if status != "all":
        where.append(state + "=?")
        params.append(status)
    if term:
        check(re.fullmatch(r"[a-zA-Z0-9# ./_-]+", term))
        term = term.lstrip("#").replace("_", "!_").upper()
        where.append("""(UPPER(r.receipt) LIKE ? ESCAPE '!' OR UPPER(r.code) LIKE ? ESCAPE '!'
                         OR UPPER(d.tracking) LIKE ? ESCAPE '!')""")
        params += [term+"%", term.replace("-", "")+"%", term+"%"]
    sql = f"SELECT {ADMIN_FIELDS} FROM {ADMIN_ROWS}"
    if where:
        sql += " WHERE " + " AND ".join(where)
    rows = q.all(sql + " ORDER BY r.approved DESC,r.receipt DESC LIMIT 21 OFFSET ?", *params, int(page)*20)
    orders = []
    for row in rows[:20]:
        number = buyer(store, q, row)
        orders.append(dict(as_order(row), mobile_last4=number[-4:] if number else None))
    return dict(orders=orders, more=len(rows)>20, counts=counts)


def read(store, view, args):
    with store.transaction() as q:
        if view == "products":
            return dict(items=inventory(q, True), categories=CATALOG["categories"])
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


def prepare(store, body):
    kind = body.get("resource")
    key = text(body, "target_id", 40)
    req = body.get("changes")
    check(isinstance(req, dict))
    with store.transaction() as q:
        old, revision, _ = current(q, kind, key)
    check(type(body.get("expected_revision")) is int and body["expected_revision"] == revision
          and body.get("operation") == ("update" if old else "create"), "STALE_REVISION", 409)
    art = None
    if kind == PRODUCT:
        check(set(req) <= {"name","category","price","finish","detail","active","image"})
        item = {k: clean(req, k, limit) for k, limit in (
            ("name", 72), ("category", 40), ("finish", 72), ("detail", 360))}
        check(item["category"] in {x["id"] for x in CATALOG["categories"]})
        price = req.get("price")
        check(type(price) is int and 1 <= price <= 1000000 and type(req.get("active")) is bool)
        item.update(price=price, active=req["active"])
        if "image" in req:
            art = req["image"]
            check(isinstance(art,str) and art.startswith("data:image/webp;base64,") and len(art)<=25000, "PHOTO")
            photo({"logo_url":art}, "logo_url")
            item["photo_sha256"] = sha256(art.encode()).hexdigest()
        check(old or art, "PHOTO")
        if old:
            old.pop("image",None)
            check(art or any(old[k] != v for k,v in item.items()), "NO_CHANGE")
        reason = "VCard product · " + item["name"]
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
    return payload


def execute(store, change, approval):
    """Run after the platform verifies browser code and immutable signed payload.
    Keep an approval ID on each row so a retried platform commit cannot apply twice.
    """
    kind, key = change["resource"], change["target_id"]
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
                data["image"] = change["_shop_image"]
                check(data.pop("photo_sha256") == sha256(data["image"].encode()).hexdigest())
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

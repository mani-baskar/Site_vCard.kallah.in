"""DEV-only Store extension. One OTP and one receipt per cart, amounts in paise."""
import base64
import json
import re
import uuid
from pathlib import Path
from zipfile import ZipFile

from cryptography.fernet import Fernet

from ..model import THEMES, check, display, dump, quote, text
from ..store import Store

CATALOG = json.loads(Path(__file__).with_name("catalog.json").read_text(encoding="utf8"))
DESIGNS = {d["id"]: d for d in json.loads(Path(__file__).with_name("designs.json").read_text(encoding="utf8"))}
PACK = "Kallah-Stand-Previews-v1.zip"
KEY_PACK = "Kallah-Keychain-Previews-v1.zip"
# One existing price/stock record per design collection. Extra model records,
# sample photos and finishes stay in the operator catalogue and old receipts.
COLLECTIONS = {
    "stands": ("arch", "QR Stand", PACK),
    "keys": ("coral", "QR Keychain", KEY_PACK),
}


def product_previews(assets, body):
    """Only flattened, low-resolution mockups are installed in private storage."""
    kind = body.get("category", "stands")
    check(isinstance(kind, str) and kind in COLLECTIONS, "DESIGN")
    codes, mode = body.get("ids"), body.get("light")
    check(mode in ("L", "D") and isinstance(codes, list) and 1 <= len(codes) <= 12
          and all(isinstance(c, str) and c in DESIGNS for c in codes)
          and len(set(codes)) == len(codes), "DESIGN")
    with ZipFile(assets.parent / COLLECTIONS[kind][2]) as pack:
        return dict(previews={c: "data:image/webp;base64," +
                             base64.b64encode(pack.read(c + mode + ".webp")).decode("ascii")
                             for c in codes})


def inventory(q, admin=False):
    # Seed assets stay in the bundle. Only edited or new rows override them.
    products = {p["id"]: dict(p, revision=0, active=True) for p in CATALOG["items"]}
    for r in q.all("SELECT sku,record_json,revision FROM vc_shop_products ORDER BY sku"):
        products[r["sku"]] = dict(json.loads(r["record_json"]), revision=r["revision"])
    if admin:
        return list(products.values())
    visible = []
    for category, (sku, name, _) in COLLECTIONS.items():
        p = products.get(sku)
        if p and p["active"] and p["category"] == category:
            visible.append(dict(id=sku, name=name, price=p["price"], category=category))
    visible.extend(p for p in products.values() if p["active"] and p["category"] not in COLLECTIONS)
    for product in visible:
        for key in ('spotlight','featured_at','added_at'):
            product.pop(key,None)
    return visible


def storefront_picks(q):
    """Only saleable items. No raw print files, hidden models or operator fields."""
    pins, latest = [], []
    recent = sorted(DESIGNS, key=int, reverse=True)
    for p in inventory(q, admin=True):
        group = p['category']
        promo = p.get('spotlight', {})
        if not p['active'] or promo.get('mode')=='off':
            continue
        entry = dict(id=p['id'], category=group, price=p['price'], name=p['name'])
        picked = promo.get('mode')=='trending'
        if group in COLLECTIONS:
            sku, name, _ = COLLECTIONS[group]
            if p['id'] != sku:
                continue
            entry['name'] = name
            ids = promo.get('ids',[]) if picked else []
            for code in ids:
                if code in DESIGNS:
                    pins.append((p.get('featured_at',0), dict(entry,design=code,title=DESIGNS[code]['name'])))
            for code in recent[:6]:
                if code not in ids:
                    latest.append((int(code),dict(entry,design=code,title=DESIGNS[code]['name'])))
        else:
            if p.get('image'):
                entry['image'] = p['image']
            if picked:
                pins.append((p.get('featured_at',0),entry))
            else:
                latest.append((p.get('added_at',0),entry))
    items=[dict(row,trending=True) for _,row in sorted(pins,key=lambda x:-x[0])]
    items.extend(row for _,row in sorted(latest,key=lambda x:-x[0]))
    # Keep wallet cards discoverable alongside both QR collections.
    if len(items)>10:
        tail = next((p for p in items[10:] if 'design' not in p),None)
        items=items[:10]+([tail] if tail else [])
    return items


def shipment(row):
    if not row.get("physical"):
        return None
    return dict(state=row.get("state") or "new", courier=row.get("courier") or "",
                tracking=row.get("tracking") or "", shipped=row.get("shipped"), updated=row.get("updated"))


# One row for every receipt, also for mixed carts. Keep encrypted contact data out of lists.
RECEIPTS = """(
    SELECT o.receipt, o.owner_id, o.code, o.quote_json, o.approved, s.receipt AS physical
    FROM vc_orders o LEFT JOIN vc_shop_orders s ON s.receipt=o.receipt AND s.owner_id=o.owner_id
    UNION ALL
    SELECT receipt, owner_id, code, quote_json, approved, receipt AS physical
    FROM vc_shop_orders WHERE quote_json IS NOT NULL
) r LEFT JOIN vc_shop_dispatch d ON d.receipt=r.physical"""
FIELDS = """r.receipt,r.code,r.quote_json,r.approved,r.physical,d.state,d.courier,
            d.tracking,d.shipped,d.updated,d.revision"""


def as_order(row):
    return dict(receipt=row["receipt"], code=display(row["code"]) if row["code"] else None,
                quote=json.loads(row["quote_json"]), approved=row["approved"], shipment=shipment(row))


def calculate(body, tax_bps, items):
    goods = body.get("items", {})
    website = body.get("website")
    check(isinstance(goods, dict) and (goods or website is not None), "CART")
    products = {p["id"]: p for p in items}
    # A colon is outside the Admin SKU grammar. Designed items use SKU:DDD.
    check(all(isinstance(k, str) for k in goods), "CART")
    lines = []
    counts = {}
    for key in sorted(goods):
        sku, separator, code = key.partition(":")
        check(sku in products, "CART")
        n = goods[key]
        check(type(n) is int and 1 <= n <= 99, "CART")
        counts[sku] = counts.get(sku, 0) + n
        check(counts[sku] <= 99, "CART")
        p = products[sku]
        unit = p["price"] * 100
        line = dict(id=sku, name=p["name"], unit=unit, count=n, amount=n*unit)
        if p["category"] in COLLECTIONS:
            default, title, _ = COLLECTIONS[p["category"]]
            check(sku == default and separator and code in DESIGNS, "DESIGN")
            design = DESIGNS[code]
            line.update(product_category=p["category"], design_id=code,
                        design_name=design["name"], design_category=design["group"])
            # Existing Admin, receipt and history views all render the saved line name.
            line["name"] = title + " · #" + code + " " + design["name"]
            if p["category"] == "keys":
                line["shape"] = "rectangle"
        else:
            check(not separator, "DESIGN")
        lines.append(line)
    if website is not None:
        check(isinstance(website, dict) and isinstance(website.get("id"), str)
              and website["id"] in THEMES, "THEME")
        bill = quote(website.get("plan"), website.get("years"), None, tax_bps)
        bill["theme"] = website["id"]
    else:
        bill = dict(term=0, extra=0, plan=None, years=None, slug=None, currency="INR",
                    mode="DEV_ADMIN_OTP", tax_bps=tax_bps)
    products_total = sum(p["amount"] for p in lines)
    rule = CATALOG["delivery"]
    threshold = rule["freeFromRupees"] * 100
    fee = rule["flatRupees"] * 100 if lines and products_total < threshold else 0
    subtotal = products_total + bill["term"]
    tax = bill.get("tax",0) + ((products_total + fee) * tax_bps + 5000) // 10000
    bill.update(items=lines, goods=products_total, subtotal=subtotal, delivery=fee,
                free_from=threshold, tax=tax, total=subtotal + fee + tax)
    # Leave headroom for the encrypted delivery and OTP envelope in a TEXT column.
    check(len(dump(bill).encode("utf8")) <= 60000, "ORDER_SIZE")
    return bill


def destination(data):
    check(isinstance(data, dict), "ADDRESS")
    result = {}
    for key, low, high in (("name", 2, 80), ("street", 5, 200), ("city", 2, 64),
                           ("state", 2, 64), ("pin", 6, 6)):
        value = text(data, key, high)
        check(len(value) >= low and value.isprintable(), "ADDRESS")
        result[key] = value
    check(re.fullmatch("[1-9][0-9]{5}", result["pin"]), "PIN")
    return result


class ShopStore(Store):
    def delivery_box(self):
        return Fernet(base64.urlsafe_b64encode(bytes.fromhex(self.mac("shop-address", "v1"))))

    def price(self, q, s, b):
        check(not s["claim_code"], "PREPAID", 409)
        bill = calculate(b, self.cfg["tax_bps"], inventory(q) if b.get("items") else [])
        return dict(quote=bill, review=self.mac("shop-review", s["sid"] + dump(bill)))

    def begin(self, q, s, b):
        if b.get("purpose") != "shop":
            return super().begin(q, s, b)
        review = self.price(q, s, b)
        check(b.get("review") == review["review"], "REVIEW", 409)
        bill = review["quote"]
        link = None
        if b.get("link"):
            check(not bill["plan"] and s["owner_id"], "NOT_FOUND", 404)
            link = self.owned(q, s, b["link"], True)["code"]
        delivery = destination(b.get("address")) if bill["items"] else None

        if bill["plan"]:
            # Use the original purchase checks. Only trusted plan fields enter that flow.
            super().begin(q, s, dict(purpose="purchase", theme=bill["theme"], plan=bill["plan"],
                                     years=bill["years"], mobile=b.get("mobile")))
            op = json.loads(q.one("SELECT operation FROM vc_sessions WHERE sid=?", s["sid"])["operation"])
            op["quote"] = bill
        else:
            # Accessories need owner verification but do not create a subscription.
            op = self.accessory_otp(q, s, b)
        if delivery:
            delivery["mobile"] = self.phone_box().decrypt(op["contact"].encode()).decode()
            delivery = self.delivery_box().encrypt(dump(delivery).encode()).decode()
        ticket = self.mac("shop-ticket", op["rid"]+s["sid"])
        op["shop"] = dict(ticket=ticket, link=link, delivery=delivery,
                          goods_only=None if bill["plan"] else bill)
        q.execute("UPDATE vc_sessions SET operation=? WHERE sid=?", dump(op), s["sid"])
        return dict(device=op["device"][:8], ends=op["end"], ticket=ticket, quote=bill, purpose="shop")

    def accessory_otp(self, q, s, b):
        box = self.phone_box()
        if s["owner_id"]:
            sealed = json.loads(s["operation"] or "{}").get("contact")
            check(sealed, "LOCKED", 401)
            mobile = box.decrypt(sealed.encode()).decode()
            check(q.one("SELECT owner_id FROM vc_accounts WHERE owner_id=? AND phone_lookup=?",
                        s["owner_id"], self.mac("owner", mobile)), "USE_OWNER_PHONE", 403)
        else:
            mobile = text(b, "mobile", 10)
        check(re.fullmatch("[6-9][0-9]{9}", mobile), "MOBILE")
        device = str(uuid.uuid4())
        proof = self.issuer(dict(mobile=mobile, installation=device), False)
        return dict(mode="login", mobile_mac=self.mac("owner", mobile), device=device,
                    contact=box.encrypt(mobile.encode()).decode(), end=min(self.now()+300, s["expires"]),
                    rid=proof["request_id"], proof=proof["proof"])

    def buyer_box(self, owner_id):
        return Fernet(base64.urlsafe_b64encode(bytes.fromhex(self.mac("order-contact-v1", owner_id))))

    def verify(self, q, s, b):
        op = json.loads(s["operation"] or "{}")
        result = self.verify_order(q, s, b)
        # The parent verifies the OTP and locks the matching owner before rotating
        # the session. Keep a verified contact for purchases and activated stands.
        owner = self.session(q, self.mac("session", result["_cookie"]))["owner_id"]
        if not q.one("SELECT owner_id FROM vc_order_contacts WHERE owner_id=?", owner):
            if (op.get("shop") or op.get("quote") or op.get("mode")=="claim" or
                    q.one("SELECT code FROM vc_cards WHERE owner_id=? AND channel='stand' AND state='claimed' LIMIT 1", owner) or
                    q.one("SELECT receipt FROM vc_orders WHERE owner_id=? LIMIT 1", owner) or
                    q.one("SELECT receipt FROM vc_shop_orders WHERE owner_id=? LIMIT 1", owner)):
                mobile = self.phone_box().decrypt(op["contact"].encode()).decode()
                check(self.mac("owner", mobile) == op["mobile_mac"], "USE_OWNER_PHONE", 403)
                sealed = self.buyer_box(owner).encrypt(mobile.encode()).decode()
                q.execute("INSERT INTO vc_order_contacts(owner_id,mobile_box) VALUES(?,?)", owner, sealed)
        return result

    def verify_order(self, q, s, b):
        op = json.loads(s["operation"] or "{}")
        shop = op.get("shop")
        if not shop:
            check("ticket" not in b, "RESTART", 409)
            return super().verify(q, s, b)
        check(b.get("ticket") == shop["ticket"] and not s["claim_code"], "RESTART", 409)
        if shop["link"]:
            self.owned(q, s, shop["link"], True)
        # The parent holds the session lock, consumes the OTP, rotates the session
        # and creates a card and vc_orders entry only for website purchases.
        result = super().verify(q, s, b)
        receipt = op["rid"].replace("-", "")
        code = result.get("code") or shop["link"]
        if shop["delivery"]:
            owner = self.session(q, self.mac("session", result["_cookie"]))["owner_id"]
            # Mixed carts reference the website receipt instead of recording a second amount.
            q.execute("""INSERT INTO vc_shop_orders
                         (receipt,owner_id,code,quote_json,delivery_box,approved)
                         VALUES(?,?,?,?,?,?)""", receipt, owner, code,
                      dump(shop["goods_only"]) if shop["goods_only"] else None,
                      shop["delivery"], self.now())
        result.update(purpose="shop", receipt=receipt, code=code)
        return result

    def history(self, q, s, b):
        page = b.get("page", 0)
        check(type(page) is int and 0 <= page <= 100000)
        oid = s["owner_id"]
        rows = q.all("SELECT " + FIELDS + " FROM " + RECEIPTS +
                     " WHERE r.owner_id=? ORDER BY r.approved DESC,r.receipt DESC LIMIT 11 OFFSET ?",
                     oid, page*10)
        return dict(orders=[as_order(r) for r in rows[:10]], more=len(rows)>10)

    def action(self, sid, action, b, ip):
        if action == "shop-previews":
            with self.transaction() as q:
                self.session(q, sid)
            return product_previews(self.assets, b)
        if action not in ("shop-window", "shop-catalog", "shop-quote", "shop-orders", "shop-link"):
            return super().action(sid, action, b, ip)
        with self.transaction() as q:
            s = self.session(q, sid, lock=action=="shop-link")
            if action == "shop-window":
                return dict(items=storefront_picks(q))
            if action == "shop-catalog":
                return dict(items=inventory(q), designs=list(DESIGNS.values()))
            if action == "shop-quote":
                return self.price(q, s, b)
            check(s["owner_id"], "LOGIN", 403)
            if action == "shop-orders":
                return self.history(q, s, b)
            check(not s["claim_code"], "PREPAID", 409)
            code = self.owned(q, s, b.get("code"), True)["code"]
            check(q.execute("""UPDATE vc_shop_orders SET code=? WHERE owner_id=? AND receipt=?
                               AND code IS NULL AND quote_json IS NOT NULL""",
                            code, s["owner_id"], text(b, "receipt", 32)) == 1, "NOT_FOUND", 404)
            return dict(code=display(code))

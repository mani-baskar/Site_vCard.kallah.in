"""DEV-only Store extension. One OTP and one receipt per cart, amounts in paise."""
import base64
import json
import re
import uuid
from pathlib import Path

from cryptography.fernet import Fernet

from ..model import THEMES, check, display, dump, quote, text
from ..store import Store

CATALOG = json.loads(Path(__file__).with_name("catalog.json").read_text(encoding="utf8"))


def calculate(body, tax_bps):
    goods = body.get("items", {})
    website = body.get("website")
    check(isinstance(goods, dict) and (goods or website is not None), "CART")
    products = {p["id"]: p for p in CATALOG["items"]}
    check(goods.keys() <= products.keys(), "CART")
    lines = []
    for sku in sorted(goods):
        n = goods[sku]
        check(type(n) is int and 1 <= n <= 99, "CART")
        p = products[sku]
        unit = p["price"] * 100
        lines.append(dict(id=sku, name=p["name"], unit=unit, count=n, amount=n*unit))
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
    tax = ((subtotal + fee) * tax_bps + 5000) // 10000
    bill.update(items=lines, goods=products_total, subtotal=subtotal, delivery=fee,
                free_from=threshold, tax=tax, total=subtotal + fee + tax)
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

    def price(self, s, b):
        check(not s["claim_code"], "PREPAID", 409)
        bill = calculate(b, self.cfg["tax_bps"])
        return dict(quote=bill, review=self.mac("shop-review", s["sid"] + dump(bill)))

    def begin(self, q, s, b):
        if b.get("purpose") != "shop":
            return super().begin(q, s, b)
        review = self.price(s, b)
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

    def verify(self, q, s, b):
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
        # A mixed order has one financial record plus its separate delivery record.
        rows = q.all("""SELECT receipt,code,quote_json,approved FROM vc_orders WHERE owner_id=?
                        UNION ALL
                        SELECT receipt,code,quote_json,approved FROM vc_shop_orders
                        WHERE owner_id=? AND quote_json IS NOT NULL
                        ORDER BY approved DESC, receipt DESC LIMIT 11 OFFSET ?""", oid, oid, page*10)
        return dict(orders=[dict(receipt=r["receipt"], code=display(r["code"]) if r["code"] else None,
                                 quote=json.loads(r["quote_json"]), approved=r["approved"])
                            for r in rows[:10]], more=len(rows)>10)

    def action(self, sid, action, b, ip):
        if action not in ("shop-quote", "shop-orders", "shop-link"):
            return super().action(sid, action, b, ip)
        with self.transaction() as q:
            s = self.session(q, sid, lock=action=="shop-link")
            if action == "shop-quote":
                return self.price(s, b)
            check(s["owner_id"], "LOGIN", 403)
            if action == "shop-orders":
                return self.history(q, s, b)
            check(not s["claim_code"], "PREPAID", 409)
            code = self.owned(q, s, b.get("code"), True)["code"]
            check(q.execute("""UPDATE vc_shop_orders SET code=? WHERE owner_id=? AND receipt=?
                               AND code IS NULL AND quote_json IS NOT NULL""",
                            code, s["owner_id"], text(b, "receipt", 32)) == 1, "NOT_FOUND", 404)
            return dict(code=display(code))

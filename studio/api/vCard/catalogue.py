"""Independent catalogue, editor sections and private, card-scoped product photos."""
import base64
import datetime as dt
import hashlib
import json
import os
import re
import tempfile
from .model import check, text, link, photo, code_of

CAP = {'connect': 0, 'individual': 0, 'showcase': 150, 'business': 500}
SECTIONS = ('offer', 'products', 'posts', 'about', 'articles', 'services', 'faq', 'links', 'week', 'map', 'callback')
BADGES = ('', 'New', 'Bestseller', 'Limited', 'Offer', 'Sold out')
IMAGE = re.compile(r'[a-f0-9]{40}')


# Connect keeps contact links (including social profiles) and plain hours.
# Older records may contain paid features from an earlier DEV version.
CONNECT_EMPTY = {
    'posts': [], 'articles': [], 'products': [], 'services': [], 'faq': [], 'week': [],
    'collection': '', 'all_title': '', 'store_title': '', 'offer': '', 'offer_end': '',
    'brochure': '', 'booking': '', 'callback': False, 'sections': [], 'hidden': [],
    'about': '', 'review_url': '', 'google_business_url': '',
}


def basic_fields(data):
    result = {**data, **{key: [] if isinstance(value, list) else value
                         for key, value in CONNECT_EMPTY.items()}}
    if 'defaults' in data:
        result['defaults'] = [key for key in data['defaults'] if key.split('.')[0] not in CONNECT_EMPTY]
    return result


def rows(src, name, limit):
    entries = src.get(name, [])
    check(isinstance(entries, list) and len(entries) <= limit and
          all(isinstance(r, dict) for r in entries), 'PRODUCT_LIMIT' if name == 'products' else 'CHECK_FIELDS')
    return entries


def price(row, key):
    value = text(row, key, 12)
    check(not value or re.fullmatch(r'[0-9]{1,8}(?:[.][0-9]{1,2})?', value), 'PRICE')
    return value


def extras(src, plan):
    result = {}
    for key in ('sections', 'hidden'):
        parts = src.get(key, [])
        check(isinstance(parts, list) and len(parts) <= len(SECTIONS) and all(k in SECTIONS for k in parts))
        result[key] = list(dict.fromkeys(parts))
    result['store_title'] = text(src, 'store_title', 65)
    result['offer'] = text(src, 'offer', 150)
    result['offer_end'] = text(src, 'offer_end', 10)
    if result['offer_end']:
        check(re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',result['offer_end']))
        try:
            dt.date.fromisoformat(result['offer_end'])
        except ValueError:
            check(False, 'CHECK_FIELDS')
    result['brochure'] = link(src, 'brochure')
    result['booking'] = link(src, 'booking')
    for key in ('faq', 'services'):
        result[key] = [dict(title=text(row, 'title', 120), details=text(row, 'details', 450))
                       for row in rows(src, key, 20)]
    result['callback'] = src.get('callback') is True
    result['week'] = []
    for day in rows(src,'week',7):
        times = [text(day,k,5) for k in ('start','end')]
        check(all(not v or re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',v) for v in times))
        result['week'].append(dict(start=times[0],end=times[1]))
    result['products'] = []
    codes = set()
    for row in rows(src, 'products', CAP[plan]):
        sku = text(row, 'sku', 24).upper()
        check(re.fullmatch('[A-Z0-9][A-Z0-9_-]{0,23}', sku) and sku not in codes, 'SKU')
        codes.add(sku)
        badge, image = text(row, 'badge', 12), text(row, 'image', 40)
        check(badge in BADGES and (not image or IMAGE.fullmatch(image)), 'CHECK_FIELDS')
        category = text(row, 'category', 50)
        variants = []
        for variant in rows(row, 'variants', 12):
            variants.append(dict(name=text(variant, 'name', 40), price=price(variant, 'price')))
        result['products'].append(dict(
            sku=sku, name=text(row,'name',110), details=text(row,'details',500),
            category=category, subcategory=text(row,'subcategory',50) if category else '',
            price=price(row,'price'), mrp=price(row,'mrp'), badge=badge, variants=variants,
            image=image, url=link(row,'url'), hidden=row.get('hidden') is True))
    return result


def validate_release(data, plan):
    check(len(data.get('products', [])) <= CAP[plan], 'PRODUCT_LIMIT')
    if 'products' in data.get('hidden', []):
        return
    for item in data.get('products', []):
        if item.get('hidden'):
            continue
        names = {v['name'].casefold() for v in item['variants']}
        check(item['name'] and '' not in names and len(names) == len(item['variants']), 'PRODUCT_REQUIRED')
        if plan == 'business':
            check(data['whatsapp'] or data['email'], 'QUOTE_DESTINATION')


def visible(data, plan):
    """Strip owner-hidden material before any HTML or metadata is emitted."""
    if plan == 'connect':
        return basic_fields(data)
    doc = dict(data)
    for key in doc.get('hidden', []):
        if key == 'links':
            for field in ('website','google_business_url','review_url','brochure','booking'):
                doc[field] = ''
        elif key == 'callback':
            doc[key] = False
        elif key in ('about','offer'):
            doc[key] = ''
        else:
            doc[key] = []
    if 'products' in doc.get('hidden', []):
        doc['store_title'] = ''
    if 'posts' in doc.get('hidden', []):
        doc['collection'] = doc['all_title'] = ''
    if not doc.get('offer'):
        doc['offer_end'] = ''
    doc['products'] = [p for p in doc.get('products', [])[:CAP[plan]] if not p.get('hidden')]
    return doc


def directory(db, code):
    check(code_of(code) == code and bool(code), 'NOT_FOUND', 404)
    return db.assets.parent / 'product-media' / code


def save_image(db, q, session, body):
    row = db.owned(q, session, body.get('code'), True)
    check(CAP[row['plan']], 'PRODUCT_LIMIT')
    url = photo(body, 'profile_url')
    check(url.startswith('data:image/webp;base64,'), 'PHOTO')
    raw = base64.b64decode(url.split(',', 1)[1])
    folder = directory(db, row['code'])
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    key = hashlib.sha256(raw).hexdigest()[:40]
    if not (folder/key).exists():
        budget = (150 if row['plan']=='business' else 50) * 1000000
        check(sum(f.stat().st_size for f in folder.iterdir()) + len(raw) <= budget, 'MEDIA_LIMIT')
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
            f.write(raw)
        os.replace(f.name, folder/key)
    return dict(image=key)


def image_body(db, q, session, route):
    _, code, key = route.split('/')
    row = db.read(q, code)
    check(row and IMAGE.fullmatch(key), 'NOT_FOUND', 404)
    owner = bool(session['owner_id'] and session['owner_id'] == row['owner_id'])
    records = []
    if owner and row['draft']:
        records.append(json.loads(row['draft']))
    if row['snapshot'] and row['expires'] > db.now():
        records.append(visible(json.loads(row['snapshot']), row['plan']))
    check(any(p.get('image') == key for r in records for p in r.get('products', [])), 'NOT_FOUND', 404)
    file = directory(db, row['code']) / key
    check(file.is_file(), 'NOT_FOUND', 404)
    return dict(src='data:image/webp;base64,' + base64.b64encode(file.read_bytes()).decode())

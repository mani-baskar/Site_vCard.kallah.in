# VCard QR shop · DEV

Open [Shop](https://vcard.kallah.in/#shop) in the private DEV studio. Choose accessories and optionally add one VCard design, plan and term. A previous design preview sets the initial selection. Signed-in owners can open **Orders** in Shop.

## Checkout

- **Website only** uses the existing plan prices. No address or delivery fee applies. The subscription starts at first publish.
- **Accessories only** never creates a website. Choose an existing VCard or link an unassigned order once from Orders after signing in.
- **Combined** uses one Admin OTP, one financial receipt and the new VCard ID for all the QR accessories in that order.
- The mobile number comes from the session after login. The customer provides a delivery name and Indian address only for physical items.
- Product images and prices are examples. Confirmation simulates payment through the existing DEV Admin service. It never charges a payment method, reserves a marketplace stand or sends a parcel.

## Catalogue and totals

Edit [catalog.json](catalog.json) for categories, products and delivery. Use unique lowercase IDs, a product name, finish, description, a positive whole-rupee price and a square WebP in `images/<id>.webp`. Keep IDs stable when editing products.

The sample delivery fee is ₹59 per order below ₹999 in accessories, otherwise zero. Only accessories count towards free delivery. The website price is read from the Studio model. Server-side totals use integer paise and the DEV tax setting on the subtotal plus delivery. Review these example rates, tax treatment and product artwork before commercial use.

## Data and accounting

The browser retains only item counts and website selection in tab session storage. Delivery details and OTPs stay out of cart storage. The server recalculates the cart and binds its review to the session. The Admin challenge, delivery and price snapshot are kept together until verification, cancellation or expiry. Sign-out clears the cart.

An order containing a subscription records the full quote once in `vc_orders`. Physical orders also store an encrypted delivery record in `vc_shop_orders`. Only an accessories-only order has a financial amount in that table. Order history combines these sources and includes previous web purchases and custom links. History never returns delivery contact details.

## Optional build

Run from the repository root after verifying the baseline Studio build. Use a fresh directory.

```sh
python -B studio/shop/bundle.py --overlay shop-overlay
```

The overlay contains the optional private vCard package entry, the Studio HTML bundle and a shop subpackage. It leaves the baseline source, templates and release manifest intact. Use the additive [orders.sql](orders.sql) only on the isolated VCard DEV database, then enable the overlay in the private DEV vCard package. Keep the previous package entry and web shell for rollback. Rebuild the frontend and backend together after any catalogue change. HTML alone does not enable checkout.

## Offline verification

```sh
python -B studio/build.py verified-studio
export VCARD_ASSETS="$PWD/verified-studio/private/assets"
export VCARD_SCHEMA="$PWD/studio/api/vCard/tests/fixture.ddl"
PYTHONPATH=studio/api python -B -m unittest studio.shop.test_shop studio.shop.test_checkout vCard.tests.test_vcard
node --check studio/shop/shop.js
node studio/api/vCard/tests/mosaic.cjs
```

Use temporary fixtures for browser tests. Include the three checkout paths, an invalid OTP, reload, address validation, linked card ownership, history, sign-out, prepaid setup and the original Purchase dialog. Keep real customer information, keys and OTPs out of source control.

# VCard QR shop · DEV

Open [Shop](https://vcard.kallah.in/#shop) in the private DEV studio. Choose accessories and optionally add one VCard design, plan and term. A previous design preview sets the initial selection. Signed-in owners can open **Orders** in Shop.

## Checkout

- **Website only** uses the existing plan prices. No address or delivery fee applies. The subscription starts at first publish.
- **Accessories only** never creates a website. Choose an existing VCard or link an unassigned order once from Orders after signing in.
- **Combined** uses one Admin OTP, one financial receipt and the new VCard ID for all the QR accessories in that order.
- The mobile number comes from the session after login. The customer provides a delivery name and Indian address only for physical items.
- Product images and prices are examples. Confirmation simulates payment through the existing DEV Admin service. It never charges a payment method, reserves a marketplace stand or sends a parcel.

## Catalogue and totals

Use Admin → Products for ongoing changes. Edit [catalog.json](catalog.json) only for initial seeds, categories and delivery. Use unique lowercase IDs, a product name, finish, description, a positive whole-rupee price and a square WebP in `images/<id>.webp`. Keep IDs stable when editing products.

The sample delivery fee is ₹59 per order below ₹999 in accessories, otherwise zero. Only accessories count towards free delivery. The website price is read from the Studio model. Server-side totals use integer paise and the DEV tax setting on the subtotal plus delivery. Review these example rates, tax treatment and product artwork before commercial use.

## Data and accounting

The browser retains only item counts and website selection in tab session storage. Delivery details and OTPs stay out of cart storage. The server recalculates the cart and binds its review to the session. The Admin challenge, delivery and price snapshot are kept together until verification, cancellation or expiry. Sign-out clears the cart.

An order containing a subscription records the full quote once in `vc_orders`. Physical orders also store an encrypted delivery record in `vc_shop_orders`. Only an accessories-only order has a financial amount in that table. Order history combines these sources and includes previous web purchases and custom links. History never returns delivery contact details.

## Optional build

Run from the repository root after verifying the baseline Studio build. Use a fresh directory.

```sh
python -B studio/shop/bundle.py --overlay shop-overlay
```

The overlay contains the optional private vCard package entry, the Studio HTML bundle and a shop subpackage. It leaves the baseline source, templates and release manifest intact. Use the additive [orders.sql](orders.sql) only on the isolated VCard DEV database, then enable the overlay in the private DEV vCard package. Keep the previous package entry and web shell for rollback. Rebuild both parts when the seed catalogue changes. Normal Admin edits need no rebuild. HTML alone does not enable checkout.

## Offline verification

```sh
python -B studio/build.py verified-studio
export VCARD_ASSETS="$PWD/verified-studio/private/assets"
export VCARD_SCHEMA="$PWD/studio/api/vCard/tests/fixture.ddl"
PYTHONPATH=studio/api python -B -m unittest studio.shop.test_shop studio.shop.test_checkout studio.shop.test_manager vCard.tests.test_vcard
node --check studio/shop/shop.js
node studio/api/vCard/tests/mosaic.cjs
```

Use temporary fixtures for browser tests. Include the three checkout paths, an invalid OTP, reload, address validation, linked card ownership, history, sign-out, prepaid setup and the original Purchase dialog. Keep real customer information, keys and OTPs out of source control.

## DEV Shop administration

Apply operations.sql after orders.sql in the dedicated vCard DEV database. This adds product overrides, dispatch records and encrypted buyer contacts. No customer or POS table is altered. Existing physical receipts without a dispatch row start in New. Digital orders have no shipping actions. The build now includes shop/manager.py and operations.sql. Both the V05 Platform Admin hooks and the DEV Admin web console are required for operators.

The signed product and shipment payloads use the current revision. Only the platform browser session that requested a change can confirm it after phone approval. A separate store transaction checks the revision again and records the last approval ID. If the connection drops after a save, check the list before resubmitting. The platform audit and vCard store are separate databases and cannot commit atomically. Never delete an override to hide an item. Hiding it preserves its identity and history.

The customer shop reloads product data on entry. Checkout reads server prices again and rejects unavailable items or outdated reviews. A quote already accepted into a pending OTP is fixed until that OTP expires. Tracking is manual. Only the account that placed the order can read its shipment details through the customer API. No courier service is contacted.

### Order contact

Apply the new CREATE TABLE IF NOT EXISTS vc_order_contacts statement in operations.sql before upgrading a running DEV shop. An OTP-confirmed purchase stores one encrypted mobile per buyer in the order transaction. The authenticated admin queue gets only mobile_last4. The audited receipt detail returns customer_mobile for tap-to-call. Neither field is in customer order history. Do not log the decrypted number or copy a profile's editable contact into this record.

For older orders the reader can use the same account's encrypted delivery mobile after verifying the account match. If no verified contact exists, the number stays unavailable until that owner next completes OTP sign-in. Verified activation of a prepaid stand also qualifies for this contact record. Remove the associated contact before retiring a buyer account.

### Find a buyer and edit product media

In Admin → Orders enter the full ten-digit Indian number, optionally prefixed with +91. A new mobile search resets the status filter and matches the verified account across all receipt types. Apply a status filter afterwards. Use # before a numeric tracking ID that looks like a phone number. Searches use the scoped V05 POST /vcard-shop/orders route. The audited detail shows Call and WhatsApp only when a verified contact is available.

In Admin → Products select one to five photos. Set cover moves the selection to the first position. Add up to three YouTube links, including Shorts. Save with the existing phone confirmation. The new scoped product-approval route accepts a compressed gallery. Existing single-photo records and price-only edits remain compatible.

The first photo remains in image. Additional ordered photos are in gallery. An empty source resolves to the corresponding original bundled SKU photo for a seed product. The editor fits WebP data into a combined 49,000-character budget. The signed approval contains photo digests in its visible summary. Only validated video IDs are retained in youtube. The storefront opens a YouTube player on selection and provides an external link for videos that disallow embedding. The shop stores no video files. No database migration is needed for these changes.

### Printed QR inventory

Open [Admin → Shop → QR Inventory](https://admin.kallah.in/dev/shop/#inventory). Search a visiting ID with or without a hyphen, its prefix or a scanned KALLAH URL. Filter by plan and status. Only channel=stand appears. Web orders remain in Orders.

Select a row to open the audited detail. Show activation key reads one matching entry from the stored batch in the private operator directory and validates it against the database. The key is never included in the list, detail, approval, scan URL or audit. Only In stock and Sold qualify. The field clears on close, leaving the tab or after 30 seconds. A copied key stays on the system clipboard. Only share it privately with that buyer. If the batch is missing or mismatched restore its protected original. Never regenerate stock to resolve an export error.

To release a stand, enter a unique marketplace order-line reference, choose Mark as sold and approve the signed change on the registered Admin phone. Enter the six-digit confirmation in the initiating browser. A stale or duplicate sale cannot take over a stand. Activation consumes the verifier and links one verified account. Its term begins at first publication. The detail shows the account ID and verified mobile where available. A published name is a separate profile field. A historical contact can populate at the next verified sign-in.

Deploy checkout.py as vCard/shop/__init__.py alongside manager.py in the DEV overlay with the paired Platform Admin V05 API and Dev_v01 Shop UI. Requires the existing operations.sql tables and private batch CSVs. No new tables. Use the normal test commands above plus studio/shop/check_platform.py with the paired V05 source to test the signed approval flow. Run only against isolated fixtures.

### QR stands and keychains

After the usual DEV unlock, open [QR stands](https://vcard.kallah.in/#shop/stands) or [QR keychains](https://vcard.kallah.in/#shop/keychains). Each collection offers the same 132 design numbers across 15 categories. Search by category, name or number, compare Light and Dark, then add the design to the cart. Lighting only changes the photo. The keychain previews show one rectangular 3 mm clear acrylic blank. Confirm its face dimensions, hole clearance and a scan proof before printing.

The two collections each use one existing Admin product as a price and availability source. Use **arch** for stands and **coral** for keychains. Their old sample titles, finishes, photos and alternate models are omitted from the customer catalogue. Hidden price sources disable the respective collection. An extra Admin model cannot become a customer choice automatically. Card products retain their usual media and checkout flow. Historical receipts retain their original descriptions.

Customer orders require a design on each stand or keychain. The server checks each SKU:DDD against the live product and the design list. It saves product_category, design_id, design_name, design_category and the display name for fulfilment. Keychains also record the rectangular shape. There are no new columns. The signed quote binds each selection. The 99-unit limit applies per product across designs. A stand and a keychain with the same design stay separate. Changing a design keeps the quantity. Stale orders containing unavailable items must be reviewed again.

### Private preview packs

Place these files next to the DEV assets directory, outside the web root, with mode 0600. Keep both ZIPs, the original HTML document, all print assets and editor exports out of Git. The authenticated shop-previews request serves up to 12 approved WebPs for one category and lighting at a time. The browser can capture any visible mockup. It never receives these archives or the original artwork.

| Private archive | Files | Frame size | SHA-256 |
| --- | --- | --- | --- |
| Kallah-Stand-Previews-v1.zip | 264 | 306 × 382 | 9e763fdf966ce19ba0cc239cdd393b04f40302bf7cf2dadd227c4927fcb9ebfe |
| Kallah-Keychain-Previews-v1.zip | 264 | 416 × 520 | eafe6b01507f6d613a111bc0d3ea572bcd294021dbfb51c3577bb9d3a197ac82 |

Both packs contain 001L.webp to 132L.webp and their D equivalents. Keep numbers stable. Keep the keychain pack as a separate private master. To reproduce the stand pack only, run the following offline with a fresh output directory.

```sh
python -B studio/shop/pack_previews.py /private/Kallah-QR-Studio-132.html /private/stand-output
cmp /private/stand-output/designs.json studio/shop/designs.json
```

Install both verified packs before upgrading the DEV shop overlay. Back up the previous shop handler and web shell. Install shop/__init__.py and web/index.html together. Keep shop/designs.json in place. No database change, platform restart or other deployment environment is required.

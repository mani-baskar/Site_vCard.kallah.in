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

## Print Studio for QR codes and keychains

Open the DEV Shop's **Print Studio** tab after the paired release. Only the existing scoped Platform Admin browser can use it. Every template, generation order, sale and payment uses the existing phone challenge and browser confirmation. The print module is imported only for these operations.

1. In **Create template**, upload the original static PNG or select a saved base. Assign a product type and optionally a three-digit shop design. Preview photos and hosting folders are never used as an artwork source.
2. Use a sample URL, drag the QR, adjust its size and angle, and use the four perspective handles on angled products. Arrow keys move one pixel, Shift moves ten. The zoom buttons only affect the view. Keep four clear modules around a dark QR where possible. Download the saved JSON in **Templates**. Import it over a base to restore the placement. A template deletion archives its entry and keeps old job versions.
3. In **Bulk generator** paste one URL or Visiting ID per line, select stock, or request 1–1,000 unique IDs. The new-ID form starts at 100. A physical KALLAH order opens only matching designs. Each linked line shares the customer's QR across all its copies. Enter a job reference, print supplier, total cost and amount already paid.
4. Approve once. Rendering commits one image at a time. Pause between groups or reopen the saved batch in **Sales & print costs** to resume. If a network request times out, check the saved batch and pending approvals before requesting more stock. Each final PNG is decoded against the exact expected URL on white. A failed file cannot be downloaded or sold. Correct the template and reuse the failed links. The ZIP streams after all files pass. Test the actual print at its final size, especially on clear or reflective acrylic.
5. Select verified images and **Record sale**. Use a unique invoice line per channel. Dealer and marketplace details are entered manually. There is no marketplace login, automatic order import or money transfer. The original shop receipt determines the merchandise amount and quantity on linked lines. This is a production ledger and must not be added again to checkout revenue. Costs, collections, delivery and fees are integer paise. Customer collections and supplier payments can be entered later with a reference and approval. The summary is all-time cash activity, independent of search filters.
6. A printed stock ID stays in stock until sale. Approved sales release only still-available stock and keep existing activated owners. Activation keys stay in the private inventory export. An existing sold ID can be printed again without recording another stock sale. Use QR Inventory to retrieve an eligible key. Downloads contain no activation keys.

### Storage and rendering

- The private root is the existing vCard DEV home. The registry is vc_print_templates. Each version lives under `storage/templates/{qr-code|keychain}/{template-id}/r{revision}/` with original `base.png`, `config.json` and a scan-verified `preview.png`. The original bytes are hashed. Only the browser display and list thumbnails are scaled down.
- JSON v1 records the original and output pixel sizes. The four QR corners run clockwise from the artwork's top left before rotation. Divide x by the original width and y by the original height. The corners already include scale, rotation and perspective. Do not apply these transforms a second time. Start, end, X, Y, width and height describe the normalized bounding box. The margin is measured in QR modules. The QR stays editable independently of the base.
- Each batch pins a revision and a config path. Outputs are `storage/generated/{batch-id}/{Visiting-ID}.png`. Other URLs use a stable `url-{digest}.png` name and an encrypted original URL. The private `print-{batch-id}.csv` file uses the existing inventory contract and must never be published. Reconcile the DB, files and approval status together after any interrupted commit. Never overwrite a key file.
- The limit per base is 20 MiB and 16 million pixels with each side 100–10,000 px. Animated or higher than 8-bit-per-channel PNG files are refused to prevent implicit conversion. Pillow composites the transformed QR alone at source resolution. The editor and renderer use the same matrix and four-corner mapping. The verified PNG is the print proof. ZXing checks the encoded result, not the physical material.

### Paired DEV rollout checklist

Source changes alone leave the hosted site unchanged. Obtain environment approval before SQL or hosting work. Compare the actual installed files with their source versions, back up private files and the dedicated vCard DEV database together, then verify available memory, disk and the web server upload limit. Preserve every existing overlay and the private configuration.

- The vCard Shop overlay requires the existing orders.sql and operations.sql schema. Review and apply printing.sql only to that database. It adds vc_print_pending, vc_print_templates, vc_print_batches, vc_print_sales, vc_print_items and vc_print_payments. No existing table is altered. No POS or platform-admin migration is required.
- Verify the wheel set in print-requirements.txt in a compatible isolated Python 3.10 environment. The runtime modules are artwork.py and printing.py under private vCard/shop. Keep Python, SQL, configuration, the generated files and CSVs outside the public web root. Only the scoped API serves approved assets.
- Pair the V05 platform_admin routes.py and service.py with Dev_v01 Admin web/shop index.html, shop.js, print.css and print.js. Retain shop.css and existing images. The hosted gateway accepts up to 2 MiB per request and 64 MiB per response. Large originals use encrypted ten-minute chunks bound to the current Admin session. Approval signs the assembled content. Above 48 MB the browser builds one ZIP from individually authenticated PNGs. Install pinned binary wheels into the private vCard DEV directory print-python-v1 to keep the shared Python environment unchanged. A rebuild of the customer frontend is unnecessary. Avoid whole-tree replacement.
- Verify scoped access, a disposable template, PNG/ZIP scans, a test order and stock reconciliation before accepting the release. Roll back the paired code together if needed. Preserve the additive tables, assets and inventory exports for reconciliation. Never reuse IDs by restoring an old stock snapshot.
- Run the existing checks with the additional `studio.shop.test_printing` suite after installing print-requirements.txt. Run check_platform.py with the V05 API, studio/api and this repository on PYTHONPATH using isolated fixture assets. It exercises authenticated reads, a large PNG, signed approvals, replay refusal, stock and payment updates, and protected ZIP and PNG responses.

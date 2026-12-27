# QR shop for VCard Studio

Open [Shop](https://vcard.kallah.in/#shop) in the private DEV studio, or use the shopping bag on the gallery and dashboard. Use **Add website** to include one design, plan and term. Visiting a design first preselects it when adding the first plan.

This preview uses sample product images, illustrative QR graphics and sample INR prices. The combined cart shows a subtotal before GST and delivery. It saves product IDs, counts and the website selection in tab session storage. Signing out clears it. There are no writes to the customer, inventory, activation or payment services.

## Catalogue

Update [catalog.json](catalog.json) to change categories and products. Use a unique lowercase ID, category ID, product name, finish, description and positive whole-rupee price. Add a square WebP at `images/<id>.webp` for each SKU. Keep IDs stable for returning visitors. The optional website uses the current gallery and the offer prices from the verified Studio model.

## Build separately

From the repository root, use Python 3.10 or later and a new output filename.

```sh
python -B -m unittest studio.shop.test_shop
python -B studio/shop/bundle.py shop-index.html
```

The builder checks the Studio shell and pricing model against the baseline manifest. It adds the isolated shop after the Studio scripts, including optimised images, in the generated page only. It refuses to overwrite any file. To include the shop, use the new page as the private DEV build's `api/vCard/web/index.html` after verifying the standard Studio build. Retain the baseline page separately for rollback. The normal Studio builder continues to produce the original release.

## Browser checks

Use a local fixture. Check the direct hash route after unlocking, all three category filters, price sorting, product details, quantity changes and removal. Check both plan types and terms, reload and sign-out. Confirm that the original gallery, full design preview, dashboard and Purchase dialog still work. Repeat on phone, tablet and desktop widths.

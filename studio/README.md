# KALLAH VCard Studio · DEV

Maintain the website for [vcard.kallah.in](https://vcard.kallah.in/) in this directory on the `v01` branch of `mani-baskar/Site_vCard.kallah.in`. The [design catalogue](../templates) is preserved separately. Changes to those original designs do not affect this release.

## What to edit

| Path | Contents |
|---|---|
| [themes](themes) | t001–t021, each with an HTML renderer, sample A.json and artwork |
| [gallery](gallery) | Gallery records and thumbnails. The packer adds t021 to the original 20 entries. |
| [api/vCard/web](api/vCard/web) | Access page, browsing, checkout, dashboard, editor and preview UI |
| [api/vCard](api/vCard) | Website service, theme packer, publishing, metadata, stand tools and PHP handler |
| [fonts](fonts) | DM Sans font files and licence |
| [domain/index.php](domain/index.php) | Public entry point |
| [private/stage](private/stage) | DEV stage marker only |
| [api/app](api/app) | Reference copy of the shared V05 app mount at the time of this release |

## Editing a design

Open **My cards**, then **Edit card**. Select text on the canvas and type directly. Select a social icon, article or post to edit that entry. Use the toolbar to add missing elements. Business cards have product numbers, details and quotes. Showcase cards present the portfolio without ordering controls.

In **Themes**, compare the original sample with your own card before choosing. Text, contacts, links and edited lists follow the card. Each design keeps its own images and framing. Older uploads stay with the design active on the first upgrade. Use **Reset to theme** to restore just one image. Switching back restores earlier uploads. Unselected image sets are stored only in the private draft. A release contains the selected set only.

Each [theme](themes) includes a `src/images/slots.json` map for the main cover, secondary image, logo, portrait and footer. The two bakery layouts use the secondary image for the opposite edge of the cover. For each position the matching prompt sits beside its reference file. An optional empty position uses a labelled colour reference. Keep the prompts, dimensions and filenames in sync when editing these assets. The packer inlines [artwork.js](api/vCard/web/artwork.js) and [artwork.css](api/vCard/web/artwork.css) in every rendered theme.

Under **Images**, select a position to download its reference and prompt together or separately. Attach the reference first and your photo second to your chosen image editor. Upload the result and adjust the focus or choose **Show whole image**. No image is automatically sent to an AI provider. Social thumbnails remain platform links.

Under **Colours**, choose a preset or enter a six-digit hex value. The editor keeps `theme_color` per design and card, together with the artwork. **Reset colours** restores the original palette without replacing uploads. **Get image prompts** uses the new palette in the instructions for each position, including the copied text, TXT and ZIP. In Gemini or ChatGPT supply the reference and a photo or written description. Use the original artwork for a logo.

In **Products** or **Showcase**, paste a public YouTube, Instagram, Facebook or LinkedIn post URL or embed into **Post link or embed code**. The editor keeps a recognised URL and discards HTML. YouTube and Facebook video embeds request autoplay. Instagram and LinkedIn use muted inline previews when public media is available. A blocked player can fall back to the preview image or original post. Third-party video bytes are not stored on the server.

The grid shows six matching posts at first. **Load more** appends six and category or platform changes reset the page. Search still covers the full catalogue. Shorts and Reels use two rows, landscape clips use two columns and photos can fill a free cell. When a public Instagram post identifies a single video, the editor can normalise a new `/p/` entry to `/reel/`. A carousel retains its post URL even if it contains videos. Private or unrecognised media keep their original link. Keep the explicit Shorts path when sharing vertical YouTube videos.

## Share a collection

Under **Products** or **Showcase**, pick or type a category on each entry. A subcategory is optional. Posts with no subcategory still appear under their parent and in **All**. Identical subcategory names under different parents stay separate. To rename a group across its posts, select its tab and tap it again, or open **Rename categories & subcategories** in the editor.

After publishing, choose a category and optionally a subcategory. Use the header share button or the one beside the filters. For example, [all Cakes](https://vcard.kallah.in/sample/t002?category=Cakes) and [Chocolate under Cakes](https://vcard.kallah.in/sample/t002?category=Cakes&subcategory=Chocolate) open different views. The global **All** tab restores the full card link. Search, platform, cart and private preview state stay out of the link. The permanent visiting ID and dashboard QR stay unchanged.

Links use the original titles. Share a new link after renaming a group. If a subcategory is missing, its parent opens. If the parent is missing, the full collection opens. [Sample groupings](api/vCard/sample_groups.json) apply to theme examples and new starter records only.

## Local build and tests

Use Python 3.12 and libwebp 1.6.0 to reproduce the 27 December 2026 DEV package. From the repository root, in a virtual environment, run the following commands in a POSIX shell. The build reads only local files. Use a fresh output directory outside this checkout.

```sh
python -m pip install -r studio/requirements.txt
python studio/build.py ../kallah-vcard-dev-build
PYTHONPATH="$PWD/studio/api" \
VCARD_ASSETS="$PWD/../kallah-vcard-dev-build/private/assets" \
VCARD_SCHEMA="$PWD/studio/api/vCard/tests/fixture.ddl" \
python -m unittest vCard.tests.test_vcard
node studio/api/vCard/tests/mosaic.cjs
npm install --prefix ../vcard-test-tools jsdom@26
VCARD_ASSETS="$PWD/../kallah-vcard-dev-build/private/assets" \
NODE_PATH="$PWD/../vcard-test-tools/node_modules" \
node studio/api/vCard/tests/categories.cjs
```

The build checks the local packer and verifies [all 172 output hashes](release.sha256) before keeping the output. These cover 155 assets, 14 runtime files, the PHP handler, DEV marker and domain entry. If the source intentionally changes, review the resulting differences before updating the release manifest and any changed packer hash. Tests run against temporary SQLite databases with a local test issuer. The fixture contains no accounts or keys.

## Hosting boundary

This is a source repository. A push performs no hosting deployment. Serve only the domain entry from the document root. Keep the generated private directory outside it. The API overlay runs with the shared [V05 service](https://github.com/dnatechy/App_api.kallah.in/tree/cb38d93ef28493d1afea360d7180a781264b429f), the existing Admin OTP adapter and the [DEV database migration](https://github.com/mani-baskar/Core_Kallah_Backend/tree/v01/database/v1.1.0/DEV). Compare the shared app factory against the current service before any separate deployment to preserve unrelated routes. The [service notes](api/vCard/README.md) explain DEV behaviour.

Keep secrets, active configuration, customer data, uploads, activation lists, QR exports, caches and backups outside Git. Use only approved examples in themes and previews. No external checkout, live database, customer records or hosting key is needed to reproduce this build.

## Card languages

The shared visitor picker runs in sample, draft, theme comparison and published views of all 21 designs. [languages.json](api/vCard/web/languages.json) defines the display order, native names, search aliases, writing direction and interface text. Keep Tamil, English and Hindi first, then sort by English name. [languages.js](api/vCard/web/languages.js) and [languages.css](api/vCard/web/languages.css) are bundled by the theme packer. No translation service or storage permission is required.

For example, open a sample with `?lang=hi` to start in Hindi. A supported URL language takes priority over the last visitor selection in that browser, then the card default and finally English. An explicit selection updates the preference. The name and company in the card header, footer and default page title use [local phonetic spelling](api/vCard/web/names.js) for Latin or Tamil input. The renderer honours an explicit localized name first. It leaves other scripts as supplied. An automatic spelling can differ from the owner’s preferred spelling. No name is sent to a translation service. Generated spellings do not replace editable text, contact files, links or outgoing messages. Other profile content stays as entered unless the record supplies translated fields. The picker is independent of the languages spoken by the owner. Run `python -m unittest vCard.tests.test_languages` with the environment described above to check the catalogue and generated themes. Node also runs the keyboard, search and persistence tests.

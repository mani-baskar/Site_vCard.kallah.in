# KALLAH VCard · v01

## VCard Studio · DEV

[Website source and build](studio/README.md) · [21 website themes](studio/themes) · [Dashboard and editor](studio/api/vCard/web) · [Gallery](studio/gallery)

`vcard.kallah.in` DEV website-க்கு வேண்டிய மாற்றங்களை இங்கே `studio/` folder-ல் செய்யவும். இந்த repo-விலிருந்தே 21 themes உட்பட முழு DEV build-ஐ உருவாக்கலாம். கீழே உள்ள `templates/` folder பழைய design catalogue-க்கானது. அதில் செய்யும் மாற்றங்கள் Studio-க்கு தானாக வராது.

## Original design catalogue

ஒரு design-க்கு ஒரே ID. முதலில் முழுப் பக்க image உருவாக்கலாம். அதே ID-யைச் சொல்லி பிறகு website கட்டலாம்.

[20 designs · 7 கட்டத் திட்டம்](PLAN.md) · [உருவாக்கிய designs](templates/catalog.json) · [Master JSON](data/master.json)

நான்கு profile வகைகளுக்கும் தலா ஐந்து designs திட்டமிட்டுள்ளோம். Plan வரிசையில் முதலில் `t007` Doctor + YouTuber. இன்னும் உருவாக்காத design-ஐ customer தேர்வு செய்ய முடியாது. புதிய மாற்று design வேண்டுமென்றால் அதற்குத் தனி ID கிடைக்கும்.

## ChatGPT-க்கு இரண்டு வரிகள் போதும்

**புதிய image** · [Image prompt](prompts/image.md)

```text
https://github.com/mani-baskar/Site_vCard.kallah.in/tree/v01
prompts/image.md படித்து plan-ல் அடுத்த design-க்கு ஒரு premium full-page image உருவாக்கி v01-ல் சேமி.
```

**Website** · [Website prompt](prompts/website.md) · உதாரண ID-க்குப் பதிலாக image உருவாக்கும்போது கிடைத்த ID-யைக் கொடுக்கவும்.

```text
https://github.com/mani-baskar/Site_vCard.kallah.in/tree/v01
prompts/website.md படித்து t007 image-க்கு matching website build பண்ணி mobile, tablet, desktop test செய்து v01-ல் சேமி.
```

GitHub write access தேவை. Image கட்டத்தில் website உருவாகாது. Website கட்டத்தில் அதே படமும் profile தகவலும் பயன்படுத்தப்படும். இந்த repo-வில் [AGENTS.md](AGENTS.md) சரியான prompt-ஐத் தேர்வு செய்ய உதவுகிறது.

## Files for one design

| Path | Meaning |
|---|---|
| `data/master.json` | Four profile families, 52 presets, 18 section definitions, 20 design briefs, bilingual labels, sample data, provider rules and the public card schema |
| `templates/catalog.json` | Source of truth for design IDs, status and profession compatibility |
| `templates/t001/reference.png` | Original full-page design. The extension can also be jpg or webp. Use the catalogue's reference value. |
| `templates/t001/A.json` | Only this fictional person or business. Used to review the image and bind the website. |
| `templates/t001/index.html` | Website stage only. Exactly one HTML file with inline CSS, vanilla JS, icons and a copy of the card JSON. |
| `templates/t001/src/images/` | Local runtime artwork for this template. No screenshot of the UI or images shared via parent paths. |

The table illustrates one folder across both stages. The plan assigns IDs t001–t020 without creating placeholder folders. Use the assigned ID, even when working out of order. Additional variants start at t021. The runnable package contains only index.html and its src/images files. The reference and A.json are authoring files.

## Master → one profile → many designs

1. Resolve the input category to a key in `professions` using its ID, alias or Tamil/English title. For example PUBLIC_PERSONALITY + Political Supporter → political_supporter. The selected profession identifies its profile type. A customer's own categories such as Interviews or Birthday cakes are a separate concept.
2. Use only the selected preview_data seed to draft a **fictional** design. For a real customer, an external producer takes approved database values instead. Never fill missing live data from seeds. Collect common_fields once. Give each role a stable id, profile_type, profession_id and title. Company and position are role-specific. Use primary_role_id to choose the leading identity. A Doctor + YouTuber + Influencer can own a single card with three roles.
3. For each role, take the stable union of the profession's ask list and the profile type's ask list. Ask once per key. Put shared values in answers and differing ones in roles[].overrides. Role overrides take priority. Set field_ids to just the populated eligible keys, highlights to their intersection with highlight_first and field_meta to the selected definitions from profession_fields. Merge action_priority and type actions with collection and share. Hide unsupported actions. Never display a seed contact as real.
4. Preserve ordered categories[].item_ids, with one items[] record reusable under several categories. Optional role_ids scopes content. Use text for native entries, link for external destinations and auto or embed for eligible public social content. Show description, facts, price and actions below external posts even if a provider fails. Keep an original link. Recheck translation paths after changing content.
5. Use master.public_card_schema standalone. New drafts use 2.2.0. Existing 2.1.0 records continue to validate without editing their version, HTML or data. Use the tools for extra cross-reference checks. No automatic replacement of an existing assignment.
6. Use `roles.find(r => r.id === primary_role_id).profession_id` to filter catalog.entries by `status === "ready"` and `matches.includes(profession_id)`. Only offer those IDs to the customer. No matches means no finished template yet. Changing the chosen template_id must preserve the customer data. One layout can serve many occupations, including different profile families when actually compatible. One occupation can have five, ten or more matching layouts.
7. A rendering service selects the registered path templates/<id>/index.html. Bind one validated public document into the vcard-data script, escaping < as \u003c. Serve only the approved HTML and necessary assets. Keep design files immutable for other customers. The design tools run offline. See the Studio documentation for the separate DEV runtime.

**Storage boundary.** Customer details, roles, categories, prices, descriptions, social/post URLs, translations and template selections belong to the KALLAH database. Social media stays on its original platform. Studio stores customer uploads privately. The repository holds public template art and fictional examples only. Never commit customer exports, secrets or personal records. No hosting or production changes are part of this workflow.

## Using the 2.2 master

Read `authoring` for selection rules. Look up `template_plan.designs[id]` for the subject, primary and secondary professions, visual composition, focus and interaction. Read the primary family's `section_order` and the relevant entries in `section_library` for bilingual labels, source paths and display rules. These planning objects stay outside A.json. The approved reference governs the website's appearance.

| New optional field | Rule |
|---|---|
| `common.brand_color`, `common.logo_url`, `common.logo_alt` | Use a six-digit hex colour and include alt text with a logo |
| `common.review_url`, role action `review` | Link to the supplied review destination |
| `categories[].section` | Route a collection to showcase, media, highlights, achievements, gallery, testimonials, events or documents |
| `items[].image_url` and `image_alt` | Supply both for external artwork. Additional item kinds include photo, testimonial, achievement and notice |
| `items[].event` | For kind event, give starts_at with timezone, optional ends_at, venue and map_url. Keep publication dates separate |

Preserve all approved public data when switching compatible templates. A new field in the contract does not automatically upgrade an existing HTML renderer. Use HTTPS links for external resources.

## Maintainer commands

Python 3.10+ with `python3 -m pip install -r requirements.txt`. For browser checks use `python3 -m playwright install chromium` or pass `--browser <executable-path>` to visual.py for an installed Chromium. Run from the repo root. Scratch paths below are examples.

```sh
python3 tools/vcard.py check
python3 tools/vcard.py plan
python3 tools/vcard.py plan t007
python3 tools/vcard.py match "Travel Vlogger"
python3 tools/vcard.py match "Travel Vlogger" --include-references
python3 tools/vcard.py draft doctor /tmp/consult.json --plan t007
# Tailor the draft, generate and inspect the full image before registering.
python3 tools/vcard.py add /tmp/consult.json /tmp/consult.png --plan t007 --style "Practice hours, clinic selector, education series"
# After building the actual site, substitute the registered ID.
python3 tools/visual.py t007 /tmp/t007-review
# Inspect those screenshots, exercise interactions and fix issues first.
python3 tools/vcard.py finish t007
python3 tools/vcard.py check
python3 -m unittest discover -s tools
```

Use the same `--plan` value on draft and add. Both default to `extra` outside t001–t020. To add a secondary role use `--also influencer` on draft. Planned secondary roles are included automatically. Add the appropriate secondary facts, answers, categories and translations before registration. Only one person's seed content is imported.

A draft does not reserve an ID. Refresh v01 before registering. `add` appends a reference. Use `finish` once after a browser review to mark it ready. Change matches only after compatibility testing. The checker verifies JSON, plan references, local assets and inline data. Visual fidelity and interaction behaviour require a browser review.

## Existing references

[Six original HTML files](references/legacy/) are preserved byte-for-byte from [8263ad5](https://github.com/mani-baskar/Site_vCard.kallah.in/commit/8263ad503d8e29ad286e6f1e77fbf3716c97fb5b). Their 14 local image paths were missing from that commit. Treat them as style references, excluded from ready matches. The original src/Images path casing is retained only there.

| Original | Missing asset names under src/Images |
|---|---|
| template_1 | person-female.jpg |
| template_2 | template_2/{meera-miles.png, meera-nila.png} |
| template_3 | template_3/{cover-hills.svg, portrait-kavin.svg, dest-kollimalai.svg, dest-dhanushkodi.svg, dest-chettinad.svg, dest-valparai.svg, dest-pichavaram.svg} |
| template_4 | template_4/kavin-maran.png |
| template_5 | template_5/kavin-selvan.webp |
| template_6 | template_6/{nila.webp, bus.webp} |

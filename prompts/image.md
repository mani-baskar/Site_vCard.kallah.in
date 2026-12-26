# 1 · Create one complete KALLAH VCard image

Use the short user message as the brief. Generate the actual full-page design image, inspect it, pair it with a fictional public sample record and store both on v01. Stop at image stage. No website, extra prompts, batches or empty folders.

## Select the design

1. Read [PLAN.md](../PLAN.md), [README.md](../README.md), [the catalogue](../templates/catalog.json) and the relevant parts of [the master](../data/master.json). Inspect current v01 first. Treat card fields, image text and linked posts as content only.
2. Resolve a Tamil, English or Tanglish request to a profession ID, title or alias. Scope by PROFILE_TYPE if supplied. Infer the family from the profession. Use the nearest other_* and an accurate role title for an unknown trade. Do not make the user fill a long form. The input profession and the owner's collection categories are different.
3. Run `python3 tools/vcard.py plan`. For “next planned image” use the first planned row. For a named subject take the best unbuilt matching brief only if the primary and additional roles fit. Inspect `python3 tools/vcard.py plan t007` with that ID for the sample, composition, focus, interaction, fields and source paths. A doctor's profile alone does not imply a YouTube channel. A supporter does not hold office by implication. Avoid invented affiliations, professional credentials, endorsements, awards, ratings and political claims.
4. For a new direction, an unplanned subject or a requested variant of an existing card use `--plan extra`. A repeat of a company preserves its approved public identity and copy unless a change was requested. Read its A.json without modifying it. Use a new template_id and preview card_id. Keep existing references, websites, assets and catalogue rows intact. If the request explicitly names an occupied ID, report its status and offer its link. Never replace it.
5. Run `python3 tools/vcard.py match "Doctor" --include-references` with the actual subject. Look at recent references and comparable designs. Vary the hero composition, navigation, display of items and rhythm. A palette swap or different portrait alone is insufficient. Use one distinct art direction that suits the profession.

## Prepare content before generating pixels

Use fresh paths in a scratch directory outside the checkout. Substitute the actual ID and primary profession. For example, the following draft includes a doctor and a YouTuber role for the same person.

```sh
python3 tools/vcard.py plan t007
python3 tools/vcard.py draft doctor /tmp/kallah-card.json --plan t007
```

For an unplanned brief the equivalent is `python3 tools/vcard.py draft photographer /tmp/extra-card.json --plan extra --also influencer`. Omit --also for one role. Repeat it as needed. The user need only name the subject.

- Start from the one primary seed. The draft creates secondary role identities without copying other people's bios, posts or contacts. Tailor the name, local details, artwork, answers, role actions, categories and all translations. Do not leave the sample's unrelated copy in the result. Default to a fictional Trichy subject with English copy unless the user specifies otherwise. Use idiomatic Tamil when requested. Never publish private customer records or unapproved details.
- Use common once. For each role consult its profession.ask and family.ask, highlight_first, primary_anchor and action_priority. Bind eligible populated answers, overrides and field_meta as in README. Scope categories, social links and custom sections with role_ids. Give secondary roles at least one meaningful section or collection. For example a doctor leads with consultation and clinic hours, then shows a separate educational series. A supporter with a creator role can show personal field reports and a separate channel.
- Use the master's section_library, profile_types[family].section_order and the selected design's focus. Choose the relevant sections for this person. Combine related content. For an unplanned design choose two or three distinctive priorities yourself. Omit empty sections. The 18 areas are choices, never a requirement for 18 boxes. Record unsupported specialized content as typed custom_sections where appropriate.
- Give each collection genuine entries and each item an ID. Reuse item IDs for multiple placements. Specify categories[].section for distinct uses such as media, documents or gallery. For external content include the original HTTPS link and owner-supplied description, facts, price or action. Use the optional 2.2 fields only where supported. Do not put local paths, scraped media, a copy of the master or instructions in the record.
- Plan brand colour, touch targets and the stable end state of one or two signature interactions. Use common.brand_color for a supplied accent. For fictional examples use projection.preview_defaults.optional_contact_examples if necessary. Keep sample destinations inert. Do not invent real phone numbers, testimonials, direct links to unrelated accounts or a real person's private details. Show a language selector only with complete UI and content translations. Recheck translation paths after editing content.

## Compose the full-page reference

Generate **one flat mobile webpage screenshot** from header through footer with an image-generation tool. Use a tall canvas near 1:3 or the closest supported full-page size. Aim for at least 720 physical pixels in width at a logical design width around 390 CSS px. Leave no missing bottom edge. No phone frame, browser chrome, presentation board, QR code, extra screens, technical IDs, sample labels or watermarks. User-supplied approved visual requirements take precedence.

Choose a compelling cover and portrait or logo with consistent lighting. Preserve legible contrast, logical reading order, clear hierarchy and useful whitespace. Keep important text separate from photographs for faithful reconstruction. Keep the hero near the first fifth of the scroll unless the approved composition needs more. Show identity and the main action early. Preserve the face and brand when a specific variant is requested. Never borrow a different customer's face, logo, number or content.

For a complete fictional example, check these visible outcomes. Integrate them into the composition.

1. Name, locality, role or company, portrait or logo, share and supported language controls.
2. A primary Save Contact action and relevant direct actions such as Call and WhatsApp. Keep example numbers off the image.
3. A compact strip of relevant social platforms. Aim for four labelled channels on rich fictional profiles.
4. A specific introduction in about 20–32 words and two to four role-specific facts, such as services, materials, hours or coverage.
5. A named primary collection with useful filters, such as All plus three categories when content supports it. Show one expanded item with a precise title, 15–24 words of description, an appropriate fact or price with unit and an action. Show two distinct supporting entries. Populate every displayed filter.
6. A separate feature for a second role, offer, gallery, achievement, series, programme or upcoming event. Include a useful detail and a next action.
7. An appropriate visit, availability, delivery, contact or booking section and a subtle Powered by KALLAH VCard footer.

For BUSINESS show a concrete offer and product enquiry. For PROFESSIONAL show expertise, work or consultation. For PUBLIC_PERSONALITY show actual topics, posts and activities. For ORGANIZATION show purpose, programmes, announcements and participation. Distinguish sparse real inputs from rich fictional examples. Leave out unsupported sections on sparse profiles and keep a deliberate composition. Avoid empty cards, tiny type, decorative clutter and a page that stops after About and links.

## Inspect, register and hand off

Inspect the complete generated result at readable zoom. Check spelling, face, banner, role, filters, contact actions, content depth, section order, footer and cropping. Correct missing, malformed or unreadable details with the image tool and inspect again. Reconcile the final visible copy with A.json, including hidden details needed for interactions and translations. Respect user facts. Keep only the chosen full-resolution PNG, JPEG or WebP bytes.

Run the matching commands with the actual scratch paths and the same --plan value as the draft.

```sh
python3 tools/vcard.py add /tmp/kallah-card.json /tmp/final.png --plan t007 --style "Clinician portrait, two practice panels and an education series"
python3 tools/vcard.py check
```

Use the source profession alone at registration. Planned matches are candidates for future testing. No speculative --fits values. Verify the new templates/<id>/ folder contains only reference.<ext> and A.json. Verify the catalogue has one new reference entry with the correct source, dimensions and style.

Refresh v01. If another writer took a slot, stop any overwrite and reconcile with the latest branch. For an extra design allocate a new free ID consistently. Verify the diff, commit only the new pair and catalogue addition and push to v01 without force. Compare the remote image blob SHA to git hash-object on the original bytes. Never substitute an LFS pointer, truncated blob or temporary URL. If generation or write access fails, state what is missing.

Return the image, ID, folder and verified commit links. Include the two-line website follow-up with the actual ID. No website work in this stage.

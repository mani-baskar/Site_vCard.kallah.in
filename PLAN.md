# KALLAH VCard · v01 design plan

ஒரு நபர் அல்லது நிறுவனத்துக்கு ஒரே public card. ஒரே தகவலைப் பல வடிவங்களில் பார்க்கலாம். ஒவ்வொரு profession-க்கும் குறைந்தது ஐந்து **சோதிக்கப்பட்ட** templates வழங்குவதே இலக்கு.

[Master data](data/master.json) · [Actual catalogue](templates/catalog.json) · [Image](prompts/image.md) · [Website](prompts/website.md)

## Delivery

| Phase | Work | Completion rule | Status |
|---|---|---|---|
| 1 | Review the 52 presets, shared fields, multiple roles and section requirements | All four families have an order for 18 optional or required areas. New and existing records validate. | Complete |
| 2 | Align both prompts with the master and plan | Two entry points, a single design ID, reference fidelity, responsive review and clear handoff checks | Complete |
| 3 | Create the remaining 17 images, one request at a time | A reviewed full-page reference and matching fictional A.json per design | Pending |
| 4 | Build the approved websites | Standalone index.html and local src/images, reviewed on phone, tablet and desktop | Pending |
| 5 | Test a different customer record for each proposed match | At least five distinct verified ready options per profession across all families | Pending |
| 6 | Build the selection gallery | Filter by primary profession, preview accurate data, preserve selection and support multi-role cards | Pending |
| 7 | Bind the KALLAH database | Validate the public projection, exclude private data, resolve the selected site and external media | Pending |

At the start of this plan [t001](templates/t001/) and [t003](templates/t003/) were image references. [t002](templates/t002/) already had a website. Keep these folders and their catalogue records intact during planning. See the catalogue for current progress. A planned row below does not create a folder, publish a match or authorize bulk generation.

## 20 designs · five per family

| ID | Concept | Sample | Distinctive experience |
|---|---|---|---|
| **Business** | | | |
| t001 | Royal Boutique | Saree boutique | Fashion cover and fabric swatches |
| t002 | Artisan Store | Bakery | Centred brand, menu tabs and product enquiry |
| t003 | Retro Pop | Same bakery | Illustrated trim, playful lettering and paired tiles |
| t004 | Modern Marketplace | Restaurant | Searchable category rail and dish details |
| t005 | Luxury Showroom | Jewellery | Photographic spreads and a swipeable showcase |
| **Professional** | | | |
| t006 | Executive Profile | Auditor | Portrait, credentials and service index |
| t007 | Expert Consultation | Doctor + YouTuber | Clinic hours, appointments and educational videos |
| t008 | Creative Portfolio | Wedding photographer | Photo essay, projects and packages |
| t009 | Professional Journey | Engineer | Career timeline, projects and documents |
| t010 | Modern Personal Brand | DnA Techy Solutions representative | Modular professional profile, solutions and demo enquiry |
| **Public personality** | | | |
| t011 | Celebrity Cover | Artist | Portrait cover, credits and showreel |
| t012 | Social Universe | Influencer | Channel shortcuts and filterable media grid |
| t013 | Digital Magazine | Journalist | Lead story, interviews and articles |
| t014 | Public Leadership | Political supporter + influencer | Personal capacity, field reports and community events |
| t015 | Creator Studio | Travel vlogger | Featured episode and playlists |
| **Organization** | | | |
| t016 | Institutional Classic | College | Departments, campus and prospectus |
| t017 | Community Connect | Association | Member bulletin, activities and registration |
| t018 | Education Hub | School | Learning stages, facilities and admissions |
| t019 | Heritage & Culture | Temple | Architecture, visiting hours and festival calendar |
| t020 | Impact Foundation | NGO or trust | Projects, documented impact and volunteering |

**First wave** · t007 → t014 → t005 → t018 → t008 → t004 → t010 → t020 → t015 → t019. This deliberately tests contrasting content early. Follow with the remaining unbuilt concepts in numeric order. Use `python3 tools/vcard.py plan` for status in that order, or `python3 tools/vcard.py plan t007` for the brief, field keys and section sources. A specific request takes priority over this queue.

Planning IDs are stable even when created out of order. Use the same `--plan t007` argument for draft and add. For an extra design or a variant use `--plan extra` in both commands to allocate beyond the planned range. Neither draft nor plan reserves an ID. Recheck the latest branch before adding. Never overwrite an occupied ID. For t010 use only approved brand facts and public material. Keep private personal information out of the public samples.

## What goes on a card

The source of truth is `section_library` in the master. Start with the primary family's `section_order`, adjust emphasis using the concept's `focus`, then include populated secondary roles. These areas can share space. Omit unsupported controls and empty groups.

| Areas | Use |
|---|---|
| Identity · Quick contact · Social · Language | Banner, logo or portrait, Save Contact, call, WhatsApp, share, platform profiles and complete translations |
| Introduction · Experience · Achievements | About, mission, qualifications, skills, track record and supported milestones |
| Showcase · Collections · Highlights | Products, services, programmes, portfolios, price and unit, owner categories, offers and notices |
| Media · Gallery · Testimonials | Original post links, optional official embeds, photos, approved feedback and review link |
| Enquiry · Events · Location | Product-specific messages, booking or membership links, schedules, branches, hours and directions |
| Documents · Custom | Catalogue, menu, résumé, price list, owner articles, timelines, rows or accordions |

Use brand accents and accessible touch targets. Choose meaningful interactions such as a swipeable gallery, a sticky contact bar, a product sheet, section reveals or subtle animated icons. Provide keyboard equivalents, respect reduced motion and keep the page usable with sparse or extensive content. Use one responsive HTML file with embedded CSS, JavaScript and a single projected record. The design package may include local demonstration artwork. Customer images and videos stay at their source. Store approved customer data, categories, descriptions, media links and template selection in the database.

## Compatibility tests planned for phase 5

These are candidates for testing only. A design can work across families. Jewellery uses the retail preset with a precise customer title. A multi-role profile must retain each role's specific actions, contacts and content without mixing them.

| Sample | Candidate design IDs |
|---|---|
| Bakery | t001, t002, t003, t004, t005 |
| Jewellery | t001, t002, t004, t005, t008 |
| Doctor | t006, t007, t009, t010, t013 |
| Doctor + YouTuber | t006, t007, t009, t010, t012, t013, t015 |
| Photographer | t005, t006, t008, t010, t011, t012 |
| Political officeholder | t006, t009, t011, t013, t014, t017 |
| Influencer | t008, t010, t011, t012, t013, t015 |
| School | t016, t017, t018, t019, t020 |

For each of the 52 presets, first try the five family designs. Try cross-family alternatives where the content fits. Change only the binding in a private copy. Exercise short and long content, multiple roles, translations, absent artwork, expired items and provider failure. Verify identity, interactions, keyboard access and responsive screenshots. Only validated matches on ready records count. Record gaps honestly and improve the layouts when a profession has fewer than five options. Never fill a quota by copying this table into the catalogue.

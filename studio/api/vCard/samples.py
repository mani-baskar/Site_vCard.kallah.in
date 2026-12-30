"""Demo-only sections. These examples never populate a purchased or published card."""
from .catalogue import CAP
from .model import PRICES


def offers():
    # Proposed regular prices are illustrative in DEV. Only PRICES enters a bill.
    choices = [
        ('connect', 2, 349, 'Basic visiting card with contact details, profile links, directions and QR.'),
        ('showcase', 1, 599, 'Everything in Connect plus social embeds, articles, a map, callbacks and 150 products with search and filters.'),
        ('business', 1, 999, 'Everything in Showcase with 500 products and a WhatsApp or email quote cart.'),
    ]
    return {k:dict(years=y,price=PRICES[k][y],regular=r,cap=CAP[k],copy=s) for k,y,r,s in choices}


# Two entries share real post categories in every template.
BAKERY = ('Butter croissants','120','Chocolate cake slice','95','Counter pickup',
          'Pick a collection time for your morning order.','Custom cakes','Send your flavour, guest count and event date.')
EXAMPLES = [
    ('Bridal silk selection','6890','Handloom cotton saree','1490','Bridal styling','Match your sari to the occasion and jewellery.','Blouse fitting','Bring a reference blouse for measurements.'),
    BAKERY, BAKERY,
    ('Ghee roast dosa','95','Mini idli bowl','60','Morning pickup','Choose a pickup time for hot tiffin.','Event breakfast','Tell us the date, menu and number of guests.'),
    ('Antique drop earrings','3200','Bangle pair','5400','Custom designs','Bring a sketch or photo to the design desk.','Resizing','Book a fitting for rings or bangles.'),
    ('Audit preparation call','','Monthly bookkeeping','','Record review','Bring your list of outstanding records.','Bookkeeping setup','Organise bills and receipts by month.'),
    ('Sleep consultation','','Nutrition appointment','','Clinic appointments','Choose a convenient time for your visit.','Follow-up visits','Mention your previous appointment when booking.'),
    ('Wedding photo package','28000','Studio portrait','2500','Event coverage','Share the date, venue and number of guests.','Album design','Select favourites for a custom album.'),
    ('Home design consultation','','Site inspection','','Space planning','Discuss floor plans and natural light.','Site visits','Share the plot location and preferred date.'),
    ('POS walkthrough','','Custom app prototype','','Software demos','See a sample sale and stock update.','Product planning','Map the work your team does every day.'),
    ('Acoustic set','','Studio session','','Live shows','Tell us the venue, occasion and audience size.','Studio bookings','Choose a date and a recording format.'),
    ('Saree draping session','1200','Dupatta styling','700','Personal styling','Plan a look for your next event.','Wardrobe edit','Find new combinations in your existing wardrobe.'),
    ('City photo essay','','Market field report','','Story submissions','Send a local story idea with the location.','Editorial visits','Request coverage of an upcoming event.'),
    ('Transit feedback session','','Market walk','','Community meetings','Suggest a neighbourhood topic.','Volunteer desk','Choose a ward and a time to help.'),
    ('Rail travel guide','299','Coastal photo walk','850','Trip planning','Share the route and number of travellers.','Photo walks','Meet at the starting point before sunrise.'),
    ('Science lab visit','','Arts open day','','Campus tours','Choose a department to explore.','Admissions desk','Bring your course and application questions.'),
    ('Weekend group ride','250','Cycle tune-up','550','Group rides','Ask for the distance and meeting point.','Bike checks','Book a maintenance slot before your next ride.'),
    ('Early years visit','','Primary classroom tour','','School tours','Meet a teacher and see the classrooms.','Parent meetings','Choose a convenient weekday slot.'),
    ('Srirangam heritage walk','','Thanjavur history guide','','Heritage tours','Choose a language and group size.','Visitor information','Ask about entry timings and directions.'),
    ('Library starter kit','','Art workshop','','Book drives','Tell us the reading level and number of books.','Volunteering','Choose a weekend activity.'),
    BAKERY,
]


def enrich(record):
    example = EXAMPLES[int(record['template_id'][1:])-1]
    first, price, second, rate, service, details, next_service, next_details = example
    bakery = example == BAKERY
    record['demo_plans'] = offers()
    groups = [g for g in record['categories'] if g['id']!='all']
    products = []
    for i,(name,amount) in enumerate(((first,price),(second,rate))):
        group = groups[i % len(groups)]
        if bakery:
            group = next(g for g in groups if g['title'] == ('Pastries','Cakes')[i])
        sub = group.get('subcategories') or []
        products.append(dict(
            sku=('CR01','CF02')[i] if bakery else 'P00'+str(i+1),name=name,
            category=group['title'],subcategory=sub[0]['title'] if sub else '',
            price=amount, badge=('Bestseller' if amount else 'Featured') if not i else 'New',
            mrp='140' if bakery and not i else '',
            sampleArt=('accent' if record['template_id'] in ('t002','t021') else 'banner') if i else 'banner',
            variants=[dict(name='Single',price='120'),dict(name='Box of 4',price='440')] if bakery and not i else []))
    common=record['common']
    common.update(
        callback=True, products=products,
        offer='Free pickup at our Thillai Nagar counter' if bakery else service+' · Enquiries welcome',
        week=[dict(start='07:00' if bakery else '09:00',end='21:00' if bakery else '18:00')
              for _ in range(7 if bakery else 6)] + ([] if bakery else [dict(start='',end='')]),
        services=[dict(title=service,details=details),dict(title=next_service,details=next_details)],
        faq=[dict(title='How can I arrange a visit?',details='Check our hours and request a callback to confirm a time.'),
             dict(title='What should I include in my enquiry?',details=next_details)],
        demo_note=dict(title='Planning your visit',text=details+' '+next_details+' Check the map below for directions.'))
    if not common.get('about'):
        common['about']=service+' and '+next_service.lower()+' in '+common['location']+'.'
    record['outbound']['allow_unaddressed_preview']=True

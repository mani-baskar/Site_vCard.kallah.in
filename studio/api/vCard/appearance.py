"""Theme colour is owned by the current card and design. Original assets stay immutable."""
import re
from .model import check


def colour(value):
    check(isinstance(value, str) and (not value or re.fullmatch(r'#[a-fA-F0-9]{6}', value)), 'COLOUR')
    return value.lower()


def rgb(code):
    return tuple(bytes.fromhex(code[1:]))


def luminance(code):
    def linear(x):
        return x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4
    return sum(w * linear(c / 255) for w, c in zip((.2126, .7152, .0722), rgb(code)))


def palette(base):
    base = colour(base)
    check(base, 'COLOUR')
    def mix(target, amount):
        return '#' + bytes(round(c * (1 - amount) + target * amount) for c in rgb(base)).hex()
    # Pick the more legible foreground. The footer and filter buttons always use light type.
    light = luminance(base) > .179
    deep = mix(0, .62) if light else mix(0, .18)
    ink = mix(0, .80)
    peach = mix(255, .76 if light else .79)
    return dict(bg=base, fg='#000000' if light else '#ffffff', paper=mix(255, .953),
                green=deep, footer=deep, ink=ink, peach=peach, cream='#ffffff',
                button=deep if light else peach, buttonInk='#ffffff' if light else ink,
                trim=mix(0, .20) if light else mix(255, .25))


# Preserve the layout and decorative motifs of each design.
DETAILS = {
    't001': '.family:before,#card .family:after{background:var(--fg)}#card .menu-title:after{border-color:var(--green)}',
    't004': 'header{background-image:linear-gradient(100deg,var(--bg) 40%,var(--trim))}#card .fact:before{background:var(--green)}',
    't005': 'header{background-image:radial-gradient(ellipse at 100% 0,var(--trim),var(--bg) 66%)}',
    't006': '.menu-title:before{background:var(--green)}',
    't007': '.menu-title:before{background:var(--green);color:white}',
    't009': 'header{background-image:linear-gradient(color-mix(in srgb,var(--fg) 6%,transparent) 1px,transparent 1px),linear-gradient(90deg,color-mix(in srgb,var(--fg) 6%,transparent) 1px,transparent 1px);background-size:34px 34px}#card .profile-story{border-color:var(--green)}',
    't010': 'header{background-image:linear-gradient(120deg,var(--bg) 40%,var(--trim))}#card .identity .company{background:var(--button);color:var(--buttonInk)}#card .menu-title{box-shadow:inset 0 -.28em var(--peach)}',
    't012': '.highlights .fact{background:var(--peach)}',
    't013': 'header{background-image:repeating-linear-gradient(0deg,var(--bg),var(--bg) 2px,color-mix(in srgb,var(--bg) 92%,var(--trim)) 3px)}',
    't014': '.tabs .tab[aria-pressed=true]{background:var(--peach);color:var(--ink)}',
    't015': 'header:not(.custom-cover) .landscape:after{background:linear-gradient(270deg,var(--bg),color-mix(in srgb,var(--bg) 84%,transparent) 40%,transparent 75%)}',
    't017': 'header{background-image:linear-gradient(110deg,var(--bg) 40%,var(--trim))}#card .tabs{background:var(--peach)}#card .tabs .tab[aria-pressed=true],#card .menu-title:before{background:var(--green);color:white}',
    't018': '.menu-title{box-shadow:inset 0 -.38em var(--peach)}#card .fact:nth-child(n):before{background:var(--green)}',
    't020': '.menu-title:after{background:var(--green)}',
}


def stylesheet(theme, base):
    if not base:
        return ''
    p = palette(base)
    variables = ''.join('--'+k+':'+v+';' for k,v in p.items())
    css = ':root{' + variables + '}#card header{--button:'+p['button']+';--buttonInk:'+p['buttonInk']+';}'
    css += """
body{background:var(--paper);color:var(--ink)}
#card header{background:var(--bg);color:var(--fg);border-color:var(--trim)}
#card .wide-cover h1,#card .identity .company,#card .identity .byline .role,#card .identity .local,#card .identity .family{color:var(--fg);border-color:var(--fg)}
#card .menu-title,#card .menu-title .wheat{border-color:var(--green);color:var(--green)}
#card .tab[aria-pressed=true]:after{background:var(--green)}
#card footer,#card .credit{color:var(--cream);border-color:var(--peach)}
#card .reach .btn.primary{background:var(--peach);color:var(--ink)}
"""
    if theme in ('t002','t021'):
        # The stock bakery line drawing is orange. Preserve all uploaded logos.
        tone = 'brightness(0)' if p['fg']=='#000000' else 'brightness(0) invert(1)'
        css += '#card header .emblem[src^="data:image/svg+xml"]{filter:'+tone+'}'
        css += '@media(max-width:680px){#card header.paired .identity{max-width:68%}}'
    if theme in DETAILS:
        css += '#card ' + DETAILS[theme]
    return css


def adapt(theme, guides, base):
    """Shared by the inline preview, TXT, clipboard and ZIP."""
    if not base:
        return guides
    p = palette(base)
    result = {}
    for key, original in guides.items():
        slot = original.copy()
        surface = 'footer' if key=='footer_url' else (
            'paper' if key=='accent_url' and theme not in ('t002','t021') else 'bg')
        placement = re.sub(r'dark teal|soft pink|teal|cobalt', p[surface], slot['placement'])
        slot['placement'] = placement
        logo = key=='logo_url'
        instructions = ('Keep the exact uploaded mark, lettering, spacing, original colours and transparent edges. '
                        'Do not invent or redraw a logo. Ask for the original file if missing.' if logo else
                        'If I supply a photo, use that as the subject. Preserve likeness, skin tone, natural texture, '
                        'proportions, logos and actual product colours. Only adjust the framing, background and lighting. '
                        'If I provide a description instead of my photo, create a realistic new subject from that description. '
                        'Ask for a photo or description if neither is supplied.')
        slot['text'] = '\n'.join((
            f"Create a {slot['label'].lower()} image for KALLAH VCard {theme}.",
            'Use the first attachment for layout, scale and lighting only. Ignore its old background colours. '
            'My next photo or written brief defines the subject. Do not copy the sample subject.',
            f"My selected theme is {p['bg']}. Match the background edge to {p[surface]} where this image sits. "
            f"Header {p['bg']}, heading text {p['fg']}, page {p['paper']}, accent {p['button']}, footer {p['footer']}. "
            'Keep the palette in the surroundings. Do not tint the subject or bake in site text.',
            placement, instructions,
            f"Return only one {slot['width']} × {slot['height']} px PNG or WebP. Preserve transparency. "
            'No UI, added text, watermarks or mockups.'))
        result[key]=slot
    return result

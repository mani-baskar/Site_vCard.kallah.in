"""One lossless PNG renderer for approved templates, proofs and batch items."""
import io
import math
import re
import struct
import sys
from pathlib import Path
from urllib.parse import urlsplit

# The shared host runs multiple environments in one Python installation.
# Only the private DEV overlay can opt into its own pinned wheels.
_dependencies = Path.home() / "private/kallah-vcard-dev/print-python-v1"
if _dependencies.is_dir() and str(_dependencies) not in sys.path:
    sys.path.insert(0, str(_dependencies))

import qrcode
import zxingcpp
from PIL import Image, ImageColor, ImageChops, ImageDraw, UnidentifiedImageError
from PIL.PngImagePlugin import PngInfo

from ..model import check, Denied, text

MAX_BYTES = 20 * 1024 * 1024
MAX_PIXELS = 16000000


def website(raw):
    url = text({"url": raw}, "url", 1024)
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").encode("idna").decode("ascii")
        check(parts.scheme in ("https", "http") and parts.port != 0 and not parts.username
              and not parts.password and "@" not in parts.netloc and len(host) <= 253
              and re.fullmatch(r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z0-9-]{1,63}", host)
              and not re.search(r'[\s\\<>"\x00-\x1f\x7f]', url)
              and not re.search(r"%(?![0-9a-fA-F]{2})", url) and len(url.encode()) <= 1024, "PRINT_URL")
    except (ValueError, UnicodeError):
        raise Denied("PRINT_URL") from None
    return url


def symbol(url):
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_Q, border=0, box_size=1)
    qr.add_data(website(url).encode("utf-8"), optimize=0)
    qr.make(fit=True)
    return ["".join("1" if cell else "0" for cell in row) for row in qr.get_matrix()]


def load_png(data):
    # Fail closed for animation and 16-bit inputs instead of silently reducing depth.
    check(33 <= len(data) <= MAX_BYTES and data[:8] == b"\x89PNG\r\n\x1a\n"
          and data[12:16] == b"IHDR" and data[24] <= 8 and data.endswith(b"IEND\xaeB\x60\x82"), "PRINT_PNG")
    width, height = struct.unpack(">II", data[16:24])
    check(min(width, height) >= 100 and max(width, height) <= 10000 and width * height <= MAX_PIXELS, "PRINT_PNG")
    try:
        with Image.open(io.BytesIO(data), formats=["PNG"]) as src:
            src.verify()
        with Image.open(io.BytesIO(data), formats=["PNG"]) as src:
            check(not getattr(src, "is_animated", False) and src.size == (width, height), "PRINT_PNG")
            return src.convert("RGBA")
    except (OSError, ValueError, SyntaxError, UnidentifiedImageError, Image.DecompressionBombError):
        raise Denied("PRINT_PNG") from None


def number(v, lo, hi):
    check(type(v) in (int, float) and lo <= v <= hi, "PRINT_GEOMETRY")
    return float(v)


def placement(raw, width, height):
    check(isinstance(raw, dict), "PRINT_GEOMETRY")
    points = raw.get("corners")
    check(isinstance(points, list) and len(points) == 4, "PRINT_GEOMETRY")
    corners = []
    for point in points:
        check(isinstance(point, list) and len(point) == 2, "PRINT_GEOMETRY")
        corners.append([number(x, 0, 1) for x in point])
    pixels = [(x*width, y*height) for x,y in corners]
    for i, (x,y) in enumerate(pixels):
        a,b = pixels[(i+1)%4]
        c,d = pixels[(i+2)%4]
        check((a-x)*(d-b)-(b-y)*(c-a) > 1, "PRINT_GEOMETRY")
    xs,ys = zip(*corners)
    start, end = [min(xs), min(ys)], [max(xs), max(ys)]
    margin = raw.get("margin")
    check(type(margin) is int and 0 <= margin <= 24, "PRINT_MARGIN")
    colors = {}
    for key in ("foreground","background"):
        v = text(raw, key, 7)
        check(re.fullmatch("#[a-fA-F0-9]{6}",v), "PRINT_COLOR")
        colors[key] = v.lower()
    check(type(raw.get("transparent")) is bool, "PRINT_COLOR")
    result=dict(x=start[0], y=start[1], start=start, end=end, width=end[0]-start[0],
                height=end[1]-start[1], corners=corners, scale=number(raw.get("scale"), .01, 100),
                rotation=number(raw.get("rotation"), -360, 360), margin=margin,
                transparent=raw["transparent"], **colors)
    if "frost" in raw:
        f=raw["frost"]
        check(isinstance(f,dict),"PRINT_GEOMETRY")
        frame=f.get("frame")
        check(isinstance(frame,list) and len(frame)==4,"PRINT_GEOMETRY")
        l,t,r,b=[number(v,0,1) for v in frame]
        check((r-l)*width>=2 and (b-t)*height>=2,"PRINT_GEOMETRY")
        check(type(f.get("diamond")) is bool and type(f.get("auto")) is bool,"PRINT_GEOMETRY")
        check(f.get("shade") in ("near","tint","safe","custom"),"PRINT_COLOR")
        result["frost"]=dict(frame=[l,t,r,b],diamond=f["diamond"],auto=f["auto"],
                             shade=f["shade"],opacity=number(f.get("opacity"),0,100),
                             zoom=number(f.get("zoom"),50,200))
        # Only new placements opt into white ink. Existing JSON is replayable.
        if "underbase" in f:
            check(type(f["underbase"]) is bool,"PRINT_COLOR")
            result["frost"]["underbase"]=f["underbase"]
    return result


def inverse_map(points, size):
    # Solve the eight coefficients of the inverse homography used by Pillow.
    rows = []
    for (x,y),(u,v) in zip(points, [(0,0),(size,0),(size,size),(0,size)]):
        rows += [[x,y,1,0,0,0,-x*u,-y*u,u], [0,0,0,x,y,1,-x*v,-y*v,v]]
    for i in range(8):
        pivot = max(range(i,8), key=lambda k:abs(rows[k][i]))
        rows[pivot],rows[i] = rows[i],rows[pivot]
        div = rows[i][i]
        check(abs(div)>1e-10, "PRINT_GEOMETRY")
        rows[i] = [n/div for n in rows[i]]
        for j in range(8):
            if i != j:
                rows[j] = [n-rows[j][i]*z for n,z in zip(rows[j],rows[i])]
    return tuple(row[-1] for row in rows)


def png(img):
    out=io.BytesIO()
    meta={k:img.info[k] for k in ("icc_profile","dpi") if img.info.get(k)}
    chunks=PngInfo()
    if "srgb" in img.info and "icc_profile" not in meta:
        chunks.add(b"sRGB",bytes([img.info["srgb"]]))
    if "gamma" in img.info:
        chunks.add(b"gAMA",struct.pack(">I",round(img.info["gamma"]*100000)))
    if "chromaticity" in img.info:
        chunks.add(b"cHRM",struct.pack(">8I",*(round(v*100000) for v in img.info["chromaticity"])))
    img.save(out, format="PNG", compress_level=4, pnginfo=chunks, **meta)
    return out.getvalue()


def _frosted_art(img, layer, pos, spec):
    """Composite a fixed aperture and a movable code behind the original art."""
    f=spec["frost"]
    l,t,r,b=[round(v*img.size[i%2]) for i,v in enumerate(f["frame"])]
    w,h=r-l,b-t
    cx,cy=(l+r)/2,(t+b)/2
    def shape(draw,box,fill):
        x1,y1,x2,y2=box
        if f["diamond"]:
            draw.polygon([(cx,y1),(x2-1,cy),(cx,y2-1),(x1,cy)],fill=fill)
        else:
            draw.rectangle((x1,y1,x2-1,y2-1),fill=fill)
    # Only near-white pixels inside the opening can be cleared. Cutting the
    # artwork and scaling the backing are independent of the QR transform.
    frame=Image.new("L",img.size,0)
    shape(ImageDraw.Draw(frame),(l,t,r,b),255)
    crop=img.crop((l,t,r,b))
    red,green,blue,_=crop.split()
    bright=ImageChops.darker(red,ImageChops.darker(green,blue)).point(lambda v:255 if v>=220 else 0)
    img.paste((0,0,0,0),(l,t,r,b),ImageChops.multiply(bright,frame.crop((l,t,r,b))))
    del frame,crop,bright,red,green,blue
    back=Image.new("RGBA",img.size,(0,0,0,0))
    if not spec["transparent"]:
        dx=w*f["zoom"]/200
        dy=h*f["zoom"]/200
        rgb=ImageColor.getrgb(spec["background"])
        if f.get("underbase"):
            # White under the full symbol and quiet zone keeps it legible even
            # if the operator moves the code or shrinks the coloured patch.
            points=[(x*img.width,y*img.height) for x,y in spec["corners"]]
            centre=[sum(axis)/4 for axis in zip(*points)]
            ImageDraw.Draw(back).polygon([(int(x+(centre[0]-x)*1e-6),int(y+(centre[1]-y)*1e-6))
                                           for x,y in points],fill=(255,255,255,255))
            color=tuple(int(255+(v-255)*f["opacity"]/100+.5) for v in rgb)+(255,)
        else:
            color=rgb+(int(f["opacity"]*255/100+.5),)
        shape(ImageDraw.Draw(back),(round(cx-dx),round(cy-dy),round(cx+dx),round(cy+dy)),color)
    back.paste(layer,pos,layer)
    back.alpha_composite(img)
    return back


def _readable(final, url, color):
    backing=Image.new("RGB",final.size,color)
    backing.paste(final,mask=final.getchannel("A"))
    grey=backing.convert("L")
    found=zxingcpp.read_barcodes(grey,formats=zxingcpp.BarcodeFormat.QRCode)
    return len(found)==1 and found[0].bytes==url.encode("utf-8")


def tinted(ink):
    return "#"+"".join(f"{(c+2300)//10:02x}" for c in ImageColor.getrgb(ink))


def verified_proof(base,qr,url):
    """Only automatic saves may choose a fallback. Pin the successful pair in JSON."""
    f=qr.get("frost")
    if not f or not f["auto"] or qr["transparent"]:
        return qr,render(base,qr,url)
    ink=qr["foreground"]
    candidates=[qr]
    if f["shade"]=="near":
        candidates.append(dict(qr,background=tinted(ink),frost=dict(f,shade="tint")))
    stronger="#"+"".join(f"{round(c*.72):02x}" for c in ImageColor.getrgb(ink))
    candidates.append(dict(qr,foreground=stronger,background=tinted(stronger),
                           frost=dict(f,shade="safe",opacity=max(82,f["opacity"]))))
    for candidate in candidates:
        try:
            return candidate,render(base,candidate,url)
        except Denied as exc:
            if exc.code!="PRINT_SCAN":
                raise
    raise Denied("PRINT_SCAN")


def render(base, qr, url):
    img = load_png(base)
    spec = placement(qr, *img.size)
    bits = symbol(url)
    m = spec["margin"]
    size = len(bits)+2*m
    points = [(x*img.width,y*img.height) for x,y in spec["corners"]]
    check(min(math.dist(p,points[i-1]) for i,p in enumerate(points)) >= 3*size, "PRINT_DENSITY")
    xs,ys=zip(*points)
    x,y=math.floor(min(xs)),math.floor(min(ys))
    w,h=math.ceil(max(xs))-x,math.ceil(max(ys))-y
    plane = Image.new("RGBA",(size,size),(0,0,0,0) if spec["transparent"] or "frost" in spec else spec["background"])
    ink = ImageColor.getrgb(spec["foreground"])+(255,)
    for j,row in enumerate(bits,m):
        for i,v in enumerate(row,m):
            if v=="1":
                plane.putpixel((i,j),ink)
    coeff = inverse_map([(a-x,b-y) for a,b in points],size)
    # Resample the QR alone, exactly once. Camera-like views may have four independent corners.
    layer=plane.transform((w,h),Image.Transform.PERSPECTIVE,coeff,Image.Resampling.NEAREST)
    if "frost" in spec:
        img=_frosted_art(img,layer,(x,y),spec)
    else:
        img.paste(layer,(x,y),layer)
    del layer
    data = png(img)
    del img
    # Test the real exported PNG on both stocks for translucent jobs.
    with Image.open(io.BytesIO(data)) as final:
        check(_readable(final,url,"white"),"PRINT_SCAN")
        if "frost" in spec and not spec["transparent"]:
            check(_readable(final,url,"#0f1116"),"PRINT_SCAN")
    return data


def thumb(data):
    with Image.open(io.BytesIO(data)) as src:
        src.thumbnail((410,410),Image.Resampling.LANCZOS)
        return png(src)

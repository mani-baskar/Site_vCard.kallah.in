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
from PIL import Image, ImageColor, UnidentifiedImageError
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
    return dict(x=start[0], y=start[1], start=start, end=end, width=end[0]-start[0],
                height=end[1]-start[1], corners=corners, scale=number(raw.get("scale"), .01, 100),
                rotation=number(raw.get("rotation"), -360, 360), margin=margin,
                transparent=raw["transparent"], **colors)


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
    plane = Image.new("RGBA",(size,size),(0,0,0,0) if spec["transparent"] else spec["background"])
    ink = ImageColor.getrgb(spec["foreground"])+(255,)
    for j,row in enumerate(bits,m):
        for i,v in enumerate(row,m):
            if v=="1":
                plane.putpixel((i,j),ink)
    coeff = inverse_map([(a-x,b-y) for a,b in points],size)
    # Resample the QR alone, exactly once. Camera-like views may have four independent corners.
    layer=plane.transform((w,h),Image.Transform.PERSPECTIVE,coeff,Image.Resampling.NEAREST)
    img.paste(layer,(x,y),layer)
    del layer
    data = png(img)
    del img
    # Decode actual encoded bytes on white stock. Reject additional conflicting QR codes.
    with Image.open(io.BytesIO(data)) as final:
        white=Image.new("RGB",final.size,"white")
        white.paste(final,mask=final.getchannel("A"))
        grey=white.convert("L")
        del white
    found=zxingcpp.read_barcodes(grey,formats=zxingcpp.BarcodeFormat.QRCode)
    check(len(found)==1 and found[0].bytes==url.encode("utf-8"), "PRINT_SCAN")
    return data


def thumb(data):
    with Image.open(io.BytesIO(data)) as src:
        src.thumbnail((410,410),Image.Resampling.LANCZOS)
        return png(src)

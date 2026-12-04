"""Scrapbook-collage carousel (1080x1350): coloured paper background, white-outlined cut-out stickers,
torn notebook cards with tape, hand-drawn doodles. A different palette every day. Everything is drawn in code."""
import datetime
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import storypost as SP
import storyllm
import story
import timeline
from common import F, FONT_DIR

W, H = 1080, 1350

# bg, ink (text), accent (doodles/pills), soft (highlight), tape
PALETTES = [
    dict(name="rose",   bg=(226, 178, 186), ink=(72, 54, 60),  accent=(168, 82, 104),  soft=(250, 222, 226), tape=(244, 206, 120)),
    dict(name="sage",   bg=(176, 198, 170), ink=(40, 58, 46),  accent=(86, 122, 88),   soft=(226, 240, 220), tape=(240, 200, 150)),
    dict(name="butter", bg=(246, 220, 138), ink=(70, 54, 30),  accent=(196, 112, 46),  soft=(255, 240, 190), tape=(176, 206, 226)),
    dict(name="sky",    bg=(170, 200, 228), ink=(34, 50, 78),  accent=(60, 102, 170),  soft=(222, 236, 250), tape=(246, 200, 206)),
    dict(name="lilac",  bg=(202, 186, 226), ink=(54, 42, 80),  accent=(120, 82, 170),  soft=(236, 228, 250), tape=(250, 226, 150)),
    dict(name="peach",  bg=(246, 192, 162), ink=(82, 48, 36),  accent=(200, 92, 66),   soft=(255, 228, 210), tape=(190, 220, 200)),
    dict(name="mint",   bg=(152, 208, 196), ink=(30, 62, 62),  accent=(34, 128, 126),  soft=(214, 242, 236), tape=(246, 210, 160)),
    dict(name="clay",   bg=(214, 148, 118), ink=(62, 36, 30),  accent=(132, 56, 40),   soft=(244, 214, 196), tape=(236, 224, 170)),
]
PAPER = (252, 248, 240)

HAND_URL = "https://raw.githubusercontent.com/google/fonts/main/ofl/caveat/Caveat%5Bwght%5D.ttf"
_hand = {}


def hand(size):
    """Handwriting font (Caveat, downloaded once if the network allows); falls back to the serif italic."""
    size = int(size)
    if size in _hand:
        return _hand[size]
    path = os.path.join(FONT_DIR, "Caveat.ttf")
    if not os.path.exists(path):
        try:
            import urllib.request
            data = urllib.request.urlopen(HAND_URL, timeout=15).read()
            if len(data) > 20000:
                open(path, "wb").write(data)
        except Exception:  # noqa: BLE001
            pass
    try:
        f = ImageFont.truetype(path, size)
        try:
            f.set_variation_by_axes([700])
        except Exception:  # noqa: BLE001
            pass
    except Exception:  # noqa: BLE001
        f = F("lora", size)
    _hand[size] = f
    return f


_COUNT = [0]


def pick_palette(nth=0, today=None):
    """Every carousel in a run gets the NEXT colour (so a pack never repeats a colour back-to-back); runs start on a different one each day."""
    d = (today or datetime.date.today()).toordinal()
    i = (d + _COUNT[0] * 3 + nth) % len(PALETTES)
    _COUNT[0] += 1
    return PALETTES[i]


# ------------------------------------------------------------------ background
def background(p, seed):
    rnd = np.random.RandomState(seed % 100000)
    base = np.zeros((H, W, 3), float) + np.array(p["bg"], float)
    base += rnd.normal(0, 4.5, (H, W, 1))
    coarse = Image.fromarray(rnd.randint(0, 255, (H // 9, W // 9), dtype=np.uint8)).resize((W, H), Image.BICUBIC)
    base += (np.asarray(coarse, float)[..., None] - 128) * 0.07
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    base *= (1 - 0.09 * np.clip(d - 0.45, 0, 1))[..., None]
    im = Image.fromarray(np.clip(base, 0, 255).astype("uint8"), "RGB").convert("RGBA")
    dr = ImageDraw.Draw(im, "RGBA")
    for y in range(36, H, 52):
        for x in range(36, W, 52):
            dr.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(255, 255, 255, 46))
    return im


# ------------------------------------------------------------------ cut-out objects (drawn big, shrunk for smooth edges)
S = 3


def _canvas(w, h):
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def _fin(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def obj_clock(p):
    w = h = 300
    im, d = _canvas(w, h)
    k, ink = S, (60, 44, 52)
    for cx in (62, 238):
        d.ellipse(((cx - 40) * k, 18 * k, (cx + 40) * k, 98 * k), fill=(222, 120, 150), outline=ink, width=5 * k)
    d.line((92 * k, 268 * k, 70 * k, 292 * k), fill=ink, width=10 * k)
    d.line((208 * k, 268 * k, 230 * k, 292 * k), fill=ink, width=10 * k)
    d.ellipse((34 * k, 40 * k, 266 * k, 272 * k), fill=(238, 140, 168), outline=ink, width=6 * k)
    d.ellipse((60 * k, 66 * k, 240 * k, 246 * k), fill=(255, 250, 244), outline=ink, width=4 * k)
    for i in range(12):
        a = i * math.pi / 6
        d.line(((150 + 70 * math.sin(a)) * k, (156 - 70 * math.cos(a)) * k, (150 + 80 * math.sin(a)) * k, (156 - 80 * math.cos(a)) * k), fill=ink, width=4 * k)
    d.line((150 * k, 156 * k, 150 * k, 98 * k), fill=ink, width=7 * k)
    d.line((150 * k, 156 * k, 190 * k, 176 * k), fill=ink, width=7 * k)
    d.ellipse((142 * k, 148 * k, 158 * k, 164 * k), fill=ink)
    return _fin(im, w, h)


def obj_cup(p):
    w, h = 320, 300
    im, d = _canvas(w, h)
    k, ink = S, (60, 44, 52)
    d.ellipse((20 * k, 220 * k, 300 * k, 286 * k), fill=(250, 244, 236), outline=ink, width=5 * k)
    d.arc((200 * k, 110 * k, 290 * k, 220 * k), 270, 100, fill=ink, width=14 * k)
    d.polygon([(62 * k, 120 * k), (238 * k, 120 * k), (218 * k, 236 * k), (82 * k, 236 * k)], fill=(250, 244, 236), outline=ink)
    d.line([(62 * k, 120 * k), (82 * k, 236 * k), (218 * k, 236 * k), (238 * k, 120 * k)], fill=ink, width=5 * k, joint="curve")
    d.ellipse((62 * k, 100 * k, 238 * k, 142 * k), fill=(140, 92, 66), outline=ink, width=5 * k)
    d.rectangle((84 * k, 168 * k, 216 * k, 190 * k), fill=p["accent"])
    for x in (110, 150, 190):
        d.arc((x * k - 18 * k, 20 * k, x * k + 18 * k, 90 * k), 90, 270, fill=(255, 255, 255), width=6 * k)
    return _fin(im, w, h)


def obj_phone(p):
    w, h = 220, 380
    im, d = _canvas(w, h)
    k, ink = S, (46, 40, 52)
    d.rounded_rectangle((10 * k, 10 * k, 210 * k, 370 * k), radius=34 * k, fill=ink)
    d.rounded_rectangle((24 * k, 40 * k, 196 * k, 340 * k), radius=14 * k, fill=(250, 244, 240))
    d.rounded_rectangle((84 * k, 20 * k, 136 * k, 30 * k), radius=5 * k, fill=(90, 84, 96))
    d.rounded_rectangle((38 * k, 60 * k, 182 * k, 112 * k), radius=10 * k, fill=p["accent"])
    for y in (140, 190, 240):
        d.rounded_rectangle((38 * k, y * k, 182 * k, (y + 34) * k), radius=10 * k, fill=(226, 216, 214))
    return _fin(im, w, h)


def obj_book(p):
    w, h = 380, 260
    im, d = _canvas(w, h)
    k, ink = S, (60, 44, 52)
    d.polygon([(190 * k, 60 * k), (30 * k, 40 * k), (30 * k, 214 * k), (190 * k, 236 * k)], fill=(252, 247, 238), outline=ink)
    d.polygon([(190 * k, 60 * k), (350 * k, 40 * k), (350 * k, 214 * k), (190 * k, 236 * k)], fill=(246, 240, 228), outline=ink)
    d.line([(30 * k, 40 * k), (190 * k, 60 * k), (350 * k, 40 * k), (350 * k, 214 * k), (190 * k, 236 * k), (30 * k, 214 * k), (30 * k, 40 * k)], fill=ink, width=5 * k, joint="curve")
    d.line((190 * k, 60 * k, 190 * k, 236 * k), fill=ink, width=5 * k)
    for i in range(6):
        y = 84 + i * 22
        d.line((52 * k, (y - 14) * k, 172 * k, (y + 4) * k), fill=(190, 176, 170), width=3 * k)
        d.line((208 * k, (y + 4) * k, 328 * k, (y - 14) * k), fill=(190, 176, 170), width=3 * k)
    d.rectangle((250 * k, 28 * k, 280 * k, 100 * k), fill=p["accent"])
    return _fin(im, w, h)


def obj_bulb(p):
    w, h = 240, 330
    im, d = _canvas(w, h)
    k, ink = S, (60, 44, 52)
    d.ellipse((30 * k, 20 * k, 210 * k, 200 * k), fill=(255, 224, 96), outline=ink, width=6 * k)
    d.polygon([(76 * k, 170 * k), (164 * k, 170 * k), (150 * k, 232 * k), (90 * k, 232 * k)], fill=(255, 224, 96), outline=ink)
    d.rounded_rectangle((82 * k, 232 * k, 158 * k, 290 * k), radius=10 * k, fill=(190, 186, 196), outline=ink, width=5 * k)
    d.line((90 * k, 258 * k, 150 * k, 258 * k), fill=ink, width=4 * k)
    d.arc((84 * k, 70 * k, 156 * k, 150 * k), 200, 340, fill=ink, width=5 * k)
    d.arc((60 * k, 40 * k, 120 * k, 100 * k), 190, 260, fill=(255, 255, 255), width=8 * k)
    return _fin(im, w, h)


def obj_coin(p):
    w = h = 260
    im, d = _canvas(w, h)
    k, ink = S, (60, 44, 52)
    d.ellipse((20 * k, 20 * k, 240 * k, 240 * k), fill=(250, 200, 60), outline=ink, width=7 * k)
    d.ellipse((52 * k, 52 * k, 208 * k, 208 * k), outline=(214, 150, 30), width=6 * k)
    d.text((130 * k, 134 * k), "₹", font=ImageFont.truetype(os.path.join(FONT_DIR, "Poppins-Bold.ttf"), 120 * k), fill=(150, 96, 20), anchor="mm")
    return _fin(im, w, h)


def obj_calc(p):
    w, h = 250, 340
    im, d = _canvas(w, h)
    k, ink = S, (60, 44, 52)
    d.rounded_rectangle((16 * k, 12 * k, 234 * k, 328 * k), radius=26 * k, fill=(236, 230, 240), outline=ink, width=6 * k)
    d.rounded_rectangle((40 * k, 38 * k, 210 * k, 92 * k), radius=10 * k, fill=(196, 226, 206), outline=ink, width=4 * k)
    for r in range(4):
        for c in range(3):
            x, y = 44 + c * 58, 116 + r * 52
            col = p["accent"] if (r, c) in ((3, 2),) else (252, 250, 252)
            d.rounded_rectangle((x * k, y * k, (x + 46) * k, (y + 40) * k), radius=10 * k, fill=col, outline=ink, width=3 * k)
    return _fin(im, w, h)


def obj_pencil(p):
    w, h = 90, 360
    im, d = _canvas(w, h)
    k, ink = S, (60, 44, 52)
    d.rectangle((18 * k, 70 * k, 72 * k, 290 * k), fill=(250, 210, 70), outline=ink, width=5 * k)
    d.line((45 * k, 70 * k, 45 * k, 290 * k), fill=(226, 170, 40), width=5 * k)
    d.polygon([(18 * k, 290 * k), (72 * k, 290 * k), (45 * k, 346 * k)], fill=(246, 214, 176), outline=ink)
    d.polygon([(36 * k, 326 * k), (54 * k, 326 * k), (45 * k, 346 * k)], fill=ink)
    d.rectangle((18 * k, 40 * k, 72 * k, 70 * k), fill=(200, 200, 210), outline=ink, width=5 * k)
    d.rounded_rectangle((18 * k, 8 * k, 72 * k, 40 * k), radius=10 * k, fill=(238, 140, 160), outline=ink, width=5 * k)
    return _fin(im, w, h)


def obj_heart(p):
    w = h = 220
    im, d = _canvas(w, h)
    k = S
    pts = []
    for i in range(0, 361, 4):
        t = math.radians(i)
        pts.append(((110 + 6.4 * 16 * math.sin(t) ** 3) * k, (100 - 6.2 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))) * k))
    d.polygon(pts, fill=(236, 92, 120), outline=(60, 44, 52))
    d.line(pts + [pts[0]], fill=(60, 44, 52), width=6 * k, joint="curve")
    return _fin(im, w, h)


OBJECTS = dict(clock=obj_clock, cup=obj_cup, phone=obj_phone, book=obj_book, bulb=obj_bulb, coin=obj_coin,
               calc=obj_calc, pencil=obj_pencil, heart=obj_heart)
# which objects suit which scene prop / topic (fallback: any)
PROP_OBJ = dict(phone="phone", money="coin", cash="coin", book="book", idea="bulb", think="bulb", clock="clock", coffee="cup", tea="cup",
                calc="calc", notebook="book", pen="pencil")


def stick(im, obj, cx, cy, rot=0, width=10, scale=1.0):
    if scale != 1.0:
        obj = obj.resize((max(1, int(obj.width * scale)), max(1, int(obj.height * scale))), Image.LANCZOS)
    if rot:
        obj = obj.rotate(rot, expand=True, resample=Image.BICUBIC)
    st, pad = SP._sticker(obj, width)
    im.alpha_composite(st, (int(cx - obj.width / 2 - pad), int(cy - obj.height / 2 - pad)))


# ------------------------------------------------------------------ doodles
def _jit(rnd, pts, a=2.0):
    return [(x + rnd.uniform(-a, a), y + rnd.uniform(-a, a)) for x, y in pts]


def sparkle(d, x, y, r, col, w=5):
    for dx, dy in ((r, 0), (0, r)):
        d.line((x - dx, y - dy, x + dx, y + dy), fill=col, width=w)
    q = r * 0.55
    d.line((x - q, y - q, x + q, y + q), fill=col, width=max(2, w - 2))
    d.line((x - q, y + q, x + q, y - q), fill=col, width=max(2, w - 2))


def squiggle(d, x0, y, w, col, wt=7, rnd=None):
    pts = [(x0 + i, y + math.sin(i / 14.0) * 7) for i in range(0, int(w), 4)]
    d.line(pts, fill=col, width=wt, joint="curve")


def arrow(d, x0, y0, x1, y1, col, bend=60, w=6):
    mx, my = (x0 + x1) / 2 + bend, (y0 + y1) / 2 - bend
    pts = []
    for i in range(21):
        t = i / 20
        pts.append(((1 - t) ** 2 * x0 + 2 * (1 - t) * t * mx + t * t * x1, (1 - t) ** 2 * y0 + 2 * (1 - t) * t * my + t * t * y1))
    d.line(pts, fill=col, width=w, joint="curve")
    a = math.atan2(pts[-1][1] - pts[-3][1], pts[-1][0] - pts[-3][0])
    for s in (-0.5, 0.5):
        d.line((x1, y1, x1 - 30 * math.cos(a + s), y1 - 30 * math.sin(a + s)), fill=col, width=w)


def doodles(im, p, rnd, boxes):
    """Sprinkle sparkles / tiny stars in free areas (boxes = list of (x0,y0,x1,y1))."""
    d = ImageDraw.Draw(im, "RGBA")
    col = p["ink"] + (210,)
    for (x0, y0, x1, y1) in boxes:
        for _ in range(2):
            sparkle(d, rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.uniform(12, 24), col, 4)
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        d.ellipse((x - 5, y - 5, x + 5, y + 5), outline=col, width=3)


# ------------------------------------------------------------------ paper card
def _torn(rnd, w, h, pad, jag=5):
    top = [(x, pad + rnd.uniform(-jag, jag)) for x in range(pad, pad + w + 1, 16)]
    right = [(pad + w + rnd.uniform(-2, 2), y) for y in range(pad, pad + h + 1, 40)]
    bot = [(x, pad + h + rnd.uniform(-jag, jag)) for x in range(pad + w, pad - 1, -16)]
    left = [(pad + rnd.uniform(-2, 2), y) for y in range(pad + h, pad - 1, -40)]
    return top + right + bot + left


def paper_card(w, h, p, rnd, lined=True, tape=True, rot=0.0, holes=False):
    pad = 70
    card = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(card, "RGBA")
    d.polygon(_torn(rnd, w, h, pad), fill=PAPER)
    if lined:
        for y in range(pad + 74, pad + h - 20, 54):
            d.line((pad + 18, y, pad + w - 18, y), fill=(214, 206, 214, 150), width=2)
    if holes:
        for y in range(pad + 60, pad + h - 40, 140):
            d.ellipse((pad + 14, y, pad + 34, y + 20), fill=p["bg"] + (255,))
    return card, pad


def finish_card(im, card, pad, cx, cy, p, rnd, rot=0.0, tape=True):
    if tape:
        d = ImageDraw.Draw(card, "RGBA")
        tw, th = 200, 54
        tx = card.width // 2 - tw // 2 + rnd.randint(-120, 120)
        t = Image.new("RGBA", (tw, th), p["tape"] + (215,))
        td = ImageDraw.Draw(t)
        for x in range(0, tw, 14):
            td.line((x, 0, x + 6, th), fill=(255, 255, 255, 50), width=3)
        t = t.rotate(rnd.uniform(-7, 7), expand=True, resample=Image.BICUBIC)
        card.alpha_composite(t, (tx, pad - th // 2 - 4))
    if rot:
        card = card.rotate(rot, expand=True, resample=Image.BICUBIC)
    sh = Image.new("RGBA", card.size, (0, 0, 0, 0))
    sh.putalpha(card.getchannel("A").filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.42)))
    im.alpha_composite(sh, (int(cx - card.width / 2), int(cy - card.height / 2 + 14)))
    im.alpha_composite(card, (int(cx - card.width / 2), int(cy - card.height / 2)))


def fit_lines(d, text, maxw, maxh, sizes=range(62, 33, -2), font=lambda s: F("Medium", s), lh=1.3):
    for size in sizes:
        f = font(size)
        ls = SP._wrap(d, text, f, maxw)
        if len(ls) * size * lh <= maxh:
            return f, ls, size
    f = font(34)
    return f, SP._wrap(d, text, f, maxw), 34


def pill(im, xy, text, font, fill, fg, pad=26, anchor="lm"):
    d = ImageDraw.Draw(im, "RGBA")
    tw = d.textlength(text, font=font)
    x, y = xy
    h = font.size + 26
    d.rounded_rectangle((x, y - h / 2, x + tw + pad * 2, y + h / 2), radius=h / 2, fill=fill)
    d.text((x + pad, y), text, font=font, fill=fg, anchor="lm")
    return tw + pad * 2


# ------------------------------------------------------------------ slides
def _chars(plan):
    ids = list(plan["characters"])
    other = next((c for c in ids if c != "uzma"), ids[0])
    return "uzma" if "uzma" in plan["characters"] else ids[0], other


def cover(plan, hook, p, seed):
    rnd = random.Random(seed)
    im = background(p, seed)
    d = ImageDraw.Draw(im, "RGBA")
    # kicker
    d.text((74, 92), "ek kahani...", font=hand(64), fill=p["accent"], anchor="lm")
    squiggle(d, 74, 138, 250, p["accent"], 6)
    # hook (serif, big)
    words = hook.split()
    for size in range(132, 70, -4):
        f = F("lora", size)
        ls = SP._wrap(d, hook, f, W - 150)
        if len(ls) <= 5 and len(ls) * size * 1.14 <= 640:
            break
    y0 = 200
    last_w = d.textlength(ls[-1], font=f)
    ly = y0 + (len(ls) - 1) * size * 1.14
    hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(hl).rounded_rectangle((60, ly + size * 0.18, 60 + last_w + 40, ly + size * 1.08), radius=12, fill=p["soft"] + (235,))
    im.alpha_composite(hl.rotate(-1.2, resample=Image.BICUBIC))
    d = ImageDraw.Draw(im, "RGBA")
    for i, ln in enumerate(ls):
        d.text((76, y0 + i * size * 1.14), ln, font=f, fill=p["ink"], anchor="lt")
    # characters as stickers
    hero, other = _chars(plan)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.alpha_composite(SP._char_layer(plan["characters"][hero], "point", "happy", "wide", 0.80, 800, 955))
    layer.alpha_composite(SP._char_layer(plan["characters"][other], "hands_up", "surprised", "o", 0.92, 290, 925))
    st, pad = SP._sticker(layer, 12)
    im.alpha_composite(st, (-pad, -pad))
    stick(im, OBJECTS[rnd.choice(["clock", "bulb", "coin", "cup"])](p), 540, 1150, rot=rnd.uniform(-14, 14), scale=0.62)
    d = ImageDraw.Draw(im, "RGBA")
    doodles(im, p, rnd, [(60, 770, 200, 880), (880, 700, 1020, 800), (440, 900, 620, 980)])
    d.text((W - 190, 96), "swipe karo", font=hand(54), fill=p["ink"], anchor="rm")
    arrow(d, W - 170, 98, W - 62, 98, p["ink"] + (255,), bend=0, w=6)
    return im.convert("RGB")


def _speaker(im, plan, who, pose, emo, cx, head_y, scale=0.95):
    if who and plan["characters"].get(who):
        lay = SP._char_layer(plan["characters"][who], pose or "down", emo or "happy", "wide", scale, cx, head_y)
        st, pd = SP._sticker(lay, 12)
        im.alpha_composite(st, (-pd, -pd))


def _swipe(im, p, page, total):
    d = ImageDraw.Draw(im, "RGBA")
    if page < total:
        d.text((W - 190, 84), "swipe", font=hand(52), fill=p["ink"], anchor="rm")
        arrow(d, W - 170, 86, W - 62, 86, p["ink"] + (255,), bend=0, w=6)


def story_page(plan, text, who, emo, pose, page, total, p, seed, product_obj=None):
    """Three rotating layouts so the swipe never feels repetitive: A card on top + character below, B character on top + card below,
    C big quote straight on the paper with a highlighter."""
    rnd = random.Random(seed)
    im = background(p, seed)
    layout = (page - 2) % 3
    left = page % 2 == 0
    ph = ImageDraw.Draw(Image.new("RGB", (4, 4)))
    pill(im, (60, 84), f"kahani  {page}/{total}", F("Medium", 28), p["ink"] + (255,), (255, 255, 255, 255), pad=24)
    if layout == 0:
        if who and plan["characters"].get(who):
            pill(im, (60, 164), who.upper(), F("Bold", 30), (255, 255, 255, 235), p["ink"] + (255,), pad=24)
        cw = 900
        f, ls, size = fit_lines(ph, text, cw - 120, 520)
        ch = max(int(len(ls) * size * 1.3 + 130), 340)
        card, pad = paper_card(cw, ch, p, rnd, lined=True, tape=True)
        cd = ImageDraw.Draw(card, "RGBA")
        ty = pad + (ch - len(ls) * size * 1.3) / 2 + 4
        for i, ln in enumerate(ls):
            cd.text((pad + cw / 2, ty + i * size * 1.3), ln, font=f, fill=p["ink"], anchor="mt")
        cy = 300 + ch / 2 + 20
        finish_card(im, card, pad, W / 2 + (-14 if left else 14), cy, p, rnd, rot=rnd.uniform(-1.8, 1.8))
        _speaker(im, plan, who, pose, emo, 250 if left else 830, max(cy + ch / 2 + 90, 930))
        stick(im, OBJECTS[rnd.choice(list(OBJECTS))](p), 880 if left else 190, 1140, rot=rnd.uniform(-16, 16), scale=0.62)
        doodles(im, p, rnd, [(W - 240 if left else 300, 170, W - 60 if left else 520, 290), (430, 1200, 640, 1300)])
    elif layout == 1:
        # big character high up, rounded white speech card layered OVER its lower body
        _speaker(im, plan, who, pose, emo, 300 if left else 780, 330, 1.05)
        if who and plan["characters"].get(who):
            d = ImageDraw.Draw(im, "RGBA")
            nf = hand(70)
            d.text((W - 70 if left else 70, 200), who.lower() + " kehti hai..." if who == "uzma" else who.lower() + " kehta hai...", font=nf, fill=p["accent"], anchor="rm" if left else "lm")
        cw = 940
        f, ls, size = fit_lines(ph, text, cw - 110, 400, sizes=range(56, 33, -2))
        ch = max(int(len(ls) * size * 1.3 + 110), 280)
        card = Image.new("RGBA", (cw + 140, ch + 140), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card, "RGBA")
        cd.rounded_rectangle((70, 70, 70 + cw, 70 + ch), radius=46, fill=PAPER + (255,), outline=p["ink"] + (255,), width=5)
        ty = 70 + (ch - len(ls) * size * 1.3) / 2 + 4
        for i, ln in enumerate(ls):
            cd.text((70 + cw / 2, ty + i * size * 1.3), ln, font=f, fill=p["ink"], anchor="mt")
        finish_card(im, card, 70, W / 2, H - 150 - ch / 2, p, rnd, rot=rnd.uniform(-1.2, 1.2), tape=False)
        stick(im, OBJECTS[rnd.choice(list(OBJECTS))](p), 880 if left else 190, 470, rot=rnd.uniform(-18, 18), scale=0.7)
        doodles(im, p, rnd, [(500, 140, 700, 300), (60 if left else 780, 700, 300 if left else 1020, 800)])
    else:
        # quote straight on the coloured paper
        d = ImageDraw.Draw(im, "RGBA")
        d.text((70, 330), "\u201c", font=F("lora", 260), fill=p["accent"] + (255,), anchor="lm")
        f, ls, size = fit_lines(ph, text, W - 160, 640, sizes=range(104, 40, -3), font=lambda s: F("lora", s), lh=1.22)
        y0 = 400
        # highlighter behind one line
        hi = min(len(ls) - 1, 1)
        hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        wline = d.textlength(ls[hi], font=f)
        ImageDraw.Draw(hl).rounded_rectangle((64, y0 + hi * size * 1.22 + size * 0.12, 64 + wline + 30, y0 + hi * size * 1.22 + size * 1.08), radius=10, fill=p["soft"] + (240,))
        im.alpha_composite(hl.rotate(-0.8, resample=Image.BICUBIC))
        d = ImageDraw.Draw(im, "RGBA")
        for i, ln in enumerate(ls):
            d.text((78, y0 + i * size * 1.22), ln, font=f, fill=p["ink"], anchor="lt")
        by = y0 + len(ls) * size * 1.22 + 40
        if who:
            squiggle(d, 78, by, 200, p["accent"], 6)
            d.text((78, by + 50), "- " + who, font=hand(64), fill=p["accent"], anchor="lm")
        _speaker(im, plan, who, pose, emo, 790, max(by + 120, 930), 0.9)
        stick(im, OBJECTS[rnd.choice(list(OBJECTS))](p), 190, 1190, rot=rnd.uniform(-16, 16), scale=0.66)
        doodles(im, p, rnd, [(700, 170, 1000, 300), (60, 1000, 220, 1100)])
    _swipe(im, p, page, total)
    return im.convert("RGB")


def cta_page(plan, product, cfg, cover_img, p, seed):
    rnd = random.Random(seed)
    im = background(p, seed)
    d = ImageDraw.Draw(im, "RGBA")
    d.text((70, 110), "poori kahani", font=hand(72), fill=p["accent"], anchor="lm")
    d.text((70, 215), "iss book mein", font=F("lora", 104), fill=p["ink"], anchor="lm")
    squiggle(d, 70, 290, 420, p["accent"], 7)
    if cover_img is not None:
        cv = cover_img.convert("RGBA")
        k = 560 / cv.height
        cv = cv.resize((max(1, int(cv.width * k)), 560), Image.LANCZOS)
        stick(im, cv, 300, 760, rot=-5, width=10)
    else:
        card, pad = paper_card(380, 520, p, rnd, lined=False)
        cd = ImageDraw.Draw(card)
        ph = ImageDraw.Draw(Image.new("RGB", (4, 4)))
        f, ls, size = fit_lines(ph, product["title"].upper(), 300, 360, sizes=range(46, 26, -2), font=lambda s: F("Bold", s), lh=1.2)
        for i, ln in enumerate(ls):
            cd.text((pad + 190, pad + 260 + (i - (len(ls) - 1) / 2) * size * 1.2), ln, font=f, fill=p["ink"], anchor="mm")
        finish_card(im, card, pad, 300, 760, p, rnd, rot=-5)
    sym = cfg.get("currency_symbol", "₹")
    d = ImageDraw.Draw(im, "RGBA")
    cxr = 815
    d.ellipse((cxr - 140, 440, cxr + 140, 720), fill=p["accent"] + (255,), outline=(255, 255, 255), width=8)
    d.text((cxr, 548), "sirf", font=hand(54), fill=(255, 255, 255), anchor="mm")
    d.text((cxr, 622), f"{sym}{product['price']}", font=F("Bold", 70), fill=(255, 255, 255), anchor="mm")
    bf = F("Bold", 46)
    bw = d.textlength("link in bio", font=bf) + 90
    d.rounded_rectangle((cxr - bw / 2, 780, cxr + bw / 2, 880), radius=50, fill=p["ink"] + (255,))
    d.text((cxr, 830), "link in bio", font=bf, fill=(255, 255, 255), anchor="mm")
    d.text((cxr, 960), "save karo", font=hand(62), fill=p["ink"], anchor="mm")
    d.text((cxr, 1025), "share karo", font=hand(62), fill=p["ink"], anchor="mm")
    heart = OBJECTS["heart"](p)
    stick(im, heart, cxr, 1120, rot=10, width=6, scale=0.4)
    hero, other = _chars(plan)
    lay = SP._char_layer(plan["characters"][hero], "point", "happy", "wide", 0.62, 880, 1290)
    st, pd = SP._sticker(lay, 12)
    im.alpha_composite(st, (-pd, -pd))
    doodles(im, p, rnd, [(60, 1150, 300, 1300), (540, 330, 640, 400)])
    return im.convert("RGB")


# ------------------------------------------------------------------ entry point (same contract as storypost.make_story_carousel)
def make_collage_carousel(product, cfg, cover_img, stem, outdir, nth=0, max_slides=8, today=None):
    sym = cfg.get("currency_symbol", "₹")
    short = [str(x)[:38] for x in product.get("points", [])[:3]]
    pcfg = dict(products={product["id"]: dict(title=product["title"], tagline=product.get("subtitle", ""), benefits=short,
                                              price=f"{sym}{product['price']}", link=product["url"])}, _link_line="bio mein")
    topic = dict(topic=f"{product['title']} - {product.get('subtitle', '')}"[:160], pillar="product")
    plan = storyllm.make_story(topic, pcfg, product["id"], "single")[0]
    return render_collage(plan, product, cfg, cover_img, stem, outdir, nth, max_slides, today), plan


def render_collage(plan, product, cfg, cover_img, stem, outdir, nth=0, max_slides=8, today=None):
    p = pick_palette(nth, today)
    scs = plan["scenes"]
    body = [i for i, s in enumerate(scs[:-1]) if s.get("kind", "char") == "char"]
    n_mid = max(3, min(max_slides - 2, len(body)))
    step = len(body) / n_mid
    pick = sorted(set(body[int(k * step)] for k in range(n_mid)))
    total = len(pick) + 2
    seed = sum(ord(c) for c in product["id"]) + len(plan.get("title", "")) + nth * 7 + (today or datetime.date.today()).toordinal()
    os.makedirs(outdir, exist_ok=True)
    files = []

    def save(img, n):
        path = os.path.join(outdir, f"{stem}-{n}.jpg")
        img.save(path, quality=93)
        files.append(path)

    save(cover(plan, plan.get("cover_hook") or plan.get("title", ""), p, seed), 1)
    for k, i in enumerate(pick, start=2):
        s = scs[i]
        save(story_page(plan, s["en"], s.get("who"), s.get("emo"), s.get("pose"), k, total, p, seed + k * 13), k)
    save(cta_page(plan, product, cfg, cover_img, p, seed + 99), total)
    return files

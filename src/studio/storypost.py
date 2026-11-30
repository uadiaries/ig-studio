"""Story carousel: the same cartoon conversation as the Reels, laid out like a storybook you swipe through
(one illustrated page per line, big readable text underneath), ending with a soft book page."""
import os

import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import cartoon as C
import story
import storyllm
import timeline
from common import F

W, H = 1080, 1350
IMG_H = 940          # picture area; the rest is the text panel
INK = (38, 26, 40)
CREAM = (255, 247, 232)
GOLD = (255, 200, 40)


BGS = [((226, 40, 104), (255, 132, 84)), ((104, 60, 214), (216, 96, 224)), ((0, 122, 148), (34, 196, 186)),
       ((238, 84, 28), (255, 178, 52)), ((8, 112, 84), (74, 196, 128))]
YELLOW = (255, 230, 0)


def _gradient(c1, c2):
    y = np.linspace(0, 1, H)[:, None, None]
    x = np.linspace(0, 1, W)[None, :, None]
    t = np.clip(0.75 * y + 0.25 * x, 0, 1)
    a, b = np.array(c1, float)[None, None, :], np.array(c2, float)[None, None, :]
    return Image.fromarray((a * (1 - t) + b * t).astype("uint8"), "RGB").convert("RGBA")


def _sticker(img, width=12):
    a = img.getchannel("A")
    pad = width * 2 + 24
    big = Image.new("L", (img.width + pad * 2, img.height + pad * 2), 0)
    big.paste(a, (pad, pad))
    out = big
    for _ in range(width // 2):
        out = out.filter(ImageFilter.MaxFilter(5))
    out = out.filter(ImageFilter.GaussianBlur(1.2))
    white = Image.new("RGBA", big.size, (255, 255, 255, 0))
    white.putalpha(out)
    shadow = Image.new("RGBA", big.size, (0, 0, 0, 0))
    shadow.putalpha(out.filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.55)))
    res = Image.new("RGBA", big.size, (0, 0, 0, 0))
    res.alpha_composite(shadow, (0, 12))
    res.alpha_composite(white)
    body = Image.new("RGBA", big.size, (0, 0, 0, 0))
    body.paste(img, (pad, pad))
    res.alpha_composite(body)
    return res, pad


def _char_layer(spec, pose, emo, mouth, s, cx, head_y):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = C.geo(spec.get("kind", "man"))
    back, front = C.build_body(spec, pose, None)
    f = s / C.SP
    size = (int(back.width * f), int(back.height * f))
    back, front = back.resize(size, Image.LANCZOS), front.resize(size, Image.LANCZOS)
    face, ox, oy = C.build_face(spec, emo, mouth, False)
    face = face.resize((int(face.width * f), int(face.height * f)), Image.LANCZOS)
    left, top = int(cx - 320 * s), int(head_y - g["hc"][1] * s)
    for im, (dx, dy) in ((back, (0, 0)), (face, (ox * s, oy * s)), (front, (0, 0))):
        tmp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        tmp.paste(im, (int(left + dx), int(top + dy)), im)
        lay.alpha_composite(tmp)
    return lay


def cover_slide(plan, hook, seed, total):
    """Scroll-stopper: saturated colour, huge curiosity hook, two big expressive characters, swipe cue."""
    rnd = random.Random(seed)
    c1, c2 = BGS[seed % len(BGS)]
    im = _gradient(c1, c2)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    rot = rnd.random() * math.pi
    for i in range(14):
        a0 = rot + i * 2 * math.pi / 14
        a1 = a0 + math.pi / 14 * 0.55
        od.polygon([(W / 2, 980), (W / 2 + 2000 * math.cos(a0), 980 + 2000 * math.sin(a0)),
                    (W / 2 + 2000 * math.cos(a1), 980 + 2000 * math.sin(a1))], fill=(255, 255, 255, 36))
    im.alpha_composite(ov)
    ids = list(plan["characters"])
    other = next((c for c in ids if c != "uzma"), ids[0])
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.alpha_composite(_char_layer(plan["characters"]["uzma"], "point", "happy", "wide", 0.80, 800, 930))
    layer.alpha_composite(_char_layer(plan["characters"][other], "hands_up", "surprised", "o", 0.92, 300, 900))
    st, pad = _sticker(layer, 12)
    im.alpha_composite(st, (-pad, -pad))
    d = ImageDraw.Draw(im)
    # hook text: big, white/yellow with hard outline; the last line sits on a dark box
    words = hook.upper().split()
    for size in range(150, 70, -6):
        f = F("Bold", size)
        lines, cur = [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if cur and d.textlength(t, font=f) > W - 150:
                lines.append(cur)
                cur = w
            else:
                cur = t
        lines.append(cur)
        if len(lines) <= 4 and len(lines) * size * 1.12 <= 600:
            break
    y0 = 130
    for i, ln in enumerate(lines):
        yy = y0 + i * size * 1.12
        if i == len(lines) - 1 and len(lines) > 1:
            w = d.textlength(ln, font=f)
            d.rounded_rectangle((52, yy, 52 + w + 44, yy + size * 1.02), radius=20, fill=(24, 16, 34))
            d.text((74, yy), ln, font=f, fill=YELLOW, anchor="lt")
        else:
            d.text((78, yy + 8), ln, font=f, fill=(0, 0, 0), anchor="lt", stroke_width=14, stroke_fill=(0, 0, 0))
            d.text((74, yy), ln, font=f, fill=(255, 255, 255) if len(lines) > 1 else YELLOW, anchor="lt", stroke_width=12, stroke_fill=(24, 16, 34))
    # tag + swipe cue
    tf = F("Bold", 34)
    tag = "EK KAHANI"
    tw = d.textlength(tag, font=tf)
    d.rounded_rectangle((54, 48, 54 + tw + 56, 108), radius=30, fill=(255, 255, 255))
    d.text((82, 79), tag, font=tf, fill=(24, 16, 34), anchor="lm")
    sf = F("Bold", 38)
    sw = d.textlength("SWIPE  ›››", font=sf)
    d.rounded_rectangle((W - sw - 110, H - 112, W - 40, H - 40), radius=36, fill=(24, 16, 34))
    d.text((W - 75 - sw / 2, H - 76), "SWIPE  ›››", font=sf, fill=YELLOW, anchor="mm")
    return im.convert("RGB")


def _wrap(d, text, font, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if cur and d.textlength(t, font=font) > maxw:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


def _fit_text(d, text, maxw, maxh):
    for size in (58, 54, 50, 46, 42, 38, 34):
        f = F("Bold", size)
        ls = _wrap(d, text, f, maxw)
        if len(ls) * size * 1.22 <= maxh:
            return f, ls, size
    f = F("Bold", 32)
    return f, _wrap(d, text, f, maxw), 32


def _panel(img, text, speaker, page, total, last=False):
    """Bottom storybook text panel on a copy of the picture canvas."""
    d = ImageDraw.Draw(img)
    y0 = IMG_H
    d.rectangle((0, y0, W, H), fill=CREAM)
    d.rectangle((0, y0, W, y0 + 8), fill=GOLD)
    if speaker:
        nf = F("Bold", 30)
        tag = speaker.upper()
        tw = d.textlength(tag, font=nf)
        d.rounded_rectangle((50, y0 - 24, 50 + tw + 56, y0 + 34), radius=29, fill=INK)
        d.text((78, y0 + 5), tag, font=nf, fill=GOLD, anchor="lm")
    f, ls, size = _fit_text(d, text, W - 130, H - y0 - 130)
    ty = y0 + 66 + ((H - y0 - 66 - 70) - len(ls) * size * 1.22) / 2
    for i, ln in enumerate(ls):
        d.text((W / 2, ty + i * size * 1.22), ln, font=f, fill=INK, anchor="mt")
    pf = F("Medium", 26)
    if not last:
        d.text((W - 48, H - 36), "Swipe  ›", font=pf, fill=(120, 100, 110), anchor="rm")
    d.text((48, H - 36), f"{page}/{total}", font=pf, fill=(120, 100, 110), anchor="lm")


def _crop(frame, fy):
    """Cut the 4:3-ish picture window out of the 9:16 story frame, centred on the characters."""
    fw, fh = frame.size
    h = int(fw * IMG_H / W)
    y0 = max(0, min(fh - h, fy))
    return frame.crop((0, y0, fw, y0 + h)).resize((W, IMG_H), Image.LANCZOS)


def make_story_carousel(product, cfg, cover, stem, outdir, nth=0, max_slides=8):
    """Returns (files, caption)."""
    sym = cfg.get("currency_symbol", "₹")
    short = [str(p)[:38] for p in product.get("points", [])[:3]]
    pcfg = dict(products={product["id"]: dict(title=product["title"], tagline=product.get("subtitle", ""), benefits=short,
                                              price=f"{sym}{product['price']}", link=product["url"])}, _link_line="bio mein")
    topic = dict(topic=f"{product['title']} - {product.get('subtitle', '')}"[:160], pillar="product")
    plan = storyllm.make_story(topic, pcfg, product["id"], "single")[0]
    plan.update(format="story", link_line="Link in bio", cover=cover, pill_text="Follow for more")
    scs = plan["scenes"]
    for s in scs:
        s["audio"] = ""
    durs = [max(2.6, 0.42 * len(s["en"].split())) for s in scs]
    timeline.build(plan, durs, [[] for _ in scs])
    r = story.StoryRenderer(plan, dict(handle=cfg.get("handle", "@uzmaazreen.studio")))
    r._caption = lambda *a, **k: None          # the text lives in the storybook panel instead
    r._hud = lambda *a, **k: None
    # pick pages: opening, evenly spaced middle scenes, then the book page
    body = [i for i, s in enumerate(scs[:-1]) if s["kind"] in ("char", "card")]
    n_mid = max(3, min(max_slides - 2, len(body)))
    step = len(body) / n_mid
    pick = [body[int(k * step)] for k in range(n_mid)]
    pick = sorted(set(pick))
    pages = []
    for i in pick:
        s = scs[i]
        t = s["t0"] + s["lead"] + min(1.6, s["dur"] * 0.45)
        fr = r.frame(t).convert("RGB")
        who = s.get("who") if s["kind"] == "char" else None
        pages.append((_crop(fr, 150 if s.get("shot") != "close" else 200), s["en"], (plan["characters"].get(who) and who) or None))
    # cover page = first picked picture with the title, last = the book page
    last = scs[-1]
    t = last["t0"] + last["lead"] + min(3.2, last["dur"] * 0.9)
    cta = r.frame(t).convert("RGB")
    # the book page keeps the whole 9:16 frame (cover + price + button), scaled to the picture height on matching colour
    cw = int(cta.width * IMG_H / cta.height)
    pic = Image.new("RGB", (W, IMG_H), cta.getpixel((3, 420)))
    pic.paste(cta.resize((cw, IMG_H), Image.LANCZOS), ((W - cw) // 2, 0))
    pages.append((pic, last["en"], None))
    total = len(pages)
    files = []
    os.makedirs(outdir, exist_ok=True)
    # slide 1: scroll-stopping cover; then the story pages
    seed = sum(ord(c) for c in product["id"]) + len(plan["title"])
    p = os.path.join(outdir, f"{stem}-1.jpg")
    cover_slide(plan, plan.get("cover_hook") or plan["title"], seed, total).save(p, quality=93)
    files.append(p)
    for k, (img, text, who) in enumerate(pages[1:], start=2):
        canvas = Image.new("RGB", (W, H), CREAM)
        canvas.paste(img, (0, 0))
        _panel(canvas, text, who, k, total, last=(k == total))
        p = os.path.join(outdir, f"{stem}-{k}.jpg")
        canvas.save(p, quality=92)
        files.append(p)
    return files, plan


def caption(product, plan, cfg, hashtags):
    sym = cfg.get("currency_symbol", "₹")
    short_url = product["url"].replace("https://", "")
    lines = [plan["title"], "", "Ye ek kaalpanik (fictional) kahani hai. Swipe karke poori kahani padho.", "",
             product["title"] + (f": {product['subtitle']}" if product.get("subtitle") else ""), ""]
    if cfg.get("show_price", True):
        lines.append("🛒 " + " · ".join(x for x in [f"{sym}{product['price']}", product.get("meta")] if x))
    lines.append(f"🔗 Link in bio · {short_url}")
    if product.get("disclaimer"):
        lines += ["", product["disclaimer"]]
    lines += ["", " ".join(hashtags)]
    return "\n".join(lines)[:2150]

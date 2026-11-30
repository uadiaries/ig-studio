"""Story carousel: the same cartoon conversation as the Reels, laid out like a storybook you swipe through
(one illustrated page per line, big readable text underneath), ending with a soft book page."""
import os

from PIL import Image, ImageDraw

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
    # slide 1: title (uses the opening picture); then the remaining pages
    base = pages[0][0].copy()
    canvas = Image.new("RGB", (W, H), CREAM)
    canvas.paste(base, (0, 0))
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((60, 60, 60 + 360, 60 + 64), radius=32, fill=INK)
    d.text((90, 92), "EK KAHANI", font=F("Bold", 30), fill=GOLD, anchor="lm")
    _panel(canvas, plan["title"], None, 1, total)
    p = os.path.join(outdir, f"{stem}-1.jpg")
    canvas.save(p, quality=92)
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

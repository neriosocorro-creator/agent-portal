import json, math, sys, os, re, subprocess, unicodedata, difflib
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

BASE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
DUR = 79.0
OBS = (11, 13, 17); GOLD = (201, 154, 67); GOLDL = (241, 212, 135); IVORY = (244, 239, 227)
GRAPH = (116, 113, 108); ALERT = (158, 55, 47); ALERTB = (205, 72, 58); CARD = (24, 27, 34)

# ---------------------------------------------------------------- utilidades
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def prog(t, t0, d=0.3): return clamp((t - t0) / d) if d > 0 else float(t >= t0)
def eo(x): x = clamp(x); return 1 - (1 - x) ** 3
def eio(x): x = clamp(x); return 3 * x * x - 2 * x * x * x
def eob(x, c=1.9):
    x = clamp(x); return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2

_fonts = {}
def F(w, size):
    k = (w, size)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(os.path.join(BASE, 'fonts', f'NotoSans-{w}.ttf'), size)
    return _fonts[k]

_cache = {}
def cached(key, fn):
    if key not in _cache: _cache[key] = fn()
    return _cache[key]

def grad_fill(im, c1, c2):
    """Rellena con degradado vertical respetando el alfa."""
    w, h = im.size
    g = np.linspace(0, 1, h)[:, None]
    arr = np.zeros((h, w, 4), np.uint8)
    for i in range(3): arr[..., i] = (c1[i] * (1 - g) + c2[i] * g).astype(np.uint8)
    arr[..., 3] = np.asarray(im.getchannel('A'))
    return Image.fromarray(arr, 'RGBA')

def timg(text, size, color=IVORY, w='ExtraBold', stroke=0, sc=(0, 0, 0), track=0):
    key = ('t', text, size, color, w, stroke, sc, track)
    def mk():
        f = F(w, size); asc, desc = f.getmetrics()
        if track:
            widths = [f.getlength(ch) + track for ch in text]; tw = sum(widths) - track
        else:
            tw = f.getlength(text)
        im = Image.new('RGBA', (int(tw + 2 * stroke + 4), asc + desc + 2 * stroke))
        d = ImageDraw.Draw(im)
        fill = (255, 255, 255) if color == 'gold' else color
        if track:
            x = stroke
            for ch, wd in zip(text, widths):
                d.text((x, stroke), ch, font=f, fill=fill, stroke_width=stroke, stroke_fill=sc); x += wd
        else:
            d.text((stroke, stroke), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=sc)
        if color == 'gold':
            im = grad_fill(im, GOLDL, GOLD)
        return im
    return cached(key, mk)

def rich(segs, size, w='ExtraBold', gap=None):
    """segs: [(texto, color)] en una línea."""
    key = ('r', tuple(segs), size, w)
    def mk():
        ims = [timg(s, size, c, w) for s, c in segs]
        sp = int(size * 0.28) if gap is None else gap
        tw = sum(i.width for i in ims) + sp * (len(ims) - 1); th = max(i.height for i in ims)
        out = Image.new('RGBA', (tw, th)); x = 0
        for i in ims: out.alpha_composite(i, (x, 0)); x += i.width + sp
        return out
    return cached(key, mk)

def glow(im, radius=22, color=GOLD, strength=0.75, key=None):
    def mk():
        pad = radius * 2
        base = Image.new('RGBA', (im.width + 2 * pad, im.height + 2 * pad))
        a = Image.new('L', base.size); a.paste(im.getchannel('A'), (pad, pad))
        a = a.filter(ImageFilter.GaussianBlur(radius)).point(lambda v: int(min(255, v * strength * 1.6)))
        g = Image.new('RGBA', base.size, color + (0,)); g.putalpha(a)
        base.alpha_composite(g); base.alpha_composite(im, (pad, pad))
        return base
    return cached(('g', key), mk) if key else mk()

_lut = {}
def with_alpha(im, a):
    if a >= 0.999: return im
    q = int(a * 255)
    if q not in _lut: _lut[q] = [int(v * q / 255) for v in range(256)]
    im = im.copy(); im.putalpha(im.getchannel('A').point(_lut[q])); return im

def put(base, im, cx, cy, s=1.0, a=1.0, rot=0.0, anchor='c'):
    if a <= 0.01 or s <= 0.01 or im is None: return
    if abs(s - 1) > 0.003:
        im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BILINEAR)
    if rot: im = im.rotate(rot, expand=True, resample=Image.BICUBIC)
    im = with_alpha(im, a)
    x = int(cx - im.width / 2) if anchor == 'c' else int(cx)
    y = int(cy - im.height / 2)
    # recorte a lienzo
    sx, sy = max(0, -x), max(0, -y)
    ex, ey = min(im.width, base.width - x), min(im.height, base.height - y)
    if ex <= sx or ey <= sy: return
    if sx or sy or ex < im.width or ey < im.height: im = im.crop((sx, sy, ex, ey))
    base.alpha_composite(im, (x + sx, y + sy))

def wrap_center(base, lines, cy, size, color=IVORY, w='ExtraBold', lh=1.08, s=1.0, a=1.0):
    ims = [timg(l, size, color, w) for l in lines]
    hgt = size * lh
    y0 = cy - hgt * (len(ims) - 1) / 2
    for i, im in enumerate(ims):
        put(base, im, W / 2, y0 + i * hgt, s, a)

# ---------------------------------------------------------------- iconos (2x supersampling)
def icon(name, S):
    def mk():
        s = S * 2; im = Image.new('RGBA', (s, s)); d = ImageDraw.Draw(im); lw = max(2, int(s * 0.045))
        if name == 'calendar':
            d.rounded_rectangle([lw, s * .12, s - lw, s - lw], radius=s * .09, fill=CARD, outline=GOLD, width=lw)
            d.rounded_rectangle([lw, s * .12, s - lw, s * .36], radius=s * .09, fill=GOLD)
            d.rectangle([lw, s * .26, s - lw, s * .36], fill=GOLD)
            for x in (.3, .7):
                d.rounded_rectangle([s * x - s * .035, s * .03, s * x + s * .035, s * .2], radius=s * .03, fill=IVORY)
        elif name == 'invoice':
            d.rounded_rectangle([lw, lw, s - lw, s - lw], radius=s * .05, fill=IVORY)
            d.rectangle([lw, s * .04, s - lw, s * .2], fill=OBS)
            for i, y in enumerate([.34, .44, .54, .64]):
                d.rounded_rectangle([s * .1, s * y, s * (.62 if i % 2 else .78), s * y + s * .035], radius=6, fill=(205, 200, 188))
        elif name == 'wallet':
            d.rounded_rectangle([s * .06, s * .26, s * .94, s * .9], radius=s * .1, fill=CARD, outline=GOLD, width=lw)
            d.rounded_rectangle([s * .58, s * .46, s * .98, s * .7], radius=s * .08, fill=GOLD)
            d.ellipse([s * .66, s * .53, s * .74, s * .63], fill=OBS)
            d.line([s * .16, s * .26, s * .7, s * .1, s * .8, s * .26], fill=GOLD, width=lw, joint='curve')
        elif name == 'bill':
            d.rounded_rectangle([lw, s * .25, s - lw, s * .75], radius=s * .05, fill=(214, 196, 140), outline=GOLD, width=lw)
            d.ellipse([s * .36, s * .33, s * .64, s * .67], outline=OBS, width=lw)
            f = F('ExtraBold', int(s * .26)); d.text((s * .5, s * .5), '$', font=f, fill=OBS, anchor='mm')
        elif name == 'coins':
            for i, y in enumerate([.68, .5, .32]):
                d.ellipse([s * .14, s * y, s * .86, s * (y + .22)], fill=CARD, outline=GOLD, width=lw)
            f = F('ExtraBold', int(s * .18)); d.text((s * .5, s * .43), '$', font=f, fill=GOLD, anchor='mm')
        elif name == 'card':
            d.rounded_rectangle([s * .06, s * .2, s * .94, s * .8], radius=s * .08, fill=CARD, outline=GOLD, width=lw)
            d.rectangle([s * .06 + lw, s * .32, s * .94 - lw, s * .44], fill=GOLD)
            d.rounded_rectangle([s * .16, s * .54, s * .34, s * .68], radius=s * .03, fill=GOLDL)
        elif name == 'people':
            for cx, sc in ((.36, 1), (.66, .86)):
                r = s * .12 * sc
                d.ellipse([s * cx - r, s * .22, s * cx + r, s * .22 + 2 * r], fill=CARD, outline=GOLD, width=lw)
                d.pieslice([s * cx - s * .22 * sc, s * .5, s * cx + s * .22 * sc, s * .5 + s * .5 * sc], 180, 360, fill=CARD, outline=GOLD, width=lw)
        elif name == 'shield':
            pts = [(s * .5, s * .03), (s * .92, s * .17), (s * .88, s * .55), (s * .5, s * .97), (s * .12, s * .55), (s * .08, s * .17)]
            d.polygon(pts, fill=GOLD)
            pts2 = [(s * .5, s * .1), (s * .84, s * .22), (s * .8, s * .53), (s * .5, s * .88), (s * .2, s * .53), (s * .16, s * .22)]
            d.polygon(pts2, fill=OBS)
            d.line([s * .32, s * .5, s * .46, s * .64, s * .7, s * .36], fill=GOLDL, width=int(s * .07), joint='curve')
        elif name == 'check':
            d.ellipse([lw, lw, s - lw, s - lw], fill=GOLD)
            d.line([s * .27, s * .52, s * .44, s * .68, s * .74, s * .34], fill=OBS, width=int(s * .1), joint='curve')
        elif name == 'x':
            d.ellipse([lw, lw, s - lw, s - lw], fill=ALERTB)
            for a, b in (((.32, .32), (.68, .68)), ((.68, .32), (.32, .68))):
                d.line([s * a[0], s * a[1], s * b[0], s * b[1]], fill=IVORY, width=int(s * .1))
        elif name == 'phone':
            d.rounded_rectangle([s * .26, s * .06, s * .74, s * .94], radius=s * .1, outline=OBS, width=int(s * .08))
            d.line([s * .42, s * .18, s * .58, s * .18], fill=OBS, width=int(s * .05))
            d.ellipse([s * .45, s * .76, s * .55, s * .86], fill=OBS)
        elif name == 'globe':
            d.ellipse([lw, lw, s - lw, s - lw], outline=GOLD, width=lw)
            d.ellipse([s * .3, lw, s * .7, s - lw], outline=GOLD, width=lw)
            d.line([lw, s * .5, s - lw, s * .5], fill=GOLD, width=lw)
            d.line([s * .5, lw, s * .5, s - lw], fill=GOLD, width=lw)
        elif name == 'house':
            d.polygon([(s * .5, s * .08), (s * .94, s * .48), (s * .06, s * .48)], fill=GOLD)
            d.rectangle([s * .18, s * .46, s * .82, s * .92], fill=CARD, outline=GOLD, width=lw)
            d.rectangle([s * .42, s * .62, s * .58, s * .92], fill=GOLD)
        return im.resize((S, S), Image.LANCZOS)
    return cached(('icon', name, S), mk)

def card(wd, ht, fill=CARD, outline=None, ow=4, r=28, bar=None):
    def mk():
        im = Image.new('RGBA', (wd * 2, ht * 2)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, wd * 2 - 1, ht * 2 - 1], radius=r * 2, fill=fill, outline=outline, width=ow * 2 if outline else 0)
        if bar: d.rounded_rectangle([0, 0, 22, ht * 2 - 1], radius=10, fill=bar)
        return im.resize((wd, ht), Image.LANCZOS)
    return cached(('card', wd, ht, fill, outline, ow, r, bar), mk)

def pill(text, size, fg=OBS, bg=GOLD, padx=34, pady=14, w='ExtraBold', outline=None):
    def mk():
        t = timg(text, size, fg, w)
        c = card(t.width + padx * 2, t.height + pady * 2, bg, outline, 3, (t.height + pady * 2) // 2)
        c = c.copy(); c.alpha_composite(t, (padx, pady)); return c
    return cached(('pill', text, size, fg, bg, padx, pady, w, outline), mk)

# ---------------------------------------------------------------- fondo y partículas
def make_bg(tint, pos, strength):
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    arr = np.zeros((H, W, 3), np.float32); arr[:] = OBS
    dx = (x - pos[0]) / W; dy = (y - pos[1]) / H
    r = np.sqrt(dx * dx * 1.2 + dy * dy)
    g = np.exp(-(r / 0.42) ** 2) * strength
    for i in range(3): arr[..., i] += (np.array(tint)[i] - OBS[i]) * g
    vig = np.clip(1 - (np.sqrt(((x - W / 2) / W) ** 2 + ((y - H / 2) / H) ** 2) - 0.35) * 1.1, 0.55, 1)
    arr *= vig[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert('RGBA')

rngp = np.random.default_rng(3)
PN = 70
P = dict(x=rngp.uniform(0, W, PN), y=rngp.uniform(0, H, PN), v=rngp.uniform(18, 60, PN),
         r=rngp.uniform(1.5, 4.5, PN), ph=rngp.uniform(0, 6.28, PN), a=rngp.uniform(60, 190, PN))

def particles(base, t, color):
    lay = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(lay)
    for i in range(PN):
        x = (P['x'][i] + math.sin(t * 0.6 + P['ph'][i]) * 25) % W
        y = (P['y'][i] - t * P['v'][i]) % H
        r = P['r'][i]; al = int(P['a'][i] * (0.6 + 0.4 * math.sin(t * 2 + P['ph'][i])))
        d.ellipse([x - r, y - r, x + r, y + r], fill=color + (al,))
    base.alpha_composite(lay)

# ---------------------------------------------------------------- subtítulos
SCRIPT = ("Si mañana faltas tú, ¿en cuántos días tiene que pagar tu familia tu funeral? "
          "No en meses. En días. "
          "Porque la funeraria no espera a que la familia se acomode. Y llegan también la renta, la luz, la comida… con un ingreso menos en la casa. "
          "Casi la mitad de las familias en Estados Unidos dice que en menos de seis meses ya estaría en apuros si falta quien sostiene el hogar. "
          "Imagínate cómo empieza esa familia: pagando un funeral de su bolsillo. "
          "Y las salidas que quedan son las de siempre: vaciar los ahorros, endeudarse con una tarjeta, o pedir ayuda a otros familiares que también están justos. "
          "Por eso existe el Programa de Gastos Finales: dejas el monto del beneficio listo para ese momento, con aportes garantizados de por vida, sin evaluación médica, buscando siempre una aprobación, aunque sea garantizada. "
          "Estos planes están diseñados para personas con ingresos fijos, y podrían comenzar desde $1 o $2 al día, según tu calificación, tu salud y tu edad. "
          "No le dejas a tu familia una cuenta por pagar. Les dejas tiempo para despedirte en paz. "
          "Soy Nerio Socorro, de Socorro Group. Si quieres saber si calificas, escríbeme y lo revisamos gratis, en español y sin compromiso.")

KEY = {'dias', 'funeral', 'funeraria', 'meses', 'mitad', 'seis', 'bolsillo', 'ahorros', 'tarjeta', 'familiares',
       'gastos', 'finales', 'garantizados', 'vida', 'medica', 'garantizada', '$1', '$2', 'tiempo', 'paz',
       'gratis', 'espanol', 'compromiso', 'renta', 'luz', 'comida', 'ingreso', 'socorro', 'group', 'calificas', 'nerio', 'beneficio'}

def norm(w):
    w = unicodedata.normalize('NFD', w.lower())
    w = ''.join(c for c in w if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^a-z0-9$]', '', w)

def build_subs():
    ww = json.load(open(os.path.join(BASE, 'words.json')))
    st = SCRIPT.split()
    a = [norm(x) for x in st]; b = [norm(x['w']) for x in ww]
    times = [None] * len(st)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal':
            for k in range(i2 - i1): times[i1 + k] = (ww[j1 + k]['s'], ww[j1 + k]['e'])
        elif tag == 'replace' and (i2 - i1) == (j2 - j1):
            for k in range(i2 - i1): times[i1 + k] = (ww[j1 + k]['s'], ww[j1 + k]['e'])
        elif tag == 'replace':
            s0, e0 = ww[j1]['s'], ww[j2 - 1]['e']; n = i2 - i1
            for k in range(n): times[i1 + k] = (s0 + (e0 - s0) * k / n, s0 + (e0 - s0) * (k + 1) / n)
    # interpolar huecos
    for i in range(len(st)):
        if times[i] is None:
            p = next((times[j][1] for j in range(i - 1, -1, -1) if times[j]), 0)
            q = next((times[j][0] for j in range(i + 1, len(st)) if times[j]), p + .3)
            times[i] = (p, max(p + .05, (p + q) / 2))
    # trozos
    chunks = []; cur = []
    small = {'a', 'la', 'de', 'y', 'en', 'un', 'tu', 'el', 'o', 'que', 'se', 'su', 'los', 'las', 'con', 'una', 'del', 'por', 'para', 'le', 'les', 'no', 'si', 'lo', 'sin', 'como'}
    for i, w in enumerate(st):
        cur.append(i)
        txt = ' '.join(st[j] for j in cur)
        end_punct = bool(re.search(r'[.,?!…:]$', w))
        nxt = st[i + 1] if i + 1 < len(st) else None
        full = len(cur) >= 3 or len(txt) >= 15
        if end_punct or nxt is None or (full and norm(w) not in small) or len(txt) >= 24:
            chunks.append(cur); cur = []
    subs = []
    for ci, c in enumerate(chunks):
        t0 = times[c[0]][0]; t1 = times[c[-1]][1] + 0.25
        if ci + 1 < len(chunks):
            nt = times[chunks[ci + 1][0]][0]
            t1 = nt if nt - t1 < 0.6 else t1
        words = [(re.sub(r'[¿?¡!.,…:]', '', st[j]).upper() if False else st[j].upper(), times[j][0], norm(st[j]) in KEY) for j in c]
        subs.append((t0, t1, words))
    return subs

def word_img(text, active, key):
    size = 76
    if active:
        t = timg(text, size, OBS, 'ExtraBold')
        return cached(('wa', text), lambda: (lambda c: (c.alpha_composite(t, (16, 4)), c)[1])(card(t.width + 32, t.height + 8, GOLD, None, 0, 18).copy()))
    col = GOLDL if key else IVORY
    return timg(text, size, col, 'ExtraBold', stroke=7, sc=(5, 6, 8))

def draw_subs(base, t, subs, cy=1400):
    for t0, t1, words in subs:
        if t0 <= t < t1:
            ims = []
            for k, (w, ws, key) in enumerate(words):
                nxt = words[k + 1][1] if k + 1 < len(words) else t1
                active = ws <= t < max(nxt, ws + 0.12)
                ims.append(word_img(w, active, key))
            sp = 18; tw = sum(i.width for i in ims) + sp * (len(ims) - 1)
            sc = min(1.0, 980 / tw)
            pop = 0.86 + 0.14 * eob(prog(t, t0, 0.14))
            row = Image.new('RGBA', (tw, max(i.height for i in ims)))
            x = 0
            for i in ims:
                row.alpha_composite(i, (x, (row.height - i.height) // 2)); x += i.width + sp
            put(base, row, W / 2, cy, sc * (pop if t0 > 0 else 1), clamp((t - t0) / 0.06 + 0.3) if t0 > 0 else 1)
            return

# ---------------------------------------------------------------- logo
LOGO = Image.open(os.path.join(BASE, 'assets', 'sg_logo.png')).convert('RGBA')
def logo(wd):
    return cached(('logo', wd), lambda: LOGO.resize((wd, int(LOGO.height * wd / LOGO.width)), Image.LANCZOS))

def shimmer(im, p):
    """banda de luz diagonal recorriendo el logo, p en [0,1]"""
    w, h = im.size
    band = Image.new('L', (w, h)); d = ImageDraw.Draw(band)
    x = -w * 0.4 + p * w * 1.8; bw = w * 0.16
    d.polygon([(x, 0), (x + bw, 0), (x + bw - h * 0.5, h), (x - h * 0.5, h)], fill=200)
    band = band.filter(ImageFilter.GaussianBlur(18))
    band = ImageChops.multiply(band, im.getchannel('A'))
    wl = Image.new('RGBA', (w, h), (255, 250, 230, 0)); wl.putalpha(band)
    out = im.copy(); out.alpha_composite(wl); return out

# ---------------------------------------------------------------- escenas
def donut(pct, R=250, th=52):
    s = 2; S = (R + th) * 2 * s
    im = Image.new('RGBA', (S, S)); d = ImageDraw.Draw(im)
    bb = [th * s, th * s, S - th * s, S - th * s]
    d.arc(bb, 0, 360, fill=(40, 42, 50), width=th * s)
    if pct > 0.002:
        d.arc(bb, -90, -90 + 360 * pct, fill=GOLD, width=th * s)
    return im.resize((S // s, S // s), Image.LANCZOS)

def scene(L, t):
    """Dibuja la escena activa en L. Devuelve nombre de escena."""
    # ---------- 1 HOOK
    if t < 4.5:
        # anillo pulsante
        for k in range(2):
            ph = ((t * 1.1 + k * 0.5) % 1.0)
            r = 120 + ph * 520
            ring = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(ring)
            d.ellipse([W / 2 - r, 760 - r, W / 2 + r, 760 + r], outline=ALERTB + (int(120 * (1 - ph)),), width=6)
            L.alpha_composite(ring)
        if t < 1.62:
            s = 1.0 + 0.07 * (1 - eo(prog(t, 0, 0.3)))
            put(L, timg('SI MAÑANA', 128, IVORY), W / 2, 640, s)
            put(L, glow(timg('FALTAS TÚ…', 150, 'gold'), key='faltas'), W / 2, 800, s)
        else:
            p = eob(prog(t, 1.62, 0.3))
            put(L, glow(timg('¿CUÁNTOS DÍAS?', 118, 'gold'), key='cdias'), W / 2, 330, 0.6 + 0.4 * p, prog(t, 1.62, .12))
            put(L, icon('calendar', 460), W / 2, 760, 0.5 + 0.5 * p, prog(t, 1.62, .15))
            n = 1 + int(clamp((t - 2.0) / 0.4, 0, 6))
            flip = 1 - 0.18 * (1 - eo(((t - 2.0) % 0.4) / 0.15)) if t > 2.0 else 1
            put(L, timg(str(n), 230, IVORY), W / 2, 845, (0.5 + 0.5 * p) * flip, prog(t, 1.62, .15))
            put(L, timg('DÍAS', 46, OBS, track=6), W / 2, 648, 0.5 + 0.5 * p, prog(t, 1.62, .15))
            put(L, timg('para pagar el funeral', 54, IVORY, 'SemiBold'), W / 2, 1100, 1, prog(t, 2.6, .3))
        return 'hook'
    # ---------- 2 MESES vs DÍAS
    if t < 6.8:
        a = prog(t, 4.5, .15)
        dim = 1 - 0.45 * prog(t, 5.95, .2)
        put(L, timg('MESES', 190, GRAPH), W / 2, 560, 1 + 0.15 * (1 - eo(prog(t, 4.5, .25))), a * dim)
        sp = eo(prog(t, 4.96, .25))
        if sp > 0:
            d = ImageDraw.Draw(L); w = 640 * sp
            d.line([W / 2 - 320, 590, W / 2 - 320 + w, 540], fill=ALERTB, width=22)
        if t >= 5.92:
            p = prog(t, 5.92, .2)
            s = 2.2 - 1.2 * eo(p)
            put(L, glow(timg('DÍAS', 300, 'gold'), 30, key='dias300'), W / 2, 900, s, clamp(p * 3))
            put(L, timg('NO EN MESES. EN DÍAS.', 50, IVORY, 'Bold', track=4), W / 2, 1130, 1, prog(t, 6.2, .25))
        return 'meses'
    # ---------- 3 FACTURA FUNERARIA
    if t < 9.8:
        p = eo(prog(t, 6.8, .35))
        cx = W / 2 + (1 - p) * 900
        inv = icon('invoice', 560)
        put(L, inv, cx, 680, 1, 1, -4 * (1 - p))
        put(L, timg('FACTURA FUNERARIA', 40, GOLDL, track=3), cx, 680 - 228, 1)
        put(L, timg('TOTAL ESTIMADO', 30, (60, 60, 60), 'Bold'), cx, 680 + 150, 1)
        val = int(8300 * eo(prog(t, 7.1, 1.1)))
        put(L, timg(f'${val:,}', 92, OBS), cx, 680 + 215, 1)
        if t >= 7.9:
            ps = prog(t, 7.9, .18)
            st = pill('VENCE EN DÍAS', 64, IVORY, ALERTB, 40, 16)
            put(L, st, W / 2 + 40, 600, 1.8 - 0.8 * eo(ps), clamp(ps * 2), 12)
        put(L, timg('La funeraria no espera', 58, IVORY, 'Bold'), W / 2, 1110, 1, prog(t, 7.2, .3))
        put(L, timg('Costo medio de funeral con velatorio y entierro · NFDA 2023', 26, GRAPH, 'Regular'), W / 2, 1185, 1, prog(t, 7.6, .4))
        return 'factura'
    # ---------- 4 RENTA LUZ COMIDA - INGRESO
    if t < 15.6:
        put(L, timg('Y LLEGAN TAMBIÉN…', 66, IVORY), W / 2, 330, 1, prog(t, 9.88, .25))
        items = [('RENTA', 11.25, 'house'), ('LUZ', 12.2, None), ('COMIDA', 12.9, None)]
        shake = 0
        if t > 14.16: shake = math.sin(t * 60) * 10 * math.exp(-(t - 14.16) * 5)
        for k, (lab, t0, ic) in enumerate(items):
            if t < t0: continue
            p = prog(t, t0, .3)
            y = 540 + k * 190
            c = card(800, 160, CARD, None, 0, 26, GOLD).copy()
            tt = timg(lab, 70, IVORY); c.alpha_composite(tt, (60, (160 - tt.height) // 2))
            pl = pill('PENDIENTE', 32, IVORY, ALERT, 22, 8); c.alpha_composite(pl, (800 - pl.width - 34, (160 - pl.height) // 2))
            put(L, c, W / 2 - (1 - eo(p)) * 1000 + shake, y, 0.9 + 0.1 * eob(p))
        if t >= 14.16:
            p = prog(t, 14.16, .2)
            put(L, pill('–1 INGRESO EN CASA', 72, IVORY, ALERTB, 46, 20), W / 2, 1150, 1.6 - 0.6 * eo(p), clamp(p * 3))
        return 'cuentas'
    # ---------- 5 ESTADÍSTICA 44%
    if t < 23.8:
        put(L, timg('Fuente: LIMRA & Life Happens · Insurance Barometer Study', 26, GRAPH, 'Regular'), W / 2, 215, 1, prog(t, 16, .4))
        put(L, timg('CASI LA MITAD', 70, IVORY), W / 2, 320, 1, prog(t, 15.7, .2))
        pf = eio(prog(t, 15.75, 1.3))
        pulse = 1 + (0.04 * math.sin((t - 21.3) * 12) * math.exp(-(t - 21.3) * 2) if t > 21.3 else 0)
        put(L, donut(0.44 * pf), W / 2, 650, (0.8 + 0.2 * eob(prog(t, 15.6, .35))) * pulse)
        put(L, glow(timg(f'{int(round(44 * pf))}%', 150, 'gold'), 20), W / 2, 650, pulse)
        put(L, timg('de las familias en EE.UU.', 50, IVORY, 'SemiBold'), W / 2, 965, 1, prog(t, 16.6, .3))
        if t >= 18.8:
            put(L, timg('EN APUROS EN MENOS DE 6 MESES', 46, GOLDL, track=2), W / 2, 1060, 1, prog(t, 18.8, .3))
            for m in range(6):
                drain = prog(t, 19.3 + (5 - m) * 0.35, 0.3)
                col = tuple(int(GOLD[i] * (1 - drain) + ALERTB[i] * drain) for i in range(3))
                bx = W / 2 - 3 * 140 + m * 140 + 70
                c = card(116, 90, col, None, 0, 16)
                put(L, c, bx, 1170, 1 - 0.12 * drain, (1 - 0.55 * drain) * prog(t, 18.9 + m * 0.05, .2))
        return 'stat'
    # ---------- 6 BOLSILLO
    if t < 27.6:
        p = eob(prog(t, 23.8, .35))
        put(L, timg('IMAGÍNATE…', 66, IVORY), W / 2, 330, 1, prog(t, 23.9, .25))
        put(L, icon('wallet', 400), W / 2, 680, 0.6 + 0.4 * p)
        if t >= 25.4:
            for k in range(5):
                q = prog(t, 25.4 + k * 0.18, 1.1)
                if q <= 0 or q >= 1: continue
                bx = W / 2 + (k - 2) * 120 * q + math.sin(k * 3) * 30
                by = 600 - q * 520
                put(L, icon('bill', 190), bx, by, 1, 1 - q ** 2, (k - 2) * 25 * q)
        if t >= 26.4:
            put(L, timg('UN FUNERAL', 100, IVORY), W / 2, 1010, 1 + 0.2 * (1 - eo(prog(t, 26.4, .2))), prog(t, 26.4, .1))
        if t >= 27.15:
            put(L, glow(timg('DE SU BOLSILLO', 104, 'gold'), key='bolsillo'), W / 2, 1130, 1 + 0.3 * (1 - eo(prog(t, 27.15, .2))), prog(t, 27.15, .1))
        return 'bolsillo'
    # ---------- 7 LAS SALIDAS DE SIEMPRE
    if t < 37.3:
        put(L, timg('LAS SALIDAS DE SIEMPRE', 62, 'gold'), W / 2, 320, 1, prog(t, 28.2, .25))
        rows = [('VACIAR LOS AHORROS', 'Años de esfuerzo, en días', 'coins', 30.9),
                ('ENDEUDARSE', 'Con una tarjeta de crédito', 'card', 32.5),
                ('PEDIR AYUDA', 'A familiares que también están justos', 'people', 34.4)]
        for k, (a, b, ic, t0) in enumerate(rows):
            if t < t0: continue
            p = prog(t, t0, .3); y = 530 + k * 230
            bad = prog(t, 35.84 + k * 0.12, .2)
            c = card(900, 200, CARD, ALERTB if bad > 0 else None, 4, 30).copy()
            c.alpha_composite(icon(ic, 130), (36, 35))
            c.alpha_composite(timg(a, 54, IVORY), (196, 38))
            c.alpha_composite(timg(b, 32, GRAPH, 'SemiBold'), (198, 118))
            sh = math.sin(t * 70) * 9 * math.exp(-(t - 35.84) * 6) if t > 35.84 else 0
            put(L, c, W / 2 + (1 - eo(p)) * (1100 if k % 2 == 0 else -1100) + sh, y, 1)
            if bad > 0:
                put(L, icon('x', 96), W / 2 + 400, y - 80, 0.4 + 0.6 * eob(bad), clamp(bad * 3))
        return 'salidas'
    # ---------- 8 PROGRAMA DE GASTOS FINALES
    if t < 50.3:
        if t < 38.2:  # anticipación
            p = prog(t, 37.3, .9)
            put(L, timg('POR ESO EXISTE…', 76, IVORY), W / 2, 760, 1 + 0.06 * p, prog(t, 37.35, .2))
            return 'pre'
        m = eio(prog(t, 39.9, .55))  # mover arriba
        p = eob(prog(t, 38.2, .4))
        put(L, glow(icon('shield', 300), 30, key='shield'), W / 2, 520 - 300 * m, (0.3 + 0.7 * p) * (1 - 0.55 * m))
        put(L, timg('PROGRAMA DE', 66, IVORY, track=4), W / 2, 790 - 470 * m, 1 - 0.3 * m, prog(t, 38.25, .2))
        put(L, glow(timg('GASTOS FINALES', 116, 'gold'), key='gf'), W / 2, 900 - 480 * m, (1 - 0.38 * m) * (1 + 0.25 * (1 - eo(prog(t, 38.4, .25)))), prog(t, 38.4, .12))
        items = [([('Beneficio listo', GOLDL), ('para ese momento', IVORY)], 40.4),
                 ([('Aportes', IVORY), ('garantizados', GOLDL), ('de por vida', IVORY)], 43.2),
                 ([('Sin', IVORY), ('evaluación médica', GOLDL)], 44.9),
                 ([('Opción de', IVORY), ('aprobación garantizada', GOLDL)], 47.5)]
        for k, (segs, t0) in enumerate(items):
            if t < t0: continue
            q = prog(t, t0, .3); y = 600 + k * 160
            c = card(920, 128, CARD, None, 0, 26).copy()
            c.alpha_composite(icon('check', 84), (24, 22))
            r = rich(segs, 44, 'Bold', 14)
            sc = min(1, 770 / r.width)
            if sc < 1: r = r.resize((int(r.width * sc), int(r.height * sc)), Image.LANCZOS)
            c.alpha_composite(r, (132, (128 - r.height) // 2))
            put(L, c, W / 2 + (1 - eo(q)) * 60, y, 0.9 + 0.1 * eob(q), clamp(q * 2.5))
        return 'programa'
    # ---------- 9 PRECIO
    if t < 60.4:
        put(L, timg('DISEÑADOS PARA', 52, IVORY, track=4), W / 2, 300, 1, prog(t, 50.45, .2))
        put(L, glow(timg('INGRESOS FIJOS', 104, 'gold'), key='if'), W / 2, 400, 1 + 0.2 * (1 - eo(prog(t, 52.6, .25))), prog(t, 52.6, .12))
        put(L, timg('PODRÍAN COMENZAR DESDE', 40, GOLDL, 'Bold', track=3), W / 2, 590, 1, prog(t, 54.0, .25))
        if t >= 55.05:
            a = timg('$1', 250, 'gold')
            s1 = 1 + 0.5 * (1 - eo(prog(t, 55.05, .2)))
            if t < 56.1:
                put(L, glow(a, 24, key='p1'), W / 2, 770, s1)
            else:
                full = glow(timg('$1–$2', 250, 'gold'), 24, key='p12')
                put(L, full, W / 2, 770, 1 + 0.12 * (1 - eo(prog(t, 56.1, .2))))
        put(L, timg('AL DÍA*', 76, IVORY), W / 2, 940, 1, prog(t, 56.3, .2))
        chips = [('CALIFICACIÓN', 57.8), ('SALUD', 58.9), ('EDAD', 59.8)]
        if t >= 57.0:
            put(L, timg('*Según tu', 34, GRAPH, 'SemiBold'), W / 2, 1050, 1, prog(t, 57.0, .2))
        ims = [pill(c, 36, GOLDL, CARD, 26, 12, 'Bold', GOLD) for c, _ in chips]
        tw = sum(i.width for i in ims) + 24 * 2; x = W / 2 - tw / 2
        for i, (c, t0) in zip(ims, chips):
            if t >= t0:
                put(L, i, x + i.width / 2, 1140, 0.6 + 0.4 * eob(prog(t, t0, .25)), prog(t, t0, .1))
            x += i.width + 24
        return 'precio'
    # ---------- 10 TIEMPO / PAZ
    if t < 65.8:
        if t < 63.0:
            q = prog(t, 62.05, .45)
            put(L, icon('invoice', 380), W / 2, 640, (1 - 0.9 * eio(q)) * (0.8 + 0.2 * eob(prog(t, 60.45, .35))), 1 - q, 200 * q)
            put(L, timg('UNA CUENTA', 92, IVORY), W / 2, 960, 1, (1 - q) * prog(t, 61.4, .2))
            put(L, timg('POR PAGAR', 92, ALERTB), W / 2, 1065, 1, (1 - q) * prog(t, 61.85, .2))
            if t >= 62.0:
                put(L, icon('x', 170), W / 2, 640, 0.5 + 0.5 * eob(prog(t, 62.0, .25)), 1 - prog(t, 62.7, .3))
        else:
            slow = 1 + 0.03 * (t - 63)
            put(L, timg('LES DEJAS', 70, IVORY, track=6), W / 2, 450, slow, prog(t, 63.05, .35))
            put(L, glow(timg('TIEMPO', 210, 'gold'), 34, key='tiempo'), W / 2, 640, slow, prog(t, 63.5, .45))
            put(L, timg('PARA DESPEDIRTE', 70, IVORY, track=4), W / 2, 830, slow, prog(t, 64.1, .4))
            put(L, glow(timg('EN PAZ', 170, 'gold'), 34, key='paz'), W / 2, 1000, slow, prog(t, 64.75, .5))
        return 'paz'
    # ---------- 11 PRESENTACIÓN
    if t < 68.75:
        p = eob(prog(t, 65.8, .5))
        lg = logo(720)
        sh = prog(t, 66.1, 1.2)
        if 0 < sh < 1: lg = shimmer(lg, sh)
        put(L, glow(lg, 40, GOLD, 0.45) if False else lg, W / 2, 620, 0.75 + 0.25 * p, clamp(prog(t, 65.8, .25)))
        put(L, timg('NERIO SOCORRO', 92, IVORY), W / 2, 1010, 1, prog(t, 66.1, .3))
        put(L, timg('ASESOR FINANCIERO · SOCORRO GROUP', 34, GOLDL, 'Bold', track=3), W / 2, 1090, 1, prog(t, 67.5, .3))
        return 'logo'
    # ---------- 12 CTA FINAL
    put(L, logo(400), W / 2, 250, 0.8 + 0.2 * eob(prog(t, 68.75, .4)))
    put(L, timg('¿QUIERES SABER', 72, IVORY), W / 2, 470, 1, prog(t, 68.8, .2))
    put(L, glow(timg('SI CALIFICAS?', 112, 'gold'), key='calif'), W / 2, 575, 1 + 0.2 * (1 - eo(prog(t, 69.45, .25))), prog(t, 69.45, .12))
    chips = [('GRATIS', 71.7), ('EN ESPAÑOL', 72.6), ('SIN COMPROMISO', 73.6)]
    ims = [pill(c, 34, IVORY, CARD, 24, 12, 'Bold', GOLD) for c, _ in chips]
    tw = sum(i.width for i in ims) + 20 * 2; x = W / 2 - tw / 2
    for i, (c, t0) in zip(ims, chips):
        if t >= t0: put(L, i, x + i.width / 2, 715, 0.6 + 0.4 * eob(prog(t, t0, .25)), prog(t, t0, .1))
        x += i.width + 20
    put(L, timg('ESCRÍBEME O LLÁMAME', 42, IVORY, 'Bold', track=3), W / 2, 830, 1, prog(t, 70.3, .25))
    def btn():
        b = card(900, 170, GOLD, None, 0, 85)
        b = grad_fill(b, GOLDL, GOLD)
        b.alpha_composite(icon('phone', 96), (70, 37))
        tt = timg('(832) 577-2305', 88, OBS); b.alpha_composite(tt, (180, (170 - tt.height) // 2 - 4))
        return b
    bp = prog(t, 70.3, .35)
    pulse = 1 + 0.035 * math.sin((t - 70.3) * 5.5) if t > 70.8 else 1
    put(L, glow(cached('btn', btn), 26, GOLD, 0.6, key='btnglow'), W / 2, 960, (0.6 + 0.4 * eob(bp)) * pulse, clamp(bp * 3))
    w = cached('web', lambda: rich([('socorrogroupUS.com', IVORY)], 56, 'Bold'))
    wc = cached('webc', lambda: (lambda c: (c.alpha_composite(icon('globe', 64), (30, 18)), c.alpha_composite(w, (114, (100 - w.height) // 2)), c)[2])(card(w.width + 150, 100, CARD, GOLD, 3, 50).copy()))
    put(L, wc, W / 2, 1110, 1, prog(t, 71.0, .3))
    if t >= 74.4:
        q = prog(t, 74.4, .4)
        put(L, timg('WhatsApp · Llamada · Mensaje de texto', 40, GOLDL, 'SemiBold'), W / 2, 1330, 1, q)
        put(L, timg('Licenciado en TX · FL · CA · IN · OH · VA · MI · NM', 32, IVORY, 'Regular'), W / 2, 1400, 1, q)
        put(L, timg('Nerio Socorro, agente de seguros licenciado. Socorro Group.', 24, GRAPH, 'Regular'), W / 2, 1470, 1, q)
        put(L, timg('Planes sujetos a calificación, suscripción y disponibilidad por estado.', 24, GRAPH, 'Regular'), W / 2, 1503, 1, q)
    return 'cta'

CUTS = [4.5, 6.8, 9.8, 15.6, 23.8, 27.6, 37.3, 38.2, 50.3, 60.4, 63.0, 65.8, 68.75]
SHAKES = [(0.0, 10), (6.12, 18), (7.9, 10), (14.16, 14), (27.15, 10), (35.84, 14), (38.2, 20), (55.05, 8)]
FLASH = [(6.0, GOLDL, .35), (38.2, GOLDL, .7), (65.8, GOLDL, .45)]

BG_RED = None; BG_GOLD = None; SUBS = None
def init():
    global BG_RED, BG_GOLD, SUBS
    BG_RED = make_bg((70, 20, 18), (W / 2, H * 0.42), 0.55)
    BG_GOLD = make_bg((95, 72, 30), (W / 2, H * 0.36), 0.6)
    SUBS = build_subs()

def frame(i):
    t = i / FPS
    mix = clamp((t - 37.6) / 1.0)
    if 60.4 <= t < 63.0: mix = 0.6
    bg = BG_RED if mix <= 0 else (BG_GOLD if mix >= 1 else Image.blend(BG_RED, BG_GOLD, mix))
    fr = bg.copy()
    particles(fr, t, GOLD if t > 37.5 else (190, 120, 70))
    L = Image.new('RGBA', (W, H))
    scene(L, t)
    fr.alpha_composite(L)
    # cámara: punch + deriva + sacudida
    z = 1.003 + 0.01 * (1 + math.sin(t * 0.35))
    last = max([c for c in CUTS if c <= t] + [0])
    z += 0.07 * (1 - eo(prog(t, last, 0.28))) if t - last < 0.3 else 0
    ox = oy = 0.0
    for ts, amp in SHAKES:
        if 0 <= t - ts < 0.45:
            k = amp * math.exp(-(t - ts) * 9)
            ox += math.sin((t - ts) * 95) * k; oy += math.cos((t - ts) * 77) * k
    if abs(z - 1) > 0.002 or abs(ox) + abs(oy) > 0.5:
        if abs(ox) + abs(oy) > 0.5: z = max(z, 1.035)
        cw, ch = W / z, H / z
        x0 = clamp((W - cw) / 2 + ox, 0, W - cw); y0 = clamp((H - ch) / 2 + oy, 0, H - ch)
        fr = fr.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))
    for ts, col, s in FLASH:
        if 0 <= t - ts < 0.25:
            a = s * (1 - (t - ts) / 0.25)
            fr = Image.blend(fr, Image.new('RGBA', (W, H), col + (255,)), a)
    # capa fija: marca superior, barra de progreso, subtítulos
    if 6.8 <= t < 65.8 and not (37.3 <= t < 40.2):
        a = min(prog(t, 6.8, .3), 1)
        put(fr, logo(150), 105, 120, 1, a * 0.95)
        put(fr, timg('SOCORRO GROUP', 26, GOLDL, 'Bold', track=4), 200, 120, 1, a, anchor='l')
    d = ImageDraw.Draw(fr)
    d.rectangle([0, 0, int(W * t / DUR), 9], fill=GOLD)
    draw_subs(fr, t, SUBS)
    return fr.convert('RGB')

def worker(idx, n, out):
    init()
    total = int(DUR * FPS)
    a = total * idx // n; b = total * (idx + 1) // n
    cmd = ['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
           '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', str(FPS), out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(a, b):
        p.stdin.write(frame(i).tobytes())
        if (i - a) % 150 == 0: print(f'[w{idx}] {i - a}/{b - a}', flush=True)
    p.stdin.close(); p.wait()

if __name__ == '__main__':
    if sys.argv[1] == 'still':
        init()
        for ts in sys.argv[2:]:
            frame(int(float(ts) * FPS)).save(os.path.join(BASE, 'stills', f'f_{float(ts):05.1f}.jpg'), quality=85)
    elif sys.argv[1] == 'subs':
        init()
        for s in SUBS: print(f'{s[0]:6.2f}-{s[1]:6.2f}', ' '.join(w for w, _, _ in s[2]))
    else:
        worker(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])

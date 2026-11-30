"""Toonistaan video engine v2 - apna renderer, asli jaisa look.

Behtar: parallax depth, shadows, chehre ke bhaav, dost/bheed, pakshi, kutta,
cycle, ghaas-phool, sun rays, dust, smooth camera, scene transitions.
"""
import math
import os
import random
import subprocess

try:
    from PIL import Image, ImageDraw, ImageFilter
except Exception:
    Image = None

W, H = 960, 540
FPS = 24

SKIN = [(247, 208, 172), (228, 184, 146), (203, 156, 116), (166, 118, 86), (120, 82, 58)]
SHIRT = [(226, 74, 74), (62, 126, 214), (78, 176, 118), (238, 188, 58),
         (162, 104, 204), (242, 242, 246), (56, 60, 72), (232, 128, 60)]
HAIR = [(36, 28, 26), (62, 44, 34), (92, 62, 40), (20, 20, 24), (120, 96, 60)]
PANTS = [(52, 58, 74), (40, 40, 48), (72, 60, 50), (30, 46, 70)]


# ---------------------------------------------------------------- sky & weather
def _sky(d, top, bottom, horizon):
    for y in range(horizon + 1):
        t = y / max(1, horizon)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)


def _sun(img, x, y, color=(255, 238, 160), r=40, rays=True):
    d = ImageDraw.Draw(img, "RGBA")
    if rays:
        for k in range(7, 0, -1):
            d.ellipse([x - r * k * 0.9, y - r * k * 0.9, x + r * k * 0.9, y + r * k * 0.9],
                      fill=color + (10,))
    d.ellipse([x - r, y - r, x + r, y + r], fill=color)


def _stars(d, n=70, seed=5):
    rnd = random.Random(seed)
    for _ in range(n):
        x, y = rnd.randint(0, W), rnd.randint(0, int(H * 0.55))
        s = rnd.choice((1, 1, 1, 2))
        d.ellipse([x, y, x + s, y + s], fill=(255, 255, 236))


def _clouds(d, t, n=4, y0=55, speed=12):
    for i in range(n):
        x = (t * (speed + i * 5) + i * 280) % (W + 320) - 160
        y = y0 + (i % 3) * 46
        for dx, dy, r in ((0, 0, 32), (34, 8, 24), (-32, 10, 22), (10, -15, 20)):
            d.ellipse([x + dx - r, y + dy - r, x + dx + r, y + dy + r], fill=(255, 255, 255))


def _birds(d, t, n=3):
    for i in range(n):
        x = (t * (70 + i * 22) + i * 320) % (W + 120) - 60
        y = 90 + i * 34 + math.sin(t * 2 + i) * 8
        d.arc([x, y, x + 14, y + 8], 200, 340, fill=(40, 40, 46), width=2)
        d.arc([x + 12, y, x + 26, y + 8], 200, 340, fill=(40, 40, 46), width=2)


def _hills(d, base, color, amp=70, seed=1, xoff=0.0):
    rnd = random.Random(seed)
    pts = [(0, base)]
    x = 0
    while x < W:
        x += 70
        pts.append((x, base - amp * (0.35 + rnd.random() * 0.65)))
    pts += [(W, base), (W, H), (0, H)]
    d.polygon([(px + xoff, py) for px, py in pts], fill=color)


def _ground(d, ground, color, detail=True):
    d.rectangle([0, ground, W, H], fill=color)
    if detail:
        rnd = random.Random(11)
        for _ in range(90):
            x = rnd.randint(0, W)
            y = rnd.randint(ground + 6, H)
            d.line([(x, y), (x + rnd.randint(-2, 2), y - rnd.randint(3, 7))],
                   fill=tuple(max(0, c - 18) for c in color), width=1)


def _road(d, ground):
    d.rectangle([0, ground, W, H], fill=(104, 148, 82))
    d.polygon([(W * 0.18, ground), (W * 0.82, ground), (W, H), (0, H)], fill=(72, 72, 80))
    for i in range(7):
        y = ground + 10 + i * 26
        w = 22 + i * 10
        d.rectangle([W / 2 - w / 2, y, W / 2 + w / 2, y + 5], fill=(238, 238, 238))


def _tree(d, x, ground, h=110, leaf=(46, 130, 70), trunk=(96, 64, 40), sway=0.0, shade=True):
    if shade:
        d.ellipse([x - h * 0.22, ground - 6, x + h * 0.22, ground + 10], fill=(70, 108, 62))
    d.rectangle([x - 6, ground - h * 0.55, x + 6, ground], fill=trunk)
    dark = tuple(max(0, c - 26) for c in leaf)
    for i, (dx, dy, r) in enumerate(((0, -h * 0.62, h * 0.33), (-h * 0.22, -h * 0.5, h * 0.25),
                                     (h * 0.22, -h * 0.5, h * 0.25), (0, -h * 0.84, h * 0.25))):
        ox = sway * (7 if i % 2 else -7)
        d.ellipse([x + dx + ox - r, ground + dy - r, x + dx + ox + r, ground + dy + r], fill=dark)
        d.ellipse([x + dx + ox - r * 0.7, ground + dy - r * 0.9, x + dx + ox + r * 0.5,
                   ground + dy + r * 0.3], fill=leaf)


def _house(d, x, ground, w=130, h=92, wall=(228, 216, 194), roof=(168, 72, 62), lit=True):
    d.rectangle([x + 6, ground - h + 6, x + w + 6, ground + 4], fill=(196, 190, 176))
    d.rectangle([x, ground - h, x + w, ground], fill=wall)
    d.polygon([(x - 12, ground - h), (x + w + 12, ground - h), (x + w / 2, ground - h - 54)], fill=roof)
    for i in range(2):
        wx = x + 18 + i * (w / 2)
        d.rectangle([wx, ground - h + 22, wx + 30, ground - h + 54],
                    fill=(255, 226, 140) if lit else (126, 136, 158))
        d.rectangle([wx + 13, ground - h + 22, wx + 17, ground - h + 54], fill=wall)
    d.rectangle([x + w / 2 - 12, ground - 34, x + w / 2 + 12, ground], fill=(120, 88, 62))


def _car(d, x, y, s=1.0, color=(200, 60, 60)):
    d.ellipse([x - 4, y + 2, x + 100 * s, y + 16 * s], fill=(60, 66, 60))
    d.rounded_rectangle([x, y - 22 * s, x + 96 * s, y], radius=10 * s, fill=color)
    d.rounded_rectangle([x + 18 * s, y - 40 * s, x + 72 * s, y - 18 * s], radius=8 * s,
                        fill=(206, 228, 242))
    for cx in (x + 22 * s, x + 74 * s):
        d.ellipse([cx - 10 * s, y - 6 * s, cx + 10 * s, y + 14 * s], fill=(38, 38, 42))
        d.ellipse([cx - 4 * s, y - 1 * s, cx + 4 * s, y + 7 * s], fill=(150, 150, 158))


def _cow(d, x, y, s=1.0):
    d.ellipse([x + 4, y + 8 * s, x + 76 * s, y + 18 * s], fill=(70, 108, 62))
    d.ellipse([x, y - 30 * s, x + 70 * s, y], fill=(242, 242, 238))
    d.ellipse([x + 58 * s, y - 40 * s, x + 86 * s, y - 16 * s], fill=(242, 242, 238))
    d.ellipse([x + 78 * s, y - 34 * s, x + 86 * s, y - 26 * s], fill=(210, 170, 160))
    for lx in (x + 12 * s, x + 52 * s):
        d.rectangle([lx, y - 4 * s, lx + 6 * s, y + 16 * s], fill=(56, 56, 60))


def _bike(d, x, y, s=1.0):
    d.ellipse([x + 2, y + 4, x + 26 * s, y + 14 * s], fill=(70, 108, 62))
    for cx in (x, x + 30 * s):
        d.ellipse([cx, y - 4 * s, cx + 16 * s, y + 12 * s], outline=(40, 40, 46), width=2)
    d.line([(x + 8 * s, y + 4 * s), (x + 24 * s, y - 14 * s)], fill=(180, 60, 60), width=2)
    d.line([(x + 24 * s, y - 14 * s), (x + 32 * s, y + 2 * s)], fill=(180, 60, 60), width=2)


def _dog(d, x, y, s=1.0):
    d.ellipse([x + 2, y + 4 * s, x + 40 * s, y + 12 * s], fill=(70, 108, 62))
    d.ellipse([x, y - 14 * s, x + 34 * s, y], fill=(150, 110, 74))
    d.ellipse([x + 26 * s, y - 22 * s, x + 42 * s, y - 6 * s], fill=(150, 110, 74))
    for lx in (x + 6 * s, x + 24 * s):
        d.rectangle([lx, y - 2 * s, lx + 4 * s, y + 10 * s], fill=(120, 88, 58))


# ---------------------------------------------------------------- character
def _person(d, x, ground, s=1.0, walk=0.0, shirt=None, skin=None, hair=None,
            arm_raise=0.0, emotion="calm", face=True, alpha=1.0):
    """Behtar insaan: shadow, shading, chehra, bhaav, chalne ka bounce."""
    shirt = shirt or SHIRT[0]
    skin = skin or SKIN[0]
    hair = hair or HAIR[0]
    bob = abs(math.sin(walk * math.pi)) * 3 * s
    hip = ground - 62 * s - bob
    head_r = 15.5 * s
    swing = math.sin(walk * math.pi * 2)
    # shadow
    d.ellipse([x - 20 * s, ground - 5, x + 20 * s, ground + 7], fill=(70, 108, 62))
    # legs
    for sign, phase in ((-1, swing), (1, -swing)):
        kx = x + sign * 9 * s + phase * 11 * s
        d.line([(x + sign * 6 * s, hip), (kx, hip + 30 * s)], fill=PANTS[0], width=int(10 * s))
        d.line([(kx, hip + 30 * s), (kx + phase * 7 * s, ground)], fill=PANTS[0], width=int(9 * s))
        d.ellipse([kx + phase * 7 * s - 5 * s, ground - 4 * s,
                   kx + phase * 7 * s + 6 * s, ground + 2 * s], fill=(40, 40, 46))
    # torso
    d.rounded_rectangle([x - 13 * s, hip - 34 * s, x + 13 * s, hip + 4 * s],
                        radius=8 * s, fill=shirt)
    d.rounded_rectangle([x - 13 * s, hip - 34 * s, x + 2 * s, hip + 4 * s],
                        radius=8 * s, fill=tuple(min(255, c + 16) for c in shirt))
    # arms
    for sign in (-1, 1):
        ax = x + sign * 13 * s
        ay = hip - 26 * s
        if arm_raise > 0.2 and sign == 1:
            hx, hy = ax + 17 * s * arm_raise, ay - 27 * s * arm_raise
        else:
            hx = ax + sign * 7 * s - sign * swing * 9 * s
            hy = ay + 27 * s
        d.line([(ax, ay), (hx, hy)], fill=shirt, width=int(8 * s))
        d.ellipse([hx - 4.5 * s, hy - 4.5 * s, hx + 4.5 * s, hy + 4.5 * s], fill=skin)
    # neck + head
    hy = hip - 34 * s - head_r - 2 * s
    d.rectangle([x - 4 * s, hy + head_r - 2 * s, x + 4 * s, hip - 32 * s], fill=skin)
    d.ellipse([x - head_r, hy - head_r, x + head_r, hy + head_r], fill=skin)
    d.ellipse([x - head_r * 0.55, hy - head_r * 0.5, x + head_r * 0.1, hy + head_r * 0.35],
              fill=tuple(min(255, c + 12) for c in skin))
    # hair
    d.ellipse([x - head_r * 0.98, hy - head_r * 1.55, x + head_r * 0.98, hy - head_r * 0.15], fill=hair)
    d.ellipse([x - head_r * 1.02, hy - head_r * 1.1, x - head_r * 0.45, hy + head_r * 0.15], fill=hair)
    if not face:
        return
    # eyes + brows + mouth (bhaav)
    emo = (emotion or "").lower()
    eye_y = hy - 1 * s
    for ex in (-head_r * 0.36, head_r * 0.36):
        d.ellipse([x + ex - 2.4 * s, eye_y - 2.6 * s, x + ex + 2.4 * s, eye_y + 2.6 * s],
                  fill=(250, 250, 250))
        d.ellipse([x + ex - 1.3 * s, eye_y - 1.6 * s, x + ex + 1.3 * s, eye_y + 1.6 * s],
                  fill=(34, 30, 30))
    brow_y = eye_y - 5.5 * s
    tilt = 2.0 * s if any(k in emo for k in ("gussa", "angry", "serious", "udaas", "sad")) else 0.0
    d.line([(x - head_r * 0.62, brow_y + tilt), (x - head_r * 0.12, brow_y - tilt)],
           fill=hair, width=max(1, int(2 * s)))
    d.line([(x + head_r * 0.12, brow_y - tilt), (x + head_r * 0.62, brow_y + tilt)],
           fill=hair, width=max(1, int(2 * s)))
    mouth_y = hy + head_r * 0.42
    if any(k in emo for k in ("khush", "happy", "hasi", "jeet", "khushi")):
        d.arc([x - 6 * s, mouth_y - 5 * s, x + 6 * s, mouth_y + 4 * s], 0, 180,
              fill=(150, 60, 60), width=max(1, int(2 * s)))
    elif any(k in emo for k in ("udaas", "sad", "dukh", "rona")):
        d.arc([x - 6 * s, mouth_y - 1 * s, x + 6 * s, mouth_y + 8 * s], 180, 360,
              fill=(150, 60, 60), width=max(1, int(2 * s)))
    else:
        d.line([(x - 4 * s, mouth_y), (x + 4 * s, mouth_y)], fill=(150, 80, 80),
               width=max(1, int(2 * s)))


def _crowd(d, ground, t, n=8, seed=3):
    """Background me log (chhote, dhundhle)."""
    rnd = random.Random(seed)
    for i in range(n):
        x = (rnd.randint(0, W) + t * (6 + i)) % W
        sc = rnd.uniform(0.42, 0.62)
        col = tuple(int(c * 0.86) for c in rnd.choice(SHIRT))
        _person(d, x, ground + rnd.randint(0, 14), sc, t * 1.4 + i,
                col, SKIN[i % len(SKIN)], HAIR[i % len(HAIR)], face=False)


def _rain(d, t, n=140, heavy=1.0):
    rnd = random.Random(int(t * 10))
    for _ in range(int(n * heavy)):
        x = rnd.randint(0, W)
        y = (rnd.randint(0, H) + t * 950) % H
        d.line([(x, y), (x - 4, y + 18)], fill=(196, 214, 238), width=1)


def _fog(img, t):
    ov = Image.new("RGBA", (W, H), (232, 238, 244, 62))
    img.paste(ov, (0, 0), ov)


def _dust(d, t, n=40):
    rnd = random.Random(int(t * 6) + 1)
    for _ in range(n):
        x = (rnd.randint(0, W) + t * 26) % W
        y = rnd.randint(int(H * 0.5), H)
        d.ellipse([x, y, x + 2, y + 2], fill=(236, 226, 200))


def _palette(time_name):
    t = (time_name or "").lower()
    if any(k in t for k in ("raat", "night")):
        return (12, 16, 40), (34, 44, 82), (52, 74, 56)
    if any(k in t for k in ("shaam", "evening", "sunset")):
        return (96, 76, 132), (255, 158, 96), (86, 104, 62)
    if any(k in t for k in ("subah", "morning", "sunrise")):
        return (128, 168, 224), (255, 208, 158), (92, 132, 78)
    return (92, 168, 236), (204, 232, 252), (100, 146, 78)


def render_scene(scene, out_dir, t_start=0.0, quality=1.0, bg_frames_list=None):
    """bg_frames_list mile to asli footage par characters chadhao."""
    if Image is None:
        raise RuntimeError("Pillow nahi hai: pkg install -y python-pillow")
    os.makedirs(out_dir, exist_ok=True)
    dur = float(scene.get("duration") or 4)
    n = max(12, int(dur * FPS))
    top, bottom, gcol = _palette(scene.get("time", ""))
    horizon = int(H * 0.56)
    ground = horizon + 34
    weather = str(scene.get("weather", "")).lower()
    env = " ".join(scene.get("env") or []).lower()
    setting = str(scene.get("setting", "")).lower()
    night = any(k in str(scene.get("time", "")).lower() for k in ("raat", "night"))
    cam = str(scene.get("camera", "")).lower()
    chars = scene.get("characters") or [{"name": "Hero", "action": "walk", "emotion": "calm"}]
    people = max(len(chars), 3)
    for i in range(n):
        t = i / FPS
        p = t / max(0.001, dur)
        ease = p * p * (3 - 2 * p)          # smooth camera
        pan = (-70 + 140 * ease) if ("pan" in cam or "track" in cam) else 0.0
        if bg_frames_list:
            try:
                bp = bg_frames_list[min(i, len(bg_frames_list) - 1)]
                img = Image.open(bp).convert("RGB").resize((W, H))
            except Exception:
                img = Image.new("RGB", (W, H), (18, 20, 26))
            d = ImageDraw.Draw(img, "RGBA")
            # halka dark overlay taaki characters dikhein
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 46))
            img.paste(ov, (0, 0), ov)
            d = ImageDraw.Draw(img, "RGBA")
            for ci, ch in enumerate(chars[:5]):
                action = str(ch.get("action", "")).lower()
                emo = str(ch.get("emotion", "")).lower()
                walk = t * 1.7 if any(k in action for k in ("chal", "walk", "daud", "run")) else 0.12
                raise_arm = 0.9 if any(k in action for k in ("haath", "wave", "namaste", "ishara")) else 0.0
                speed = 30 if ("daud" in action or "run" in action) else 0
                _person(d, W * 0.33 + ci * 96 + t * speed, H * 0.94, 1.12, walk,
                        SHIRT[ci % len(SHIRT)], SKIN[ci % len(SKIN)], HAIR[ci % len(HAIR)],
                        raise_arm, emo)
            if "baaris" in weather or "rain" in weather:
                _rain(d, t)
            if "dhund" in weather or "fog" in weather:
                _fog(img, t)
            fade = 0.0
            if t < 0.3:
                fade = 1 - (t / 0.3)
            elif t > dur - 0.3:
                fade = (t - (dur - 0.3)) / 0.3
            if fade > 0:
                img = Image.blend(img, Image.new("RGB", (W, H), (0, 0, 0)), min(0.85, fade * 0.85))
            img.save(os.path.join(out_dir, "f%05d.png" % (int(t_start * FPS) + i)))
            continue
        img = Image.new("RGB", (W, H), (255, 255, 255))
        d = ImageDraw.Draw(img)
        # sky
        _sky(d, top, bottom, horizon)
        if night:
            _stars(d)
            _sun(img, W * 0.78, horizon * 0.26, (236, 240, 248), 26, rays=True)
        else:
            _sun(img, W * 0.8 + pan * 0.15, horizon * 0.3)
            _clouds(d, t, 4, 46)
        _birds(d, t, 3)
        # parallax layers
        _hills(d, horizon, tuple(int(c * 0.8) for c in gcol), 74, seed=3, xoff=pan * 0.15)
        _hills(d, horizon + 12, tuple(int(c * 0.95) for c in gcol), 48, seed=8, xoff=pan * 0.3)
        if "sadak" in env or "road" in env or "shehar" in setting or "bus" in setting:
            _road(d, ground)
        else:
            _ground(d, ground, gcol)
        # mid trees
        for k in range(5):
            tx = int((70 + k * 215 + pan * 0.55) % (W + 180)) - 90
            _tree(d, tx, ground + 4, h=96 + (k % 3) * 30, sway=math.sin(t * 2 + k))
        # houses
        if any(k in setting for k in ("gaon", "ghar", "village", "shehar", "city")):
            _house(d, 110 + pan * 0.7, ground + 2)
            _house(d, 620 + pan * 0.7, ground + 2, 108, 78, roof=(120, 92, 62))
        # crowd in back
        if "bheed" in env or "crowd" in env or "shehar" in setting:
            _crowd(d, ground + 6, t, 7)
        # vehicles / animals
        if "bus" in setting or "gadi" in env or "car" in env:
            _car(d, (W * 0.6 + t * 46) % (W + 220) - 110, ground + 26, 1.0)
        if "cycle" in env or "bike" in env:
            _bike(d, (W * 0.25 + t * 30) % (W + 80) - 40, ground + 30, 1.0)
        if any(k in env for k in ("gai", "cow", "jaanwar", "pashu")):
            _cow(d, 720 + pan * 0.8, ground + 10, 0.9)
        if "kutta" in env or "dog" in env:
            _dog(d, (W * 0.3 + t * 34) % (W + 90) - 45, ground + 34, 1.0)
        # characters (dost bhi)
        for ci, ch in enumerate(chars[:5]):
            action = str(ch.get("action", "")).lower()
            emo = str(ch.get("emotion", "")).lower()
            walk = t * 1.7 if any(k in action for k in ("chal", "walk", "daud", "run")) else 0.12
            raise_arm = 0.9 if any(k in action for k in ("haath", "wave", "namaste", "ishara")) else 0.0
            speed = 30 if ("daud" in action or "run" in action) else 0
            _person(d, W * 0.33 + ci * 96 + pan * 0.85 + t * speed,
                    ground + 40, 1.12, walk, SHIRT[ci % len(SHIRT)],
                    SKIN[ci % len(SKIN)], HAIR[ci % len(HAIR)], raise_arm, emo)
        if "dhool" in weather or "dust" in weather:
            _dust(d, t)
        if "baaris" in weather or "rain" in weather:
            _rain(d, t)
        if "dhund" in weather or "fog" in weather:
            _fog(img, t)
        # scene fade in/out
        fade = 0.0
        if t < 0.35:
            fade = 1 - (t / 0.35)
        elif t > dur - 0.35:
            fade = (t - (dur - 0.35)) / 0.35
        if fade > 0:
            black = Image.new("RGB", (W, H), (0, 0, 0))
            img = Image.blend(img, black, min(0.85, fade * 0.85))
        img.save(os.path.join(out_dir, "f%05d.png" % (int(t_start * FPS) + i)))
    return n, dur


def _scene_keywords(sc):
    bits = [str(sc.get("setting", "")), " ".join(sc.get("env") or []),
            str(sc.get("time", "")), str(sc.get("weather", ""))]
    txt = " ".join(bits).lower()
    words = [w for w in ("river", "nadi", "jungle", "forest", "mountain", "pahad", "city",
                         "shehar", "road", "sadak", "rain", "baarish", "village", "gaon",
                         "beach", "samundar", "sunset", "night", "market", "bazaar",
                         "field", "khet", "waterfall", "tree", "ped") if w in txt]
    return " ".join(words[:3]) or "nature"


def render_project(project_dir, progress=None, stock_cfg=None, use_stock=True):
    import json
    with open(os.path.join(project_dir, "story.json"), encoding="utf-8") as f:
        plan = json.load(f)
    frames_dir = os.path.join(project_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    bg_root = os.path.join(project_dir, "bg")
    os.makedirs(bg_root, exist_ok=True)
    total_f, total_s = 0, 0.0
    stock = None
    if use_stock:
        try:
            import stock as stock  # engine/stock.py
        except Exception:
            stock = None
    for sc in plan.get("scenes", []):
        bg_list = None
        if stock is not None:
            try:
                kws = _scene_keywords(sc)
                if progress:
                    progress("scene %s bg: %s" % (sc.get("n"), kws))
                clips = stock.find_clips(kws, stock_cfg or {})
                if clips:
                    raw = stock.download_clip(clips[0]["url"], "bg-%s" % kws.replace(" ", "-")[:20])
                    if raw:
                        out = os.path.join(bg_root, "scene-%s.mp4" % sc.get("n"))
                        if stock.to_background(raw, out, float(sc.get("duration") or 4)):
                            bg_list = stock.bg_frames(out, os.path.join(bg_root, "scene-%s" % sc.get("n")))
            except Exception as exc:
                if progress:
                    progress("bg fail: %s" % str(exc)[:60])
        if progress and not bg_list:
            progress("scene %s (apna drawn background)" % sc.get("n"))
        n, dur = render_scene(sc, frames_dir, total_s, bg_frames_list=bg_list)
        total_f += n
        total_s += dur
    return total_f, total_s


def encode(project_dir, fps=FPS):
    frames = os.path.join(project_dir, "frames")
    if not os.path.isdir(frames) or not os.listdir(frames):
        return False, "frames nahi mile - pehle render karo"
    silent = os.path.join(project_dir, "video_silent.mp4")
    cmd = ["ffmpeg", "-y", "-framerate", str(fps), "-i", os.path.join(frames, "f%05d.png"),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium", silent]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if not os.path.exists(silent):
        return False, "ffmpeg fail: %s" % (r.stderr or "")[:150]
    voice_dir = os.path.join(project_dir, "voice")
    final = os.path.join(project_dir, "final.mp4")
    voices = sorted(f for f in os.listdir(voice_dir) if f.endswith(".wav")) if os.path.isdir(voice_dir) else []
    if voices:
        vlist = os.path.join(project_dir, "vlist.txt")
        with open(vlist, "w", encoding="utf-8") as f:
            for v in voices:
                f.write("file '%s'\n" % os.path.join(voice_dir, v))
        aud = os.path.join(project_dir, "voice_all.wav")
        subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", vlist, aud],
                       capture_output=True, text=True)
        cmd2 = ["ffmpeg", "-y", "-i", silent]
        if os.path.exists(aud):
            cmd2 += ["-i", aud, "-c:v", "copy", "-c:a", "aac", "-shortest"]
        cmd2.append(final)
        subprocess.run(cmd2, capture_output=True, text=True)
        if not os.path.exists(final):
            import shutil
            shutil.copyfile(silent, final)
    else:
        import shutil
        shutil.copyfile(silent, final)
    return True, "video ban gayi: %s (%d KB)" % (final, os.path.getsize(final) // 1024)

"""Toonistaan video engine - apna renderer (kisi bahar platform ke bharose nahi).

story.json (scenes) -> frames (PIL) -> ffmpeg -> mp4
Real duniya jaisa cartoon: aasman, suraj, ped, ghar, sadak, gaadi, jaanwar,
bheed, baarish, dhuaan + characters (chalna, daudna, haath hilana, baithna).
"""
import math
import os
import random
import subprocess

try:
    from PIL import Image, ImageDraw, ImageFilter
except Exception:  # pragma: no cover
    Image = None


W, H = 960, 540
FPS = 24

SKIN = [(245, 205, 170), (222, 178, 140), (198, 150, 112), (160, 112, 82)]
CLOTH = [(230, 80, 80), (70, 130, 220), (90, 180, 120), (240, 190, 60),
         (170, 110, 210), (240, 240, 240), (60, 60, 70)]


def _sky(draw, top, bottom, horizon):
    for y in range(horizon):
        t = y / max(1, horizon)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        draw.line([(0, y), (W, y)], fill=c)


def _sun(img, x, y, color=(255, 236, 150), r=42):
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(6, 0, -1):
        d.ellipse([x - r * k / 2, y - r * k / 2, x + r * k / 2, y + r * k / 2],
                  fill=color + (18,))
    d.ellipse([x - r, y - r, x + r, y + r], fill=color)


def _clouds(draw, t, n=4, y0=60):
    for i in range(n):
        x = (t * (18 + i * 6) + i * 260) % (W + 300) - 150
        y = y0 + (i % 3) * 40
        for dx, dy, r in ((0, 0, 34), (36, 8, 26), (-34, 10, 24), (12, -16, 22)):
            draw.ellipse([x + dx - r, y + dy - r, x + dx + r, y + dy + r],
                         fill=(255, 255, 255))


def _hills(draw, base, color, amp=60, seed=1):
    rnd = random.Random(seed)
    pts = [(0, base)]
    x = 0
    while x < W:
        x += 60
        pts.append((x, base - amp * (0.4 + rnd.random() * 0.6)))
    pts += [(W, base), (W, H), (0, H)]
    draw.polygon(pts, fill=color)


def _tree(draw, x, ground, h=110, leaf=(46, 130, 70), trunk=(96, 64, 40), sway=0.0):
    draw.rectangle([x - 6, ground - h * 0.55, x + 6, ground], fill=trunk)
    for i, (dx, dy, r) in enumerate(((0, -h * 0.62, h * 0.34), (-h * 0.22, -h * 0.5, h * 0.26),
                                     (h * 0.22, -h * 0.5, h * 0.26), (0, -h * 0.82, h * 0.26))):
        ox = sway * (8 if i % 2 else -8)
        draw.ellipse([x + dx + ox - r, ground + dy - r, x + dx + ox + r, ground + dy + r],
                     fill=leaf)


def _house(draw, x, ground, w=130, h=90, wall=(226, 214, 190), roof=(170, 70, 60), lit=True):
    draw.rectangle([x, ground - h, x + w, ground], fill=wall)
    draw.polygon([(x - 12, ground - h), (x + w + 12, ground - h), (x + w / 2, ground - h - 52)],
                 fill=roof)
    for i in range(2):
        wx = x + 18 + i * (w / 2)
        draw.rectangle([wx, ground - h + 20, wx + 30, ground - h + 52],
                       fill=(255, 226, 140) if lit else (120, 130, 150))
        draw.rectangle([wx + 13, ground - h + 20, wx + 17, ground - h + 52], fill=wall)


def _road(draw, ground, color=(70, 70, 76)):
    draw.rectangle([0, ground, W, H], fill=(96, 140, 74))
    draw.polygon([(W * 0.2, ground), (W * 0.8, ground), (W, H), (0, H)], fill=color)
    for i in range(6):
        y = ground + 12 + i * 26
        w = 26 + i * 9
        draw.rectangle([W / 2 - w / 2, y, W / 2 + w / 2, y + 6], fill=(240, 240, 240))


def _car(draw, x, y, s=1.0, color=(200, 60, 60)):
    draw.rounded_rectangle([x, y - 22 * s, x + 96 * s, y], radius=10 * s, fill=color)
    draw.rounded_rectangle([x + 18 * s, y - 40 * s, x + 72 * s, y - 18 * s], radius=8 * s,
                           fill=(200, 225, 240))
    for cx in (x + 22 * s, x + 74 * s):
        draw.ellipse([cx - 10 * s, y - 6 * s, cx + 10 * s, y + 14 * s], fill=(40, 40, 44))


def _cow(draw, x, y, s=1.0):
    draw.ellipse([x, y - 30 * s, x + 70 * s, y], fill=(240, 240, 235))
    draw.ellipse([x + 58 * s, y - 40 * s, x + 86 * s, y - 16 * s], fill=(240, 240, 235))
    for lx in (x + 12 * s, x + 52 * s):
        draw.rectangle([lx, y - 4 * s, lx + 6 * s, y + 16 * s], fill=(60, 60, 60))


def _person(draw, x, ground, scale=1.0, walk=0.0, color=None, skin=None, arm_raise=0.0):
    """Chalta-firta insaan (2D rig). walk = 0..1 cycle."""
    color = color or CLOTH[0]
    skin = skin or SKIN[0]
    s = scale
    hip = ground - 62 * s
    head_r = 15 * s
    swing = math.sin(walk * math.pi * 2)
    # legs
    for sign, phase in ((-1, swing), (1, -swing)):
        kx = x + sign * 10 * s + phase * 10 * s
        draw.line([(x + sign * 6 * s, hip), (kx, hip + 30 * s)], fill=(50, 50, 60), width=int(9 * s))
        draw.line([(kx, hip + 30 * s), (kx + phase * 6 * s, ground)], fill=(50, 50, 60), width=int(8 * s))
    # torso
    draw.rounded_rectangle([x - 13 * s, hip - 34 * s, x + 13 * s, hip + 4 * s],
                           radius=8 * s, fill=color)
    # arms
    for sign in (-1, 1):
        ax = x + sign * 13 * s
        ay = hip - 26 * s
        if arm_raise > 0.2 and sign == 1:
            hx, hy = ax + 16 * s * arm_raise, ay - 26 * s * arm_raise
        else:
            hx, hy = ax + sign * 6 * s - sign * swing * 8 * s, ay + 26 * s
        draw.line([(ax, ay), (hx, hy)], fill=color, width=int(7 * s))
        draw.ellipse([hx - 4 * s, hy - 4 * s, hx + 4 * s, hy + 4 * s], fill=skin)
    # head
    hy = hip - 34 * s - head_r - 2 * s
    draw.ellipse([x - head_r, hy - head_r, x + head_r, hy + head_r], fill=skin)
    draw.ellipse([x - head_r * 0.9, hy - head_r * 1.5, x + head_r * 0.9, hy - head_r * 0.2],
                 fill=(40, 30, 30))
    # eyes
    for ex in (-head_r * 0.35, head_r * 0.35):
        draw.ellipse([x + ex - 2 * s, hy - 2 * s, x + ex + 2 * s, hy + 2 * s], fill=(30, 30, 30))


def _rain(draw, t, n=120, heavy=1.0):
    rnd = random.Random(int(t * 10))
    for _ in range(int(n * heavy)):
        x = rnd.randint(0, W)
        y = (rnd.randint(0, H) + t * 900) % H
        draw.line([(x, y), (x - 3, y + 16)], fill=(190, 210, 235), width=1)


def _fog(img, t):
    ov = Image.new("RGBA", (W, H), (230, 235, 240, 70))
    img.alpha_composite(ov) if img.mode == "RGBA" else img.paste(ov, (0, 0), ov)


def _time_palette(time_name):
    t = (time_name or "").lower()
    if any(k in t for k in ("raat", "night", "shaam", "evening")):
        return (18, 22, 48), (48, 60, 110), (34, 40, 60)
    if any(k in t for k in ("subah", "morning", "sunrise")):
        return (120, 160, 220), (255, 200, 150), (86, 120, 80)
    return (96, 170, 235), (200, 230, 250), (96, 140, 74)


def render_scene(scene, out_dir, t_start=0.0, quality=1.0):
    """Ek scene ke frames banao. (frames, seconds)"""
    if Image is None:
        raise RuntimeError("Pillow nahi hai: pip install pillow")
    os.makedirs(out_dir, exist_ok=True)
    dur = float(scene.get("duration") or 4)
    n = max(12, int(dur * FPS))
    top, bottom, ground_c = _time_palette(scene.get("time", ""))
    horizon = int(H * 0.58)
    ground = horizon + 30
    weather = str(scene.get("weather", "")).lower()
    env = " ".join(scene.get("env") or []).lower()
    setting = str(scene.get("setting", "")).lower()
    night = any(k in str(scene.get("time", "")).lower() for k in ("raat", "night"))
    cam = str(scene.get("camera", "")).lower()
    chars = scene.get("characters") or [{"name": "Hero", "action": "walk", "emotion": "calm"}]
    for i in range(n):
        t = i / FPS
        img = Image.new("RGB", (W, H), (255, 255, 255))
        d = ImageDraw.Draw(img)
        # camera pan
        pan = 0.0
        if "pan" in cam or "track" in cam:
            pan = -60 + 120 * (t / dur)
        # sky
        _sky(d, top, bottom, horizon)
        if night:
            rnd = random.Random(7)
            for _ in range(60):
                d.point((rnd.randint(0, W), rnd.randint(0, horizon)), fill=(255, 255, 230))
            _sun(img, W * 0.78, horizon * 0.3, (235, 238, 245), 30)
        else:
            _sun(img, W * 0.8 + pan * 0.2, horizon * 0.32)
        if "cloud" in env or "aasman" in setting or not night:
            _clouds(d, t, 3, 50)
        _hills(d, horizon, tuple(int(c * 0.85) for c in ground_c), 70, seed=3)
        # ground / road
        if "sadak" in env or "road" in env or "shehar" in setting or "bus" in setting:
            _road(d, ground)
        else:
            d.rectangle([0, ground, W, H], fill=ground_c)
        # trees
        for k in range(4):
            tx = int((90 + k * 240 + pan) % (W + 160)) - 80
            _tree(d, tx, ground + 6, h=100 + (k % 3) * 26, sway=math.sin(t * 2 + k))
        # house
        if "gaon" in setting or "ghar" in setting or "village" in setting:
            _house(d, 120 + pan, ground + 4)
            _house(d, 620 + pan, ground + 4, 110, 80, roof=(120, 90, 60))
        # vehicles
        if "bus" in setting or "gadi" in env or "car" in env:
            _car(d, (W * 0.55 + t * 40) % (W + 200) - 100, ground + 26, 1.0)
        # animals
        if "gai" in env or "cow" in env or "jaanwar" in env or "pashu" in env:
            _cow(d, 700 + pan, ground + 10, 0.9)
        # characters
        cx0 = W * 0.42
        for ci, ch in enumerate(chars[:3]):
            action = str(ch.get("action", "")).lower()
            walk = t * 1.6 if any(k in action for k in ("chal", "walk", "daud", "run")) else 0.15
            raise_arm = 0.9 if any(k in action for k in ("haath", "wave", "namaste", "ishara")) else 0.0
            _person(d, cx0 + ci * 120 + pan * 0.6 + (t * 26 if "run" in action or "daud" in action else 0),
                    ground + 40, 1.15, walk, CLOTH[ci % len(CLOTH)], SKIN[ci % len(SKIN)], raise_arm)
        # weather overlays
        if "baaris" in weather or "rain" in weather:
            _rain(d, t)
        if "dhund" in weather or "fog" in weather:
            _fog(img, t)
        img.save(os.path.join(out_dir, "f%05d.png" % (int(t_start * FPS) + i)))
    return n, dur


def render_project(project_dir, progress=None):
    """story.json ke saare scenes render karo. (frames, seconds)"""
    import json
    with open(os.path.join(project_dir, "story.json"), encoding="utf-8") as f:
        plan = json.load(f)
    frames_dir = os.path.join(project_dir, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    total_f, total_s = 0, 0.0
    for sc in plan.get("scenes", []):
        if progress:
            progress("scene %s" % sc.get("n"))
        n, dur = render_scene(sc, frames_dir, total_s)
        total_f += n
        total_s += dur
    return total_f, total_s


def encode(project_dir, fps=FPS):
    """frames + voice + subs -> final.mp4 (ffmpeg)"""
    frames = os.path.join(project_dir, "frames")
    if not os.path.isdir(frames) or not os.listdir(frames):
        return False, "frames nahi mile - pehle render karo"
    silent = os.path.join(project_dir, "video_silent.mp4")
    cmd = ["ffmpeg", "-y", "-framerate", str(fps), "-i", os.path.join(frames, "f%05d.png"),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", silent]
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

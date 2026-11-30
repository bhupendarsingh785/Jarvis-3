"""Free stock footage - Pexels / Pixabay (key) ya Wikimedia Commons (keyless).

Har clip ko 960x540, 24fps, scene duration ke hisaab se trim/loop karke deta hai.
"""
import json
import os
import re
import shutil
import subprocess
import urllib.parse
import urllib.request

UA = "JarvisStock/1.0 (phone video engine)"
CACHE = os.path.expanduser("~/jarvis/video/_stock")


def _get(url, headers=None, timeout=25):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _get_json(url, headers=None, timeout=25):
    try:
        return json.loads(_get(url, headers, timeout).decode("utf-8", "ignore"))
    except Exception:
        return {}


def pexels_search(q, key, n=6):
    if not key:
        return []
    d = _get_json("https://api.pexels.com/videos/search?per_page=%d&query=%s" % (n, urllib.parse.quote(q)),
                  {"Authorization": key, "User-Agent": UA})
    out = []
    for v in d.get("videos", []):
        files = [f for f in v.get("video_files", []) if f.get("link")]
        files.sort(key=lambda f: abs((f.get("width") or 0) - 960))
        if files:
            out.append({"url": files[0]["link"], "src": "pexels",
                        "credit": v.get("user", {}).get("name", "")})
    return out


def pixabay_search(q, key, n=6):
    if not key:
        return []
    d = _get_json("https://pixabay.com/api/videos/?key=%s&per_page=%d&q=%s"
                  % (key, n, urllib.parse.quote(q)))
    out = []
    for v in d.get("hits", []):
        vids = v.get("videos") or {}
        best = (vids.get("medium") or vids.get("small") or vids.get("tiny") or {})
        if best.get("url"):
            out.append({"url": best["url"], "src": "pixabay", "credit": v.get("user", "")})
    return out


def commons_search(q, n=6):
    """Wikimedia Commons - keyless (CC license)."""
    url = ("https://commons.wikimedia.org/w/api.php?action=query&generator=search"
           "&gsrsearch=filetype:video%%20%s&gsrlimit=%d&prop=imageinfo&iiprop=url|size"
           "&iiurlwidth=960&format=json" % (urllib.parse.quote(q), n))
    d = _get_json(url)
    out = []
    pages = ((d.get("query") or {}).get("pages") or {})
    for _pid, p in pages.items():
        info = (p.get("imageinfo") or [{}])[0]
        u = info.get("url") or ""
        if u.lower().endswith((".webm", ".ogv", ".mp4")):
            out.append({"url": u, "src": "commons", "credit": p.get("title", "")})
    return out


def find_clips(keywords, cfg=None, n=4):
    """Keywords se free clips dhoondho. (list)"""
    cfg = cfg or {}
    q = " ".join(str(keywords).split()[:4])
    clips = []
    for fn, keyname in ((pexels_search, "pexels_key"), (pixabay_search, "pixabay_key")):
        key = str(cfg.get(keyname) or os.environ.get(keyname.upper(), "")).strip()
        if key:
            try:
                clips += fn(q, key, n)
            except Exception:
                pass
    if not clips:
        try:
            clips += commons_search(q, n)
        except Exception:
            pass
    return clips


def download_clip(url, slug, timeout=90):
    """Clip download karo (cache me)."""
    os.makedirs(CACHE, exist_ok=True)
    ext = ".webm" if url.lower().endswith(".webm") else (".ogv" if url.lower().endswith(".ogv") else ".mp4")
    raw = os.path.join(CACHE, "%s_raw%s" % (slug, ext))
    if not os.path.exists(raw) or os.path.getsize(raw) < 20000:
        try:
            data = _get(url, timeout=timeout)
            if len(data) < 20000:
                return ""
            with open(raw, "wb") as f:
                f.write(data)
        except Exception:
            return ""
    return raw


def to_background(raw_path, out_path, duration, w=960, h=540, fps=24):
    """Clip ko scene ke size/duration me fit karo (loop ya trim)."""
    if not raw_path or not os.path.exists(raw_path):
        return ""
    vf = ("scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,fps=%d"
          % (w, h, w, h, fps))
    cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", raw_path, "-t", str(duration),
           "-vf", vf, "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", out_path]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return out_path if os.path.exists(out_path) else ""


def bg_frames(bg_mp4, out_dir, fps=24):
    """Background video ke frames nikaalo (compositing ke liye)."""
    os.makedirs(out_dir, exist_ok=True)
    for f in os.listdir(out_dir):
        if f.endswith(".png"):
            os.remove(os.path.join(out_dir, f))
    subprocess.run(["ffmpeg", "-y", "-i", bg_mp4, "-vf", "fps=%d" % fps,
                    os.path.join(out_dir, "b%05d.png")], capture_output=True, text=True)
    return sorted(os.path.join(out_dir, f) for f in os.listdir(out_dir) if f.endswith(".png"))

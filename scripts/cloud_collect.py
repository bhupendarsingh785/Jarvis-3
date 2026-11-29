"""Cloud collector - GitHub Actions (ya kisi bhi server) par chalta hai.
Phone par load nahi padta. Data vault/ folder me save karta hai."""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

UA = "JarvisCloud/1.0"
OUT = "vault"


def get_json(url, timeout=25, tries=3):
    """JSON fetch - 429 par ruk kar dobara."""
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "ignore"))
        except Exception as exc:
            code = getattr(exc, "code", 0)
            if code == 429:
                time.sleep(3 + i * 4)
                continue
            time.sleep(1)
    return {}


def fetch(url, timeout=20, limit=20000):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(limit * 3).decode("utf-8", "ignore")
        raw = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.S | re.I)
        txt = re.sub(r"<[^>]+>", " ", raw)
        txt = re.sub(r"&[a-z]+;", " ", txt)
        return re.sub(r"\s+", " ", txt).strip()[:limit]
    except Exception:
        return ""


def wiki(topic, lang="en"):
    q = urllib.parse.quote(topic.replace(" ", "_")[:80])
    url = "https://%s.wikipedia.org/api/rest_v1/page/summary/%s" % (lang, q)
    try:
        d = get_json(url, timeout=20)
        ex = d.get("extract") or ""
        if len(ex) < 200:
            return ""
        title = d.get("title") or topic
        return "## %s\n\n%s\n\nSource: %s" % (title, ex, url)
    except Exception:
        return ""


def wiki_full(topic, lang="en"):
    q = urllib.parse.quote(topic.replace(" ", "_")[:80])
    url = "https://%s.wikipedia.org/w/api.php?action=query&prop=extracts&explaintext=1&format=json&titles=%s" % (lang, q)
    try:
        d = get_json(url, timeout=25)
        pages = (d.get("query") or {}).get("pages") or {}
        for _pid, page in pages.items():
            ex = page.get("extract") or ""
            if len(ex) > 300:
                return "## %s\n\n%s\n\nSource: https://%s.wikipedia.org/wiki/%s" % (
                    page.get("title", topic), ex[:9000], lang, q)
    except Exception:
        pass
    return ""


def ddg(topic):
    q = urllib.parse.quote(topic)
    html = fetch("https://html.duckduckgo.com/html/?q=%s" % q, limit=8000)
    urls = re.findall(r'uddg=([^&"]+)', html)
    out = []
    for u in urls[:6]:
        try:
            out.append(urllib.parse.unquote(u))
        except Exception:
            pass
    return out


def clean_name(t):
    return re.sub(r"[^a-zA-Z0-9]+", "-", t.lower()).strip("-")[:60] or "topic"


def wiki_search_title(topic, lang="en"):
    q = urllib.parse.quote(topic)
    url = ("https://%s.wikipedia.org/w/api.php?action=query&list=search&srlimit=1&format=json&srsearch=%s"
           % (lang, q))
    try:
        d = get_json(url, timeout=20)
        hits = ((d.get("query") or {}).get("search") or [])
        if hits:
            return hits[0].get("title", "")
    except Exception:
        pass
    return ""


def collect(topic, per_topic=2):
    """Ek topic -> saved files count."""
    os.makedirs(OUT, exist_ok=True)
    slug = clean_name(topic)
    got = 0
    body = wiki_full(topic) or wiki(topic)
    if not body or len(body) < 400:
        title = wiki_search_title(topic) or wiki_search_title(topic, "hi")
        if title:
            body = wiki_full(title) or wiki(title)
    if not body or len(body) < 400:
        title_hi = wiki_search_title(topic, "hi")
        if title_hi:
            body = wiki_full(title_hi, "hi")
    if body and len(body) > 400:
        path = os.path.join(OUT, "%s.md" % slug)
        with open(path, "w", encoding="utf-8") as f:
            f.write("# %s\n\n%s\n" % (topic, body))
        got += 1
    if got < per_topic:
        for url in ddg(topic)[:per_topic]:
            if "wikipedia.org" in url:
                continue
            txt = fetch(url, limit=7000)
            if len(txt) < 600:
                continue
            path = os.path.join(OUT, "%s-%d.md" % (slug, got + 1))
            with open(path, "w", encoding="utf-8") as f:
                f.write("# %s\n\nSource: %s\n\n%s\n" % (topic, url, txt))
            got += 1
            if got >= per_topic:
                break
    return got


def main():
    args = {"topics": [], "per_topic": 2}
    if len(sys.argv) > 1:
        try:
            args.update(json.loads(sys.argv[1]))
        except Exception:
            args["topics"] = [x.strip() for x in sys.argv[1].split(",") if x.strip()]
    topics = args.get("topics") or []
    per = int(args.get("per_topic", 2))
    if not topics:
        print("koi topic nahi mila")
        return
    total = 0
    for i, t in enumerate(topics, 1):
        n = collect(t, per)
        total += n
        print("[%d/%d] %s -> %d file" % (i, len(topics), t[:60], n))
        time.sleep(1.5)
    print("TOTAL: %d file" % total)


if __name__ == "__main__":
    main()

"""One-off Snapmaker U1 archive. Run again to resume; requires Python 3.11+ and lxml."""
import hashlib
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, unquote, urljoin, urlsplit
from urllib.request import Request, urlopen

from lxml import html

from update import LIVE, NEXT

ROOT = NEXT if os.environ.get("U1_WIKI_STAGE")=="1" else LIVE
BASE = "https://wiki.snapmaker.com"
SEEDS = {f"{BASE}/{lang}/{path}" for lang in ("en", "zh")
         for path in ("snapmaker_u1", "snapmaker_u1/troubleshooting/u1_error_codes")}
SEEDS.add(BASE + "/en/FAQ/u1")
LOCK = threading.Lock()
STATE = ROOT / "manifest.json"
STYLE = """body{max-width:960px;margin:2em auto;padding:0 1em;font:17px/1.6 system-ui}
img,video{max-width:100%;height:auto}table{border-collapse:collapse;display:block;overflow:auto}
td,th{border:1px solid #aaa;padding:.4em}pre{overflow:auto;background:#eee;padding:1em}
a{color:#1263a0}nav{border-bottom:1px solid #ddd;padding-bottom:1em}"""


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_bytes(data)
    tmp.replace(path)


def article(url):
    u = urlsplit(url)
    return u.netloc == "wiki.snapmaker.com" and bool(re.fullmatch(
        r"/(?:en|zh)/(?:snapmaker_u1(?:/.*)?|FAQ/u1)", u.path.rstrip("/"), re.I))


def resource(url):
    u = urlsplit(url)
    if u.netloc == "s3.us-west-2.amazonaws.com":
        return u.path.startswith("/snapmaker.com/download/manual/Snapmaker+U1+") and u.path.endswith(".pdf")
    return u.netloc == "wiki.snapmaker.com" and bool(re.search(
        r"\.(?:png|jpe?g|webp|svg|gif|avif|pdf|mp4|webm|mov|stl|3mf|zip|xlsx|docx)$", u.path, re.I))


def local(url):
    path = urlsplit(url).path
    key = hashlib.sha256(url.encode()).hexdigest()[:16]
    if resource(url):
        return ROOT / "assets" / (key + Path(path).suffix.lower())
    slug = re.sub(r"[^a-zA-Z0-9_-]", "_", path.rstrip("/").split("/")[-1])[:64]
    return ROOT / "raw" / path[1:3] / f"{slug}-{key}.html"


def fetch(url, refresh=False):
    dest = local(url)
    if dest.is_file() and not refresh:
        return None
    for attempt in range(3):
        try:
            with LOCK:
                time.sleep(.45)
            req = Request(url, headers={"User-Agent": "U1-Offline-Reader/1.0 (personal archive)"})
            with urlopen(req, timeout=35) as r:
                if not (article(r.url) or resource(r.url)):
                    raise ValueError("redirect outside U1 scope")
                mime = r.headers.get_content_type()
                if resource(url) and mime.startswith("text/html"):
                    raise ValueError("HTML instead of attachment")
                body = r.read(128 * 1024 * 1024 + 1)
                if not body or len(body) > 128 * 1024 * 1024:
                    raise ValueError("empty or larger than 128 MiB")
                if not resource(url) and (b'slot="contents"' not in body or not article(r.url)):
                    raise ValueError("Wiki article not found")
                write(dest, body)
                return None
        except Exception as e:
            if attempt == 2 or isinstance(e, ValueError) or (
                isinstance(e, HTTPError) and e.code in (401, 403, 404, 410)):
                return str(e)
            time.sleep(30 if isinstance(e, HTTPError) and e.code == 429 else 3 * (attempt+1))


def document(title, body):
    return (f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<title>{escape(title)}</title><style>{STYLE}</style><body>{body}</body>').encode()


def parse(url, render=False, styled=False):
    tree = html.fromstring(local(url).read_bytes().decode("utf-8"))
    title = (tree.findtext(".//title") or url).split(" | Snapmaker Wiki")[0].strip()
    content = tree.xpath('//template[@slot="contents"]')[0]
    content.tag = "article"
    content.attrib.clear()
    pages, files, external = set(), set(), set()
    target = ROOT / "offline" / local(url).relative_to(ROOT / "raw")
    for el in content.xpath(".//script|.//style|.//link|.//object|.//embed|.//form"):
        el.drop_tree()
    for el in content.iter():
        if not isinstance(el.tag, str):
            continue
        for key in list(el.attrib):
            if key.startswith("on") or key in ("srcdoc", "srcset", "hidden") or (key == "style" and not styled):
                del el.attrib[key]
        if el.tag == "iframe":
            src = el.get("src", "")
            el.clear()
            el.tag, el.text = "a", "Видео / Video ↗"
            el.set("href", src)
        for key in ("href", "src", "poster", "data-src"):
            raw = el.get(key, "").strip()
            if not raw or raw.startswith(("#", "data:image/")):
                continue
            u = urlsplit(urljoin(url, raw))
            if u.scheme not in ("http", "https"):
                del el.attrib[key]
                continue
            path = quote(u.path, safe="/%:@!$&'()*+,;=-._~")
            link = u._replace(path=path, fragment="").geturl()
            if resource(link):
                files.add(link)
            elif article(link):
                link = u._replace(path=path.rstrip("/"), query="", fragment="").geturl()
                pages.add(link)
            else:
                external.add(link)
            if render:
                dest = local(link) if link in files or link in pages else None
                if link in files and not dest.exists():
                    alternate = link.replace("/u1/%20u1_", "/u1/u1_").replace(".jpg.jpg", ".jpg")
                    if alternate != link and local(alternate).exists():
                        dest = local(alternate)
                if dest and dest.exists():
                    if link in pages:
                        dest = ROOT / "offline" / dest.relative_to(ROOT / "raw")
                    link = Path(os.path.relpath(dest, target.parent)).as_posix()
                el.set("src" if key == "data-src" else key, link + ("#" + u.fragment if u.fragment else ""))
    if render:
        if styled:
            return content
        nav = f'<nav><a href="../../index.html">U1</a> · <a href="{escape(url)}">Оригинал ↗</a></nav>'
        write(target, document(title, nav + f"<h1>{escape(title)}</h1>" +
                               html.tostring(content, encoding="unicode", with_tail=False)))
    return title, pages, files, external


def main(refresh=False, full=False, build=True):
    previous = json.loads(STATE.read_text("utf8")) if STATE.exists() else {}
    pending, seen, assets = SEEDS.union(previous.get("pages", {})), set(), set()
    pages, errors = {}, {}

    def save():
        data = {"pages": pages, "assets": {u: local(u).relative_to(ROOT).as_posix()
                for u in sorted(assets) if local(u).exists()}, "errors": errors}
        write(STATE, json.dumps(data, ensure_ascii=False, indent=2).encode())

    def render():
        items = []
        for url in sorted(pages):
            parse(url, True)
            info = pages[url]
            items.append(f'<li><a href="{info["offline"]}">{urlsplit(url).path[1:3].upper()} · '
                         f'{escape(info["title"])}</a></li>')
        write(ROOT / "index.html", document("Snapmaker U1", f"<h1>Snapmaker U1 · {len(items)}</h1><ol>"
                                           + "".join(items) + "</ol>"))

    with ThreadPoolExecutor(max_workers=3) as pool:
        while pending:
            batch = sorted(pending)
            seen.update(batch)
            pending.clear()
            for url, error in zip(batch, pool.map(lambda u:fetch(u, refresh), batch)):
                if error:
                    errors[url] = error
                    if not local(url).exists():
                        continue
                title, links, files, external = parse(url)
                pending.update(links - seen)
                assets.update(files)
                rel = local(url).relative_to(ROOT / "raw").as_posix()
                pages[url] = dict(title=title, original="raw/"+rel, offline="offline/"+rel,
                                  links=sorted(links), files=sorted(files), external=sorted(external))
            save()
            print("Pages:", len(pages), "pending:", len(pending), "assets:", len(assets),
                  "errors:", len(errors), flush=True)
        if build:
            render()
        files = sorted(assets)
        for i, (url, error) in enumerate(zip(files, pool.map(lambda u:fetch(u, full), files)), 1):
            if error:
                errors[url] = error
            if i % 100 == 0:
                save()
                print("Assets:", i, "/", len(files), "errors:", len(errors), flush=True)
    save()
    if build:
        render()
    if build and (ROOT / "theme/locator-source.js").exists():
        from styles import rebuild
        rebuild()
    print("Done:", len(pages), "pages,", len(assets)-len(set(errors)&assets), "files,", len(errors), "errors")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())

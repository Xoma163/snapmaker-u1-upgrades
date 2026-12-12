"""Read public Snapmaker Wiki discussions; keep local history outside Git."""
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html import escape
from urllib.parse import urlencode

from download import ROOT, STATE, LOCK, Request, urlopen, html, write


def page_id(source):
    match = re.search(r"""this\.page\.identifier\s*=\s*['"](\d+)['"]""", source)
    if not match or "snapmaker-wiki-en.disqus.com/embed.js" not in source:
        raise ValueError("Unknown discussion identifier")
    return match[1]


def comments_path(key):
    return ROOT / "comments" / (key + ".json")


def read_thread(key):
    params = dict(base="default", f="snapmaker-wiki-en", t_i=key,
                  t_u="https://wiki.snapmaker.com/i/" + key, s_o="default")
    url = "https://disqus.com/embed/comments/?" + urlencode(params)
    with LOCK:
        time.sleep(.65)
    req = Request(url, headers={"User-Agent": "U1-Offline-Reader/1.0 (personal archive)"})
    with urlopen(req, timeout=25) as response:
        tree = html.fromstring(response.read().decode("utf8"))
    data = json.loads(tree.get_element_by_id("disqus-threadData").text)
    if data["code"] != 0:
        raise ValueError("Disqus error")
    posts = data["response"]["posts"]
    cursor = data["cursor"]
    total = int(cursor.get("total") or data["response"]["thread"].get("posts") or 0)
    path = comments_path(key)
    old = json.loads(path.read_text("utf8")) if path.exists() else {}
    archive = {p["id"]: p for p in old.get("posts", [])}
    for p in posts:
        if p.get("isSpam") or p.get("isDeleted") or not p.get("isApproved", True):
            continue
        item = dict(id=str(p["id"]), parent=str(p["parent"]) if p.get("parent") else None,
                    author=p["author"].get("name") or "Guest", date=p["createdAt"],
                    text=p.get("raw_message") or html.fragment_fromstring(
                        p["message"], create_parent=True).text_content())
        archive[item["id"]] = item
    result = dict(checked=datetime.now(timezone.utc).isoformat(), total=total,
                  partial=bool(cursor.get("hasNext") or len(posts)<total or any(p.get("hasMore") for p in posts)),
                  posts=sorted(archive.values(), key=lambda p:p["date"]))
    write(path, json.dumps(result, ensure_ascii=False, indent=2).encode())
    return len(archive), result["partial"]


def sync(resume=False):
    pages = json.loads(STATE.read_text("utf8"))["pages"]
    keys, errors = {}, {}
    for url, info in pages.items():
        try:
            key = page_id((ROOT/info["original"]).read_text("utf8"))
            keys[key] = url
        except ValueError as exc:
            errors[url] = str(exc)

    def run(key):
        try:
            if resume and comments_path(key).exists():
                d = json.loads(comments_path(key).read_text("utf8"))
                return len(d["posts"]), d["partial"]
            return read_thread(key)
        except Exception as exc:
            return str(exc)

    counts, partial = {}, []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for key, result in zip(keys, pool.map(run, keys)):
            if isinstance(result, str):
                errors[keys[key]] = result
            else:
                counts[key] = result[0]
                if result[1]:
                    partial.append(keys[key])
    report = dict(checked=len(counts), discussions=sum(bool(n) for n in counts.values()),
                  posts=sum(counts.values()), partial=partial, errors=errors)
    write(ROOT/"comments-report.json", json.dumps(report, ensure_ascii=False, indent=2).encode())
    print("Disqus:", report["checked"], "threads,", report["posts"], "posts,",
          len(partial), "partial,", len(errors), "errors", flush=True)
    return report


def render(source):
    try:
        path = comments_path(page_id(source))
    except ValueError:
        return ""
    if not path.exists():
        return ""
    data = json.loads(path.read_text("utf8"))
    posts = {p["id"]:p for p in data["posts"]}
    if not posts and not data["partial"]:
        return ""
    replies = {}
    for p in posts.values():
        parent = p["parent"] if p["parent"] in posts else None
        replies.setdefault(parent, []).append(p)
    seen = set()

    def thread(parent, level=0):
        parts = []
        for p in replies.get(parent, []):
            if p["id"] in seen:
                continue
            seen.add(p["id"])
            parts.append(f'<div class="post" style="margin-left:{min(level,4)*4}%">'
                         f'<b>{escape(p["author"])}</b> · <time>{escape(p["date"].replace("T"," "))} UTC</time>'
                         f'<p>{escape(p["text"])}</p></div>')
            parts.append(thread(p["id"],level+1))
        return "".join(parts)

    note = " · неполная ветка" if data["partial"] else ""
    return (f'<section class="discussion"><h2>Комментарии Disqus · {len(posts)}</h2>'
            f'<small>Опыт пользователей, не инструкция Snapmaker. Локальный архив на {data["checked"][:10]}{note}. '
            'Может содержать сообщения, удалённые с сайта.</small>'+thread(None)+'</section>')


if __name__ == "__main__":
    sync(resume=True)

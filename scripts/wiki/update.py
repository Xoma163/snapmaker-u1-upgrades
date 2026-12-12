"""Refresh the local U1 archive. No scheduled tasks, no publishing."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from urllib.parse import urlsplit, unquote

BASE_DIR = Path(__file__).resolve().parents[2] / "data" / "wiki"
LIVE = BASE_DIR / "original"
NEXT = BASE_DIR / "original.next"
PREV = BASE_DIR / "history" / "previous"


def copy_file(src, dst):
    # Generated files are replaced atomically, never edited through a hard link.
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def verify(root, pages):
    from lxml import html
    for file in [root/"index.html", root/"catalog.html", *(root/p["offline"] for p in pages.values())]:
        doc = html.fromstring(file.read_text("utf8"))
        if not doc.xpath('//*[@class="contents"]'):
            raise ValueError("Missing content: "+file.name)
        for value in doc.xpath("//@src|//@href"):
            url = urlsplit(value)
            if url.scheme or url.netloc or not url.path:
                continue
            dest = (file.parent / unquote(url.path)).resolve()
            if dest.is_relative_to(BASE_DIR/"translated") and dest.name in {"index.html","errors.html","faq.html","catalog.html"}:
                continue
            if not dest.is_relative_to(root.resolve()) or not dest.is_file():
                raise ValueError(f"Broken local reference: {file.name}: {value}")


def worker(args):
    import download as wiki
    import styles as theme
    import comments
    if wiki.ROOT != NEXT:
        raise RuntimeError("Use a staging directory")
    before = json.loads(wiki.STATE.read_text("utf8"))["pages"] if wiki.STATE.exists() else {}

    def digest(info):
        doc = wiki.html.fromstring((NEXT/info["original"]).read_text("utf8"))
        article = doc.xpath('//template[@slot="contents"]')[0]
        return hashlib.sha256((info["title"]+wiki.html.tostring(article,encoding="unicode",
                               with_tail=False)).encode()).hexdigest()

    hashes = {url:digest(info) for url,info in before.items()}
    if not (args.offline or args.comments_only):
        wiki.main(refresh=True, full=args.full, build=False)
    state = json.loads(wiki.STATE.read_text("utf8"))
    pages = state["pages"]
    if not pages or not before.keys() <= pages.keys():
        raise RuntimeError("Page inventory shrank")
    if not (args.offline or args.comments_only) and wiki.SEEDS <= state["errors"].keys():
        raise RuntimeError("No seed pages available")
    report_path = NEXT/"comments-report.json"
    report = json.loads(report_path.read_text("utf8")) if report_path.exists() else {}
    if not args.offline:
        report = comments.sync()
        if not report["checked"]:
            raise RuntimeError("No Disqus discussions available")
    if not (NEXT/"theme/locator-source.js").exists() or args.full:
        if args.offline or args.comments_only:
            raise RuntimeError("Run a normal update first")
        theme.prepare()
    theme.rebuild(offline=args.offline)
    verify(NEXT,pages)
    current = {url:digest(info) for url,info in pages.items()}
    changes = dict(timestamp=datetime.now(timezone.utc).isoformat(), pages=len(pages),
                   new=sorted(pages.keys()-before.keys()),
                   changed=sorted(u for u in hashes if hashes[u]!=current[u]),
                   hashes=current, download_errors=state["errors"], comments=report)
    wiki.write(NEXT/"update-report.json",json.dumps(changes,ensure_ascii=False,indent=2).encode())
    print("Verified:",len(pages),"pages; new:",len(changes["new"]),
          "changed:",len(changes["changed"]), "download warnings:",len(state["errors"]),flush=True)


def run(args):
    if os.environ.get("U1_WIKI_STAGE")=="1":
        worker(args)
        return
    PREV.parent.mkdir(exist_ok=True)
    if not LIVE.exists() and PREV.exists():
        raise SystemExit("Restore history/previous to original before updating")
    if NEXT.exists():
        raise SystemExit("Staging directory already exists. Check original.next first.")
    NEXT.mkdir()
    try:
        if LIVE.exists():
            shutil.copytree(LIVE, NEXT, dirs_exist_ok=True, copy_function=copy_file)
        subprocess.run([sys.executable,"-B",__file__,*sys.argv[1:]],
                       env=dict(os.environ,U1_WIKI_STAGE="1"),check=True)
        if PREV.exists():
            shutil.rmtree(PREV)
        if LIVE.exists():
            LIVE.rename(PREV)
        try:
            NEXT.rename(LIVE)
        except BaseException:
            if PREV.exists() and not LIVE.exists():
                PREV.rename(LIVE)
            raise
    finally:
        if NEXT.exists():
            shutil.rmtree(NEXT)
    from translations import rebuild
    rebuild()
    print("Updated: data/wiki/index.html")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--offline",action="store_true",help="Rebuild from local HTML and discussions")
    modes.add_argument("--comments-only",action="store_true",help="Refresh only Disqus discussions")
    modes.add_argument("--full",action="store_true",help="Also fetch known article attachments again")
    run(parser.parse_args())

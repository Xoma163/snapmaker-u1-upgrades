"""Track source revisions separately from reviewed Russian articles. No translation API."""
import argparse
import base64
from collections import Counter
from difflib import SequenceMatcher
from functools import lru_cache
from hashlib import sha256
from html import escape
import json
import re
from urllib.parse import urljoin, urlsplit

from download import BASE, ROOT, STATE, html, write
from comments import comments_path, page_id

HERE = ROOT.parent
META = HERE / "metadata"
RU = HERE / "translated"
VERSIONS = HERE / "history" / "sources"
QUEUE = META / "translation-queue.json"
REVIEWS = META / "reviews.json"
HOME = "snapmaker_u1"
ERRORS = HOME + "/troubleshooting/u1_error_codes"
FAQ = "FAQ/u1"
SECTIONS = {"index.html": ("Snapmaker U1", HOME), "errors.html": ("U1 Error Codes", ERRORS),
            "faq.html": ("Snapmaker FAQ", FAQ), "catalog.html": ("Все страницы", None)}


def read(path):
    return json.loads(path.read_text("utf8")) if path.exists() else {}


def save(path, value):
    write(path, json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True).encode())


@lru_cache
def menu(lang):
    page = read(STATE)["pages"][BASE+"/"+lang+"/"+HOME]
    tree = html.fromstring((ROOT/page["original"]).read_text("utf8"))
    return json.loads(base64.b64decode(tree.xpath("//page/@sidebar")[0]))


def sidebar(pages, original, translated, lang="en"):
    result = []
    for entry in menu(lang):
        label, path = escape(entry.get("l") or ""), entry.get("t")
        if not path:
            result.append(f'<strong style="display:block;padding:10px 20px">{label}</strong>' if label else '<hr>')
            continue
        url = urljoin(BASE, path)
        if urlsplit(url).scheme not in ("http","https"):
            continue
        if url in pages:
            url = original + pages[url]["offline"]
        elif path.endswith("/zh/home"):
            url = original + pages[BASE+"/zh/"+HOME]["offline"]
        result.append(f'<a href="{escape(url)}">{label}</a>')
    result.append('<hr style="margin:16px 0"><strong style="padding:0 20px">Русская документация</strong>')
    for file,(label,_) in SECTIONS.items():
        result.append(f'<a href="{translated}{file}">{label}</a>')
    return "".join(result)


@lru_cache(maxsize=None)
def fingerprint(file):
    if not file.is_file():
        return None
    digest = sha256()
    with file.open("rb") as stream:
        for block in iter(lambda:stream.read(1024*1024),b""):
            digest.update(block)
    return digest.hexdigest()


def snapshot(info, assets):
    source = (ROOT/info["original"]).read_text("utf8")
    node = html.fromstring(source).xpath('//template[@slot="contents"]')[0]
    for junk in node.xpath('.//script|.//style|.//a[@class="toc-anchor"]'):
        junk.drop_tree()
    # Preserve short cells, warnings, standalone labels and paragraph order.
    for el in node.iter():
        if el.tag in ("p","li","br","div","tr","th","td","blockquote","h1","h2","h3","h4","pre","section"):
            el.text = "\n"+(el.text or "")
            el.tail = "\n"+(el.tail or "")
    paragraphs = [" ".join(line.split()) for line in node.text_content().splitlines() if line.strip()]
    try:
        thread = read(comments_path(page_id(source)))
    except ValueError:
        thread = {}
    links = node.xpath(".//@href|.//@src|.//@poster|.//@data-src")
    return dict(title=info["title"], paragraphs=paragraphs, links=links,
                attachments={u:fingerprint(ROOT/assets[u]) if u in assets else None for u in info["files"]},
                comments={p["id"]:p for p in thread.get("posts",[])})


def revision(state):
    digest = sha256(json.dumps(state,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    path = VERSIONS/(digest+".json")
    if not path.exists():
        save(path,state)
    return digest


def changes(old, new):
    if not old:
        return {"new_source":True}
    before,after=old["paragraphs"],new["paragraphs"]
    result={}
    if before!=after:
        result["paragraphs"]=[dict(start=i,old=before[i:j],new=after[k:l])
                              for op,i,j,k,l in SequenceMatcher(None,before,after,autojunk=False).get_opcodes()
                              if op!="equal"]
    for key in ("comments","attachments"):
        a,b=old[key],new[key]
        ids=sorted(i for i in a.keys()|b.keys() if i not in a or i not in b or a[i]!=b[i])
        if ids:
            result[key]=ids
    for key in ("title","links"):
        if old[key]!=new[key]:
            result[key]=True
    return result


def file_for(slug):
    for name,(_,key) in SECTIONS.items():
        if key==slug:
            return name
    label=re.sub(r"[^a-zA-Z0-9_-]","_",slug.split("/")[-1])[:65]
    return label+"-"+sha256(slug.encode()).hexdigest()[:10]+".html"


def stable_link(url):
    # Cloudflare rotates the XOR key even when the email address stays unchanged.
    match = re.fullmatch(r"/cdn-cgi/l/email-protection#([0-9a-fA-F]{2}(?:[0-9a-fA-F]{2})+)", url)
    if not match:
        return url
    data = bytes.fromhex(match[1])
    return bytes(value ^ data[0] for value in data[1:])


def plan(manifest, reviews):
    groups={}
    aliases=read(META/"pairs.json")
    for url,info in manifest["pages"].items():
        lang,slug=urlsplit(url).path.lstrip("/").split("/",1)
        slug=aliases.get(url,slug)
        group=groups.setdefault(slug,{})
        if lang in group:
            raise ValueError("Ambiguous language pair: "+slug)
        group[lang]=url
    old_index=read(META/"sources.json")
    index,queue={},{}
    for slug,urls in groups.items():
        hashes,delta={},{}
        body=RU/"articles"/file_for(slug)
        approved=reviews.get(slug,{}) if body.exists() else {}
        for lang,url in urls.items():
            current=snapshot(manifest["pages"][url],manifest["assets"])
            previous=approved.get("versions",{}).get(lang)
            old=read(VERSIONS/(previous+".json")) if previous else {}
            if old and old["links"] != current["links"]:
                if list(map(stable_link, old["links"])) == list(map(stable_link, current["links"])):
                    current["links"] = old["links"]
            hashes[lang]=revision(current)
            if previous!=hashes[lang]:
                delta[lang]=changes(old, current)
        item=dict(urls=urls,versions=hashes,file=file_for(slug))
        index[slug]=item
        if delta or approved.get("urls")!=urls:
            queue[slug]=dict(item,status="update" if approved else "new",changes=delta)
    if old_index and old_index!=index:
        save(HERE/"history"/"indexes"/(sha256(json.dumps(old_index,sort_keys=True).encode()).hexdigest()+".json"),old_index)
    save(META/"sources.json",index)
    save(QUEUE,queue)
    return index,queue


def illustrations(text, manifest):
    def figure(match):
        path,caption=match.groups()
        file=manifest["assets"].get(BASE+path)
        if not file:
            raise ValueError("Unknown illustration: "+path)
        src="../original/"+file
        return (f'<figure><a href="{src}" data-fancybox="gallery"><img src="{src}" '
                f'loading="lazy" alt="{escape(caption)}"></a><figcaption>{escape(caption)}</figcaption></figure>')
    return re.sub(r"\{\{(/[^|{}]+)\|([^{}]+)\}\}",figure,text)


def publish(manifest,index,queue):
    pages=manifest["pages"]
    local_links={}
    anchors={}
    for item in index.values():
        source=RU/"articles"/item["file"]
        if source.is_file():
            anchors[item["file"]]=set(html.fromstring(source.read_text("utf8")).xpath("//@id"))
            for url in item["urls"].values():
                local_links[url]=item["file"]
                local_links["../original/"+pages[url]["offline"]]=item["file"]
    def localize(match):
        from html import unescape
        url,_,fragment=unescape(match.group(2)).partition("#")
        target=local_links.get(url.rstrip("/"))
        if target:
            if fragment in anchors[target]:
                target+="#"+fragment
        elif url in manifest["assets"]:
            target="../original/"+manifest["assets"][url]
        else:
            return match.group(0)
        return f'{match.group(1)}="{escape(target)}"'
    nav=sidebar(pages,"../original/","")
    def sources(item):
        return " · ".join(f'<a href="../original/{pages[url]["offline"]}">{lang.upper()}</a>'
                          for lang,url in sorted(item["urls"].items()))
    rows=[]
    titles={}
    for slug,item in sorted(index.items()):
        info=pages[item["urls"].get("en") or item["urls"]["zh"]]
        body=RU/"articles"/item["file"]
        titles[slug]=info["title"]
        title=escape(info["title"])
        if body.exists():
            heading=html.fromstring(body.read_text("utf8")).xpath("//h1")
            if heading:
                titles[slug]=heading[0].text_content()
            title=f'<a href="{item["file"]}">{escape(titles[slug])}</a>'
        status={"new":"Ожидает перевода","update":"Нужна сверка"}.get(queue.get(slug,{}).get("status"),"Проверено")
        rows.append(f'<tr><td>{title}</td><td>{sources(item)}</td><td>{status}</td></tr>')
    targets={name:(title,key) for name,(title,key) in SECTIONS.items()}
    for slug,item in index.items():
        if (RU/"articles"/item["file"]).exists():
            targets[item["file"]]=(titles[slug],slug)
    for name,(title,key) in targets.items():
        article=RU/"articles"/name
        content=""
        if key is not None:
            content=f'<p>Исходные материалы: {sources(index[key])}</p>'
            if article.exists():
                if key in queue:
                    content+="<p><strong>Перевод ожидает сверки с оригиналами.</strong></p>"
                rendered=illustrations(article.read_text("utf8"),manifest)
                content+=re.sub(r'''(href|src)=["']([^"']+)["']''',localize,rendered)
            else:
                content+="<p>Полный перевод этой страницы ещё не готов.</p>"
        if key==HOME:
            content+='<h2>Разделы</h2><ul>'+''.join(f'<li><a href="{n}">{label}</a></li>' for n,(label,_) in SECTIONS.items() if n!=name)+'</ul>'
            if not article.exists():
                content+='<h2>Доступно на русском</h2>'+''.join(
                    f'<p><a href="{x["file"]}">{escape(titles[s])}</a></p>' for s,x in index.items()
                    if s!=HOME and (RU/"articles"/x["file"]).exists())
        if key is None:
            categories={"equivalent":"Совпадают по смыслу","minor":"Небольшие различия","extra_en":"Дополнения из EN","extra_zh":"Дополнения из ZH","combined":"Дополнения из обеих версий","conflict":"Расхождения","only_en":"Только EN","only_zh":"Только ZH"}
            reviews=read(REVIEWS)
            counts=Counter(v["category"] for slug,v in reviews.items() if slug in index and slug not in queue)
            content=f'<p>Проверено: {len(index)-len(queue)} из {len(index)}.</p><ul>'+''.join(f'<li>{label}: {counts[k]}</li>' for k,label in categories.items())+'</ul>'
            content+='<details><summary>Где расходятся инструкции EN и ZH</summary><ul>'+''.join(
                f'<li><a href="{index[s]["file"]}">{escape(titles[s])}</a>: {escape(v.get("reason",""))}</li>'
                for s,v in reviews.items() if s in index and s not in queue and v["category"]=="conflict")+'</ul></details>'
            content+='<table><thead><tr><th>Материал</th><th>Источники</th><th>Статус</th></tr></thead><tbody>'+''.join(rows)+'</tbody></table>'
        page=f'''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{escape(title)} · Snapmaker U1</title><link rel="stylesheet" href="../original/theme/offline.css">
<link rel="stylesheet" href="../original/theme/fancybox.css">
<style>body{{background:white}}.local-area{{padding:0 0 32px}}.local-area a{{color:#1565c0}}
.local-side{{background:#1976d2}}.local-area table{{width:100%;border-collapse:collapse;display:block;overflow:auto}}
td,th{{text-align:left;border-bottom:1px solid #ddd;padding:9px}}.contents{{max-width:1050px;margin:auto}}
figure{{margin:16px 0}}figure img{{max-height:480px}}aside{{padding:14px;border-left:4px solid #1976d2;background:#eef6ff}}</style>
<header class="local-top"><a href="../original/index.html">Snapmaker Wiki</a><a href="index.html">Русская документация</a>
<a href="catalog.html">Все страницы</a></header><nav class="local-side">{nav}</nav>
<main class="local-area"><div class="local-title">{escape(title)}</div><article class="contents">{content}</article></main>
<script src="../original/theme/fancybox.umd.js"></script><script>Fancybox.bind('[data-fancybox="gallery"]');</script></html>'''
        write(RU/name,page.encode())


def rebuild(approve=None,category=None):
    fingerprint.cache_clear()
    menu.cache_clear()
    manifest=read(STATE)
    reviews=read(REVIEWS)
    previous=read(META/"sources.json")
    index,queue=plan(manifest,reviews)
    if approve:
        if not category or not (RU/"articles"/index[approve]["file"]).is_file():
            raise SystemExit("Review requires an article and comparison category")
        if previous.get(approve)!=index[approve]:
            raise SystemExit("Sources changed; check the new revision before approving")
        reviews[approve]=dict(index[approve],category=category)
        save(REVIEWS,reviews)
        queue.pop(approve,None)
        save(QUEUE,queue)
    publish(manifest,index,queue)
    stats=Counter(reviews[s]["category"] for s in index if s not in queue)
    save(META/"statistics.json",dict(source_pages=len(manifest["pages"]),topics=len(index),
         paired=sum(len(i["urls"])==2 for i in index.values()),pending=len(queue),reviewed=dict(stats)))
    print("Topics:",len(index),"pending:",len(queue),"reviewed:",dict(stats))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--approve")
    parser.add_argument("--category",choices=["equivalent","minor","extra_zh","extra_en","combined","conflict","only_en","only_zh"])
    args=parser.parse_args()
    rebuild(args.approve,args.category)

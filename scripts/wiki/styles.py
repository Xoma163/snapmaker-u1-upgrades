"""Rebuild the local reading copy from the archived Snapmaker HTML."""
import re
import json
import os
import hashlib
import comments as u1_comments
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urljoin, urlsplit
from html import escape

from download import ROOT, BASE, STATE, html, write, fetch, local, Request, urlopen, parse

THEME = ROOT / "theme"
HOME = BASE + "/en/snapmaker_u1"
CSS = ["app.0f8c3acc9686d9d11765", "tags.f7ef4b30a36a27b7d22d",
       "vendor.92bcd47e1b541ca8edda", "theme0.0bfa8320069fc422b691",
       "mdi.ad9d067665721699a5d0", "ui-extra.35653342021679cfd417"]
FANCY = "https://cdn.jsdelivr.net/npm/@fancyapps/ui@6.1.15/dist/fancybox/"
VENDOR = {
    FANCY+"fancybox.umd.js":"3e6e4d3b4e61fe63dedfcc9d30c84d78f69ccf3c23cf00e0db07cdcfb03064a7",
    FANCY+"fancybox.css":"99d68cc6b22d116ea130854924d3cab97d01eca092250544bf7995638376c1ee",
    "https://unpkg.com/lucide@1.47.0/dist/umd/lucide.min.js":"c3291ea757ff3da0fc45a41d3ff60d61da9b257314962c5cdded94ca0df05d7a",
}


def vendor(offline=False):
    for url, checksum in VENDOR.items():
        dst = THEME / url.split("/")[-1]
        if dst.exists() and hashlib.sha256(dst.read_bytes()).hexdigest() == checksum:
            continue
        if offline:
            raise RuntimeError("Missing local asset: "+dst.name)
        with urlopen(Request(url, headers={"User-Agent":"U1-Offline-Reader/1.0 (personal archive)"}), timeout=30) as r:
            data = r.read()
        if hashlib.sha256(data).hexdigest() != checksum:
            raise ValueError("Unexpected asset: "+url)
        write(dst, data)


def get(path):
    dst = THEME / path.split("/")[-1]
    if not dst.exists():
        with urlopen(Request(BASE + path, headers={"User-Agent": "U1-Offline-Reader/1.0 (personal archive)"}), timeout=30) as r:
            write(dst, r.read())
    return dst


def prepare():
    fonts = set()
    for name in CSS:
        path = get("/_assets/css/" + name + ".css")
        text = path.read_text("utf8")
        fonts.update(re.findall(r'/_assets/fonts/([\w.-]+\.woff2)', text))
        if "/_assets/fonts/" in text:
            write(path, text.replace("/_assets/fonts/", "").encode())
    for font in sorted(fonts):
        if "KaTeX" not in font:
            get("/_assets/fonts/" + font)
    get("/snapmaker_favicon.png")
    page = html.fromstring(local(HOME).read_text("utf8"))
    locator = next(e.text for e in page.xpath("//script") if "const VIEWS" in (e.text or ""))
    pics = sorted(set(re.findall(r"(?:img|pic):\s*'(/u1/[^']+)'", locator)))
    urls = [BASE + quote(p, safe="/%") for p in pics]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for p, u, err in zip(pics, urls, pool.map(fetch, urls)):
            if err:
                print(err, quote(p))
            else:
                locator = locator.replace(p, "assets/"+local(u).name)
    write(THEME/"locator-source.js", locator.encode())


LAYOUT = """
.discussion{margin:40px 0 0;border-top:2px solid #1976d2;padding:16px 0}
.discussion small,.discussion time{color:#556374;font-size:14px}
.discussion .post{border-left:3px solid #bbdefb;padding:8px 16px;margin:12px 0;background:#f6f9fc}
.discussion .post p{white-space:pre-wrap;margin:6px 0}
.contents a[data-fancybox] img{cursor:zoom-in}
@font-face{font-family:Roboto;src:url(Roboto-Regular.woff2)}
@font-face{font-family:Roboto;font-weight:500;src:url(Roboto-Medium.woff2)}
@font-face{font-family:Roboto;font-weight:bold;src:url(Roboto-Bold.woff2)}
body{margin:0;font:16px/1.5 Roboto,Arial,sans-serif;color:#424242}
.local-top,.local-side,.local-title,.local-area{box-sizing:border-box}
.local-top{background:#000;color:white;height:64px;position:sticky;top:0;z-index:30;display:flex;align-items:center;gap:20px;padding:0 20px}
.local-top a,.local-side a{color:white!important;text-decoration:none!important}
.local-top a:first-child{font-size:20px;display:flex;align-items:center;gap:12px;white-space:nowrap}
.local-top img{height:32px}.local-top input{margin:auto;max-width:560px;width:45%;padding:9px 16px;background:#303030;color:white;border-radius:5px}
.local-side{background:#1976d2;color:white;position:fixed;top:64px;width:256px;bottom:0;overflow:auto;padding:12px 0}
.local-side a{display:block;padding:10px 20px;font-size:14px;line-height:20px;font-weight:500}
.local-side a:hover,.local-side a.active{background:#ffffff22}
.local-area{margin-left:256px;min-width:0;flex:1}
.local-title{padding:18px 24px;background:#f5f5f5;font-size:24px;border-bottom:1px solid #ddd}
.local-title small{display:block;color:#666;font-size:13px;margin-bottom:6px}
.local-title a{color:#1976d2;text-decoration:none}
.local-area .contents{padding:16px 24px 56px;overflow-wrap:anywhere;line-height:1.6}
.contents img,.contents video{max-width:100%;height:auto}.contents pre{overflow:auto}
.contents .toc-anchor{display:none}.contents [id]{scroll-margin-top:74px}
.local-area .fl-body:not(.open){display:none!important}
.local-area .fl-body.open{display:flex!important;gap:12px!important;padding:0 16px 16px!important}
.local-area .fl-header{cursor:pointer}.local-area .fl-body.open .fl-sub-item{opacity:1!important;transform:none!important}
.local-hits{position:fixed;top:56px;left:20%;width:60%;max-height:65vh;overflow:auto;background:white;box-shadow:0 8px 22px #0003;z-index:40}
.local-hits a{display:block;color:#1565c0!important;padding:10px 16px;text-decoration:none}
.local-hits a:hover{background:#eee}.local-area table{max-width:100%}
@media(max-width:850px){.local-side{display:none}.local-area{margin:0}.local-top{padding:0 10px;gap:10px}.local-top img{display:none}.local-top a:first-child{font-size:15px}.local-top input{min-width:60px}.local-area .contents{padding:12px}.local-hits{left:5%;width:90%}}
"""


def rebuild(offline=False):
    vendor(offline)
    pages = json.loads(STATE.read_text("utf8"))["pages"]
    write(THEME/"offline.css", LAYOUT.encode())
    rows = [[v["title"], urlsplit(k).path[1:3], v["offline"]] for k,v in sorted(pages.items())]
    write(THEME/"search.js", ("const catalog="+json.dumps(rows)+""";
const input=document.querySelector('.local-top input'), hits=document.querySelector('.local-hits');
const root=document.body.dataset.root;
input.oninput=()=>{
  const query=input.value.trim().toLowerCase(); hits.replaceChildren();
  if(!query)return;
  for(const [name,lang,url] of catalog){
    if(!name.toLowerCase().includes(query))continue;
    let a=document.createElement('a');a.href=root+url;a.textContent=lang.toUpperCase()+' · '+name;hits.append(a);
  }
};
document.addEventListener('click',e=>{
  if(e.target!==input)hits.replaceChildren();
  const h=e.target.closest('.fl-header');
  if(h){h.classList.toggle('open');h.nextElementSibling.classList.toggle('open')}
});
input.onkeydown=e=>{if(e.key==='Escape')hits.replaceChildren()};
document.querySelectorAll('.u1-section-heading[data-icon] h1').forEach(h=>{
  const icon=document.createElement('i');icon.className='u1-heading-icon';
  icon.setAttribute('data-lucide',h.parentElement.dataset.icon);h.prepend(icon);
});
if(window.lucide)lucide.createIcons();
if(window.Fancybox)Fancybox.bind('[data-fancybox="gallery"]',{wheel:'zoom'});
""").encode())
    locator=(THEME/"locator-source.js").read_text("utf8")
    for url,info in pages.items():
        locator=locator.replace("'"+url+"'", "'"+info["offline"]+"'")
    write(THEME/"locator.js",locator.encode())
    write(THEME/"locator-sub.js",locator.replace("assets/","../../assets/").replace("'offline/","'../../offline/").encode())
    for url,info in [*pages.items(),(HOME,None),("",None)]:
        root="../../" if info else ""
        lang="zh" if "/zh/" in url else "en"
        dest=ROOT/(info["offline"] if info else "index.html" if url else "catalog.html")
        title=pages[url]["title"] if url else "Все страницы · Snapmaker U1"
        css=""
        extra=""
        if url:
            source=local(url).read_text("utf8")
            tree=html.fromstring(source)
            css="\n".join(s.text or "" for s in tree.xpath("//head/style"))
            content=parse(url,render=True,styled=True)
            if not root:
                for el in content.xpath(".//*[@href or @src or @poster]"):
                    for key in ("href","src","poster"):
                        val=el.get(key,"")
                        if val and not val.startswith(("#","/")) and not urlsplit(val).scheme:
                            el.set(key,urljoin(BASE+"/"+pages[url]["offline"],val)[len(BASE)+1:])
            for form in content.xpath('.//*[@class="fc-wrap"]'):
                form.clear()
                form.tag="a"
                form.set("href",root+pages[BASE+"/"+lang+"/snapmaker_u1/troubleshooting/u1_error_codes"]["offline"])
                form.text="U1 Error Codes →"
            if url==HOME:
                extra=f'<script src="{root}theme/locator{"-sub" if root else ""}.js"></script>'
            for img in content.xpath(".//img[@src]"):
                src=img.get("src")
                if not src.startswith(("assets/", "../../assets/")) or img.xpath("ancestor::a"):
                    continue
                a=html.Element("a",href=src)
                a.set("data-fancybox","gallery")
                img.addprevious(a)
                a.append(img)
                a.tail,img.tail=img.tail,None
            body=html.tostring(content,encoding="unicode",with_tail=False)+u1_comments.render(source)
        else:
            body="<ol>"+''.join(f'<li><a href="{path}">{loc.upper()} · {escape(name)}</a></li>' for name,loc,path in rows)+"</ol>"
        sheets="".join(f'<link rel="stylesheet" href="{root}theme/{n}.css">' for n in CSS)
        from translations import sidebar
        nav=sidebar(pages,root,root+"../translated/",lang)
        original=f'<a href="{escape(url)}">Оригинал ↗</a>' if url else ""
        page=f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; font-src 'self' data:; object-src 'none'; connect-src 'none'; base-uri 'none'">
<title>{escape(title)} | Snapmaker Wiki</title>{sheets}<style>{css}</style>
<link rel="stylesheet" href="{root}theme/fancybox.css">
<link rel="stylesheet" href="{root}theme/offline.css"></head><body data-root="{root}">
<div class="v-application theme--light is-ltr"><div class="v-application--wrap">
<header class="local-top"><a href="{root}index.html"><img src="{root}theme/snapmaker_favicon.png" alt="">Snapmaker Wiki</a>
<input type="search" placeholder="Поиск по названиям…" aria-label="Поиск"><a href="{root}catalog.html">Каталог</a></header>
<div class="local-hits"></div><nav class="local-side">{nav}</nav><main class="local-area">
<div class="local-title"><small><a href="{root}index.html">Snapmaker U1</a> / {lang.upper()}　 {original}</small>{escape(title)}</div>
<div class="page-col-content"><div class="contents">{body}</div></div></main></div></div>
<script src="{root}theme/lucide.min.js"></script><script src="{root}theme/fancybox.umd.js"></script>
<script src="{root}theme/search.js"></script>{extra}</body></html>'''
        write(dest,page.encode())


if __name__ == "__main__":
    prepare()
    rebuild()

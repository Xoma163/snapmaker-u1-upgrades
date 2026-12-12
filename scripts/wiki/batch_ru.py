"""Assemble manually translated articles; never auto-translate or infer equivalence."""
from translations import (HERE, META, RU, VERSIONS, STATE, REVIEWS, QUEUE, read, save,
                          escape, html, write, rebuild, illustrations)
import sys
import re
from urllib.parse import unquote, urlsplit
from pathlib import Path

sources=read(META/"sources.json")
pending=read(QUEUE)
manifest=read(STATE)
ids=list(sources)

def originals(slug):
    return {lang:read(VERSIONS/(h+".json")) for lang,h in sources[slug]["versions"].items()}

def view(i):
    slug=ids[i]
    print(i,slug, sources[slug]["file"])
    for lang,src in originals(slug).items():
        print(lang,src["title"],"\n"+"\n".join(src["paragraphs"]))
        print("Illustrations:",len(src["attachments"]))
        for key,c in src["comments"].items():
            print(key,c["text"])

def discussion(srcs,translations):
    byid={k:c for s in srcs.values() for k,c in s["comments"].items()}
    if set(byid)!=set(translations):
        raise ValueError("Missing or extra comments: "+str(set(byid)^set(translations)))
    if not byid:
        return ""
    children={}
    for c in sorted(byid.values(),key=lambda x:x["date"]):
        children.setdefault(c["parent"] if c["parent"] in byid else None,[]).append(c)
    def post(c,level):
        key=c["id"]
        return (f'<div class="post" id="comment-{key}" style="margin-left:{min(level,4)*4}%">'
                f'<b>{escape(c["author"])}</b> · {escape(c["date"][:10])}<p>{translations[key]}</p></div>'
                +''.join(post(child,level+1) for child in children.get(key,[])))
    return ('<section class="discussion"><h2>Комментарии владельцев</h2><small>Перевод обсуждения Disqus. '
            'Личный опыт пользователей, не инструкция производителя.</small>'
            +''.join(post(c,0) for c in children[None])+'</section>')

def gallery(slug,srcs):
    images={}
    links={}
    for lang,src in srcs.items():
        for url in src["links"]:
            if url.startswith("https://") and url.endswith("_upgrade.bin"):
                links.setdefault(url,[]).append(lang.upper())
        tree=html.fromstring((HERE/"original"/manifest["pages"][sources[slug]["urls"][lang]]["offline"]).read_text("utf8"))
        for el in tree.xpath('//article//img[@src]'):
            file=el.get("src").split("/")[-1]
            if (HERE/"original/assets"/file).is_file():
                images.setdefault(file,[]).append(lang.upper())
    data=""
    if links:
        data+='<h2>Файл прошивки</h2><p>'+ ' · '.join(
            f'<a href="{escape(url)}">Скачать BIN ({"/".join(langs)})</a>' for url,langs in links.items())+'</p>'
    if images:
        data+='<h2>Иллюстрации</h2>'
        for i,(file,langs) in enumerate(images.items(),1):
            ref="../original/assets/"+file
            caption=f'{i}. {"/".join(dict.fromkeys(langs))}'
            data+=f'<figure><a data-fancybox="gallery" href="{ref}"><img loading="lazy" src="{ref}" alt="{caption}"></a><figcaption>{caption}</figcaption></figure>'
    return data

def commit(entries):
    reviews=read(REVIEWS)
    batch={}
    for slug,category,reason,title,body,comments in entries:
        item=sources[slug]
        if slug not in pending or not reason or not title or not body:
            raise ValueError("Check queue and content: "+slug)
        srcs=originals(slug)
        if len(srcs)==1:
            assert category=="only_"+next(iter(srcs))
        else:
            assert category in ("equivalent","minor","extra_en","extra_zh","combined","conflict")
        text=f'<h1>{escape(title)}</h1>\n'+body
        text+=gallery(slug,srcs) if "{{/" not in body else ""
        text+=discussion(srcs,comments)
        illustrations(text,manifest)
        batch[slug]=text
        reviews[slug]=dict(item,category=category,reason=reason)
    for slug,text in batch.items():
        file=RU/"articles"/sources[slug]["file"]
        if file.exists() and file.read_text("utf8")!=text:
            raise ValueError("Existing translation: "+slug)
    for slug,text in batch.items():
        write(RU/"articles"/sources[slug]["file"],text.encode())
    save(REVIEWS,reviews)
    rebuild()
    for slug in batch:
        file=RU/sources[slug]["file"]
        tree=html.fromstring(file.read_text("utf8"))
        assert len(tree.xpath('//*[@class="post"]'))==sum(len(s["comments"]) for s in originals(slug).values())
        for l in tree.xpath('//@src|//@href'):
            url=urlsplit(l)
            if not url.scheme and not url.netloc and url.path and not (RU/unquote(url.path)).is_file():
                raise ValueError(f"{slug} broken: {l}")
    print("Validated",len(batch),"articles")

def submit(file):
    entries=[]
    for group in Path(file).read_text("utf8").split("### "):
        if not group.strip():
            continue
        head,*lines=group.strip().splitlines()
        slug,category,title,reason=head.split("|",3)
        body,comments=[],{}
        for line in lines:
            if re.match(r"^\d{8,}\|",line):
                k,text=line.split("|",1)
                comments[k]=text
            else:
                body.append(line)
        entries.append((slug,category,reason,title,"\n".join(body),comments))
    commit(entries)

if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf8")
    if len(sys.argv)<2:
        for n,slug in enumerate(ids):
            if slug in pending:
                print(n,slug, *(sum(map(len,s["paragraphs"])) for s in originals(slug).values()))
    elif sys.argv[1]=="submit":
        submit(sys.argv[2])
    else:
        for i in sys.argv[1:]:
            view(int(i))

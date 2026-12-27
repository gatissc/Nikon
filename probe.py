import re,json
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from tracker.fetch import Fetcher, FetchError
from tracker import extract
f=Fetcher(3); H="https://www.balticdata.lv"
RX=r"nikon|nikkor|viltrox|tamron|sigma|laowa|samyang|ttartisan|7artisans|meike|sirui|voigtl|z-mount"
hits=[]; todo=[H+"/sitemap.xml"]; seen=set()
while todo and len(seen)<60:
    u=todo.pop(0)
    if u in seen: continue
    seen.add(u)
    try: b=f.get(u)
    except FetchError as e: print("@@ FAIL",u,e,flush=True); continue
    L=[x.replace("&amp;","&") for x in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</loc>",b,re.S)]
    print("@@ MAP",u,len(L),L[:2],flush=True)
    if "<sitemapindex" in b: todo+=L
    else: hits+=[x for x in L if re.search(RX,x.lower())]
hits=list(dict.fromkeys(hits)); print("@@ hits",len(hits))
for h in hits[:400]: print("@@ H",h)
for u in [H+"/lv/audio-foto-video"]:
    try: b=f.get(u)
    except FetchError as e: print("@@ FAIL",u,e); continue
    d=BeautifulSoup(b,"html.parser")
    c=sorted({urljoin(u,a["href"]) for a in d.find_all("a",href=True) if re.search("foto|kamer|objekt",a["href"])}); print("@@ cats",c[:60])
    print("@@ forms",[(x.get("action"),[i.get("name") for i in x.find_all("input")]) for x in d.find_all("form")][:5])
p=[h for h in hits if "/lv/" in h and re.search("nikon|nikkor",h.lower())][:3]
for u in p:
    b=f.get(u); d=BeautifulSoup(b,"html.parser"); print("@@ PAGE",u,len(b),d.h1 and d.h1.get_text(" ",strip=True))
    for s in ("jsonld","meta"):
        try: print("@@  ",s,extract.STRATEGIES[s](b))
        except Exception as e: print("@@  ",s,"-",e)
    for m in d.find_all("meta"):
        k=m.get("property") or m.get("itemprop") or ""
        if re.search("price|avail|og:title",k): print("@@   meta",k,(m.get("content") or "")[:120])

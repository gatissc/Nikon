import re,json
from bs4 import BeautifulSoup
from tracker.fetch import Fetcher, FetchError
from tracker import extract
f=Fetcher(3); H="https://www.mpb.com"
for u in (H+"/en-eu/product/nikon-z6-iii",H+"/en-eu/product/nikon-nikkor-z-40mm-f2"):
    try: b=f.get(u)
    except FetchError as e: print("@@ FAIL",u,e,flush=True); continue
    d=BeautifulSoup(b,"html.parser"); print("@@ OK",u,len(b),d.h1 and d.h1.get_text(" ",strip=True),"crawl",f.robots[H].crawl_delay("x"))
    for s in d.find_all("script",type="application/ld+json"): print("@@ LD",(s.string or "")[:900])
    for m in d.find_all("meta"):
        k=m.get("property") or m.get("name") or ""
        if re.search("price|title|descr",k): print("@@ meta",k,(m.get("content") or "")[:200])
    print("@@ TXT",d.get_text(" ",strip=True)[:900])
    for m in list(re.finditer(r'(?i)"[a-z_]*price[a-z_]*":[^,}]{1,60}',b))[:12]: print("@@ js",m[0])
todo=[H+"/sitemap.xml"]; seen=set(); Z=set()
while todo and len(seen)<25:
    u=todo.pop(0)
    if u in seen: continue
    seen.add(u)
    try: b=f.get(u)
    except FetchError as e: print("@@ MAPFAIL",u,e,flush=True); continue
    L=re.findall(r"<loc>\s*(.*?)\s*</loc>",b,re.S); print("@@ MAP",u,len(L),L[:2],flush=True)
    if "<sitemapindex" in b: todo+=[x for x in L if re.search("en-eu|product",x)]
    else: Z|={x for x in L if "/en-eu/product/" in x and re.search(r"nikon-z|nikkor-z|nikon-fit|-z-fit|z-mount|for-nikon-z",x)}
print("@@ Z",len(Z))
for x in sorted(Z): print("@Z",x)

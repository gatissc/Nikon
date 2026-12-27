import re
from bs4 import BeautifulSoup
from tracker.fetch import Fetcher,FetchError
f=Fetcher(3); H="https://center.lv/lv/sony/Fotokameras-Videokameras-un-Optika/"
for u in (H+"Fotokameras/",H+"Objektivi/","https://center.lv/sitemap.txt"):
    try: b=f.get(u)
    except FetchError as e: print("@@FAIL",u,e,flush=True); continue
    print("@@",u,len(b),b.count("€"),flush=True)
    if u.endswith("txt"):
        L=b.split(); print("@@N",len(L))
        for x in L:
            if "/lv/" in x and re.search("(?i)kamera|optik|objekt",x): print("@S",x)
        continue
    d=BeautifulSoup(b,"html.parser")
    for s in d(["style","svg"]): s.decompose()
    l=[a["href"] for a in d.find_all("a",href=True)]
    print("@@links",len(set(l)),[x for x in dict.fromkeys(l) if re.search(r"page|lapa|\?|#",x)][:30])
    for x in dict.fromkeys(l):
        if re.search(r"/\d+-[^/]*$",x): print("@L",x)
    m=re.search(r"\d\s*(€|EUR)",str(d)); i=m.start() if m else 0
    print("@H",str(d)[max(0,i-5000):i+4000].replace("\n","\n@H "))
    for s in d.find_all("script"):
        if s.string and re.search("(?i)price|page|ajax|ld.json",s.string): print("@J",s.get("type"),s.string[:1500].replace("\n"," "))

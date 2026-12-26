import re
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from tracker.fetch import Fetcher, FetchError
f=Fetcher(3)
b=f.get("https://www.fotofoto.lt/sitemap.xml"); L=re.findall(r"<loc>(.*?)</loc>",b,re.S); print("#ff",L[:3],L[3000:3003],L[-3:], "nikon" in b.lower())
seen=set()
def lst(shop,u):
    try: b=f.get(u)
    except FetchError as e: print("#FAIL",u,e); return 0
    d=BeautifulSoup(b,"html.parser"); n=0
    for a in d.find_all("a",href=True):
        h=urljoin(u,a["href"]).split("#")[0]; s=h.lower()
        if h in seen or not re.search("nikon|nikkor",s) or re.search(r"plus|/angebote/|vergleich|/blog/|page=|filter|awc|mailto|palyginimas",s): continue
        seen.add(h); n+=1; print("@",shop,h,"|",a.get_text(" ",strip=True)[:90])
    print("#LIST",u,n,[urljoin(u,a["href"]) for a in d.find_all("a",href=True) if re.fullmatch(r"\s*(\d+|»|>)\s*",a.get_text())][:8])
    return n
for p in range(1,10):
    if not lst("erhardt","https://www.foto-erhardt.de/kameras/systemkameras/nikon-systemkameras.html"+(f"/{p}" if p>1 else "")): break
for p in range(1,7):
    if not lst("erhardt","https://www.foto-erhardt.de/objektive/nikon-z-objektive.html"+(f"/{p}" if p>1 else "")): break
for base in ["https://www.fotofoto.lt/fotoaparatai/sisteminiai-fotoaparatai/nikon","https://www.fotofoto.lt/objektyvai-ir-aksesuarai/objektyvai-sisteminiams-fotoaparatams/nikon","https://www.fotofoto.lt/objektyvai-ir-aksesuarai/objektyvai-sisteminiams-fotoaparatams"]:
    lst("fotofoto",base)
    for q in ("?p=2","?page=2","?p=3"): lst("fotofoto",base+q)

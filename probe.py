import re,json
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from tracker.fetch import Fetcher, FetchError
from tracker import extract
f=Fetcher(3)
def P(*x): print("@@",*x,flush=True)
RX=r"nikon|nikkor|viltrox|tamron|sigma|laowa|samyang|artisan|meike|sirui|voigtl|z-mount"
H=None
for h in ("https://bm.market","https://www.bm.market"):
    try: b=f.get(h+"/"); H=h; break
    except FetchError as e: P(h,e)
if H:
    r=f.robots[H]; P("OK",H,len(b),"sitemaps",list(r.sitemaps),"delay",r.crawl_delay("NikonCenuTrekeris"))
    try: P("ROBOTS",f._get(H+"/robots.txt").text[:900].replace("\n"," | "))
    except Exception as e: P(e)
    d=BeautifulSoup(b,"html.parser"); P("title",d.title and d.title.get_text(strip=True),"lang",d.html.get("lang"))
    P("forms",[(x.get("action"),[i.get("name") for i in x.find_all("input")][:6]) for x in d.find_all("form")][:5])
    P("cats",sorted({urljoin(H,a["href"]) for a in d.find_all("a",href=True) if re.search("foto|photo|kamer|camera|objekt|lens",a["href"].lower())})[:50])
    P("nlinks",[a["href"] for a in d.find_all("a",href=True)][:40])
    todo=list(r.sitemaps) or [H+"/sitemap.xml"]; seen=set(); Z={}
    while todo and len(seen)<70:
        u=todo.pop(0)
        if u in seen: continue
        seen.add(u)
        try: b=f.get(u)
        except FetchError as e: P("MAPFAIL",u,e); continue
        L=[x.replace("&amp;","&") for x in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</loc>",b,re.S)]
        P("MAP",u,len(L),L[:2])
        if "<sitemapindex" in b: todo+=L
        else: Z.update({x:1 for x in L if re.search(RX,x.lower())})
    P("HITS",len(Z))
    for x in list(Z)[:4000]: print("@H",x,flush=True)
    for x in [x for x in Z if re.search("nikon|nikkor",x.lower())][:3]:
        try: b=f.get(x)
        except FetchError as e: P(x,e); continue
        d=BeautifulSoup(b,"html.parser"); P("PAGE",x,len(b),d.h1 and d.h1.get_text(" ",strip=True))
        for s in ("jsonld","meta"):
            try: P("  ",s,extract.STRATEGIES[s](b))
            except Exception as e: P("  ",s,e)
        P("  TXT",d.get_text(" ",strip=True)[:500])

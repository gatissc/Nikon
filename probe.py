import re,gzip
from bs4 import BeautifulSoup
from tracker.fetch import Fetcher, FetchError
from tracker import extract
f=Fetcher(3)
def show(u):
    print("\n=====",u)
    try: b=f.get(u)
    except FetchError as e: print("FAIL",e); return
    d=BeautifulSoup(b,"html.parser")
    for s in ("jsonld","meta"):
        try: print(s,extract.STRATEGIES[s](b))
        except Exception as e: print(s,"-",e)
    print("h1:",d.h1 and d.h1.get_text(" ",strip=True)[:120])
    for m in d.find_all("meta"):
        k=m.get("property") or m.get("itemprop") or m.get("name") or ""
        if re.search("price|avail|og:title",k): print("  meta",k,"=",(m.get("content") or "")[:120])
    t=d.get_text(" ",strip=True)
    for m in list(re.finditer(r"(?i)import tax|customs|\bVAT\b|warranty",t))[:6]: print("  text:",t[max(0,m.start()-70):m.end()+90])
def smap(u,depth=0):
    try: b=f.get(u)
    except FetchError as e: print("MAP FAIL",u,e); return
    locs=re.findall(r"<loc>\s*(.*?)\s*</loc>",b)
    print("MAP",u,len(locs))
    if "<sitemapindex" in b and depth==0:
        print("  ",locs[:12])
        for l in [x for x in locs if re.search(r"product|item|/eu|en",x)][:6]: smap(l,1)
        return
    for l in locs:
        if "/eu/" in l and "nikon" in l.lower() and re.search(r"z_?-?(50|5|6|8|9|f|r)|zf|zr|24-120|180-600",l.lower()) and not re.search(r"/eu/[a-z]{2}/",l): print("  ",l)
E="https://www.e-infin.com/eu/item/"
C="https://camerasdori.com/eu/product/"
show(E+"16436/nikon_z6_iii_mirrorless_digital_camera_(body_only)")
show(C+"nikon-z6-iii-mirrorless-digital-camera-body")
show(C+"nikon-z8-mirrorless-camera-body")
show("https://www.bhphotovideo.com/c/product/1834957-REG/nikon_z6_iii_mirrorless_camera.html")
smap("https://camerasdori.com/sitemap.xml")
smap("https://www.e-infin.com/sitemap.xml")

import json,re
from bs4 import BeautifulSoup
from tracker.fetch import Fetcher, FetchError
f=Fetcher(3); seen=set()
def smap(shop,u,d=0):
    if u in seen or len(seen)>60: return
    seen.add(u)
    try: b=f.get(u)
    except FetchError as e: print("#MAPFAIL",u,e); return
    locs=[re.sub(r"<!\[CDATA\[|\]\]>|\s","",x).replace("&amp;","&") for x in re.findall(r"<loc>(.*?)</loc>",b,re.S)]
    print("#MAP",shop,u,len(locs))
    if "<sitemapindex" in b:
        for l in locs: smap(shop,l,d+1)
        return
    for l in locs:
        s=l.lower()
        if not re.search("nikon|nikkor",s): continue
        if shop in("camerasdori","einfin") and ("/eu/" not in s or re.search(r"/eu/[a-z]{2}/",s)): continue
        if shop=="erhardt" and re.search("plus|/angebote/|/vergleich/|/blog/",s): continue
        if shop=="masterfoto" and "/en/" not in s and "/lv/" not in s: continue
        print("@",shop,l)
smap("camerasdori","https://camerasdori.com/sitemap.xml")
smap("einfin","https://www.e-infin.com/sitemap.xml")
smap("fotofoto","https://www.fotofoto.lt/sitemap.xml")
smap("masterfoto","https://www.masterfoto.lv/sitemap.xml")
f._rules("https://www.foto-erhardt.de/")
r=f.robots["https://www.foto-erhardt.de"]; sm=list(r.sitemaps); print("#ERH",sm)
for u in sm or ["https://www.foto-erhardt.de/sitemap.xml"]: smap("erhardt",u)
for p in range(1,8):
    try: a=json.loads(f.get(f"https://mpphoto.lv/wp-json/wc/store/v1/products?search=nikon&per_page=50&page={p}"))
    except Exception as e: print("#API",e); break
    if not a: break
    for x in a: print("@","mpphoto",x["slug"],"|",x["name"],"|",x["prices"]["price"],x["is_in_stock"],x.get("is_on_backorder"),(x.get("stock_availability") or {}).get("text"))
for u in ["https://www.masterfoto.lv/en/mirrorless-cameras/5711-nikon-z6-iii-body-mirrorless-camera-245mp-6k-video-1890.html","https://www.fotofoto.lt/fotoaparatai/sisteminiai-fotoaparatai/nikon-z8-body","https://www.foto-erhardt.de/kameras/vollformat-kameras/nikon-z8-gehaeuse.html","https://camerasdori.com/eu/product/nikon-z8-mirrorless-camera-body","https://www.e-infin.com/eu/item/19499/nikon_z5_ii_mirrorless_digital_camera_(body_only)"]:
    try: b=f.get(u)
    except FetchError as e: print("#",u,e); continue
    print("#PAGE",u,sorted(set(re.findall(r'(?:schema\.org/|product:availability"\s*content=")(\w+)',b))))
    d=BeautifulSoup(b,"html.parser")
    for e in d.select("[class*=stock],[id*=avail],[class*=avail],[class*=liefer],[class*=deliver],.kaina")[:10]:
        print("#  ",e.name,e.get("id"),e.get("class"),e.get_text(" ",strip=True)[:130])
    t=d.get_text(" ",strip=True)
    for m in list(re.finditer(r"(?i)sandėl|in stock|out of stock|sofort lieferbar|sold out|pristat",t))[:4]: print("#  txt",t[max(0,m.start()-60):m.end()+60])

import json,re
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from concurrent.futures import ThreadPoolExecutor
from tracker.fetch import Fetcher, FetchError
from tracker import extract
U=json.load(open("urls.json"))
ST=dict(masterfoto="meta",fotofoto="fotofoto",camerasdori="jsonld",einfin="meta",erhardt="jsonld")
def more(shop,f):
    out=[]; urls=[]
    if shop=="fotofoto":
        pages=["https://www.fotofoto.lt/foto-priedai/kiti-fotopriedai/adapteriai-ir-perejimo-ziedai/%d"%i for i in range(1,9)]; rx=r"nikon[ -]?z|z[ -]mount"
    elif shop=="erhardt":
        pages=["https://www.foto-erhardt.de/objektive/%s-objektive%s.html"%(b,s) for b in("tamron","sigma","viltrox","laowa","samyang","voigtlaender") for s in("/fuer-nikon","")]; rx=r"nikon-z"
    elif shop=="einfin":
        try: b=f.get("https://www.e-infin.com/sitemap.xml")
        except FetchError: return []
        return [l for l in re.findall(r"<loc>\s*(.*?)\s*</loc>",b) if "/eu/item/" in l and re.search(r"to_z|etz|megadap|techart|nikon_z|z_mount|for_z",l.lower()) and not re.search(r"/\d+/nikon|nikkor",l.lower())]
    else: return []
    for p in pages:
        try: d=BeautifulSoup(f.get(p),"html.parser")
        except FetchError as e: print("#",shop,p,e,flush=True); continue
        for a in d.find_all("a",href=True):
            h=urljoin(p,a["href"]).split("#")[0].split("?")[0]
            if re.search(rx,(h+" "+(a.get("title") or a.get_text(" "))).lower()) and not re.search(r"plus|nikkor|/fuer-nikon\.html|deckel",h) and h not in urls and h.count("/")>4: urls.append(h)
    return urls
def run(shop):
    f=Fetcher(3); L=list(dict.fromkeys(U[shop]+more(shop,f)))
    print("#",shop,len(U[shop]),len(L),flush=True)
    for u in L:
        try: o=extract.STRATEGIES[ST[shop]](f.get(u)); print("@@",json.dumps([shop,u,o.title,str(o.price),o.stock],ensure_ascii=False),flush=True)
        except Exception as e: print("#",shop,u,str(e)[:90],flush=True)
with ThreadPoolExecutor(5) as ex: list(ex.map(run,U))

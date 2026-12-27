import re,json,html
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from tracker.fetch import Fetcher, FetchError
def P(*x): print("@@",*x,flush=True)
def R(s,u,t,p,st=""): print("@R",json.dumps([s,u,re.sub(r"\s+"," ",html.unescape(t)).strip(),p,st],ensure_ascii=False),flush=True)
B=r"viltrox|tamron|sigma|laowa|samyang|rokinon|artisan|meike|sirui|voigtl|zeiss|yongnuo|songraw|thypoch|astrhori|irix|rollei|lensbaby|nisi|mitakon|tokina"
def cards(d,u,rx):
    o={}
    for a in d.find_all("a",href=True):
        h=urljoin(u,a["href"]).split("#")[0].split("?")[0]
        if not re.search(rx,h): continue
        t=a.get("title") or a.get_text(" ",strip=True) or (a.img and a.img.get("alt")) or ""
        c=a
        for _ in range(7):
            if re.search(r"\d\s*€|€\s*\d",c.get_text(" ",strip=True)) or not c.parent: break
            c=c.parent
        x=c.get_text(" ",strip=True)
        if h not in o or len(t)>len(o[h][0]): o[h]=(t,x[:220] if len(x)<700 else "")
    return o
def sm(f,u,ok,d=0):
    try: b=f.get(u)
    except FetchError as e: P("MAPFAIL",u,e); return []
    L=[re.sub(r"<!\[CDATA\[|\]\]>|\s","",x).replace("&amp;","&") for x in re.findall(r"<loc>(.*?)</loc>",b,re.S)]
    if "<sitemapindex" in b: return [y for l in L for y in sm(f,l,ok,d+1)] if d<3 else []
    return [x for x in L if ok(x.lower())]
def maps():
    f=Fetcher(3)
    L=sm(f,"https://www.masterfoto.lv/sitemap.xml",lambda x:"/en/" in x and re.search(r"/en/(mirrorless-|compact|cinema-video-l|special-effects-l|slr-lenses|macro-ph|adapters-for-lens|digital-cam)",x) and re.search(r"canon|sony|"+B,x) and not re.search("nikon",x))
    for x in dict.fromkeys(L): R("masterfoto",x,"",0)
    P("masterfoto",len(L))
def cdori():
    f=Fetcher(3); L=sm(f,"https://camerasdori.com/sitemap.xml",lambda x:"/eu/product/" in x and not re.search(r"nikon|fuji|l-mount|leica",x) and re.search("canon|sony|rf|"+B,x))
    for x in dict.fromkeys(L): R("camerasdori",x,"",0)
    P("camerasdori",len(L))
def einf():
    f=Fetcher(3); L=sm(f,"https://www.e-infin.com/sitemap.xml",lambda x:"/eu/item/" in x and re.search("canon|sony",x) and not re.search("nikon|fuji",x))
    for x in dict.fromkeys(L): R("einfin",x,"",0)
    P("einfin",len(L))
def mpp():
    f=Fetcher(3); s=set()
    for q in ("canon","sony","rf","sel","tamron","sigma","viltrox","samyang","zeiss","laowa"):
        for p in range(1,9):
            try: a=json.loads(f.get(f"https://mpphoto.lv/wp-json/wc/store/v1/products?search={q}&per_page=100&page={p}"))
            except Exception as e: P("mpp",q,p,repr(e)[:90]); break
            for x in a:
                if x["slug"] not in s: s.add(x["slug"]); R("mpphoto",x["slug"],x["name"],int(x["prices"]["price"] or 0)/100,",".join(c["name"] for c in x.get("categories",[])))
            if len(a)<100: break
    P("mpphoto",len(s))
def ff():
    f=Fetcher(3); F="https://www.fotofoto.lt/"; s={}
    for c,m in (("fotoaparatai/sisteminiai-fotoaparatai",20),("fotoaparatai/kompaktiniai-fotoaparatai",6),("objektyvai-ir-aksesuarai/objektyvai-sisteminiams-fotoaparatams",25)):
        for p in range(1,m+1):
            try: d=BeautifulSoup(f.get(f"{F}{c}/{p}"),"html.parser")
            except FetchError as e: P("ff",c,p,e); break
            n=len(s)
            for h,(t,x) in cards(d,F,r"fotofoto\.lt/(fotoaparatai|en/cameras|objektyvai-ir-aksesuarai|en/)[^ ]*/[^/]*\d[^/]*$").items():
                if re.search("canon|sony|"+B,h) and "nikon" not in h: s.setdefault(h,(t,x))
            if len(s)==n and p>3 and "obj" not in c: break
    for h,(t,x) in s.items(): R("fotofoto",h,t,x)
    P("fotofoto",len(s))
def erh():
    f=Fetcher(3); E="https://www.foto-erhardt.de/"; s={}
    for c in ("kameras/systemkameras/canon-systemkameras.html","kameras/systemkameras/sony-systemkameras.html","objektive/canon-rf-objektive.html","objektive/sony-e-mount-objektive.html","objektive/sony-objektive.html","objektive/canon-objektive.html","kameras/systemkameras.html","objektive.html"):
        for p in range(1,30):
            u=E+c+(f"/{p}" if p>1 else "")
            try: d=BeautifulSoup(f.get(u),"html.parser")
            except FetchError as e: P("erh",c,p,e); break
            n=len(s)
            for h,v in cards(d,u,r"foto-erhardt\.de/(kameras|objektive)/.+\.html$").items():
                if re.search(r"plus|/angebote/",h) : continue
                s.setdefault(h,v)
            if p==1: P("erh",c,len(s)-n,sorted({urljoin(u,a["href"]) for a in d.find_all("a",href=True) if re.search(r"/(objektive|systemkameras)/[a-z0-9-]*(canon|sony)[a-z0-9-]*\.html$",a["href"])})[:14])
            if len(s)-n<3: break
    for h,(t,x) in s.items():
        if re.search("canon|sony|rf|"+B,h.lower()): R("erhardt",h,t,x)
    P("erhardt",len(s))
def pro():
    f=Fetcher(3); H="https://www.pro-mix.lv/lv/"; s={}
    for c,m in (("foto/fotokameras/hibridkameras-bezspogulu-kameras/",36),("foto/objektivi/hibridkameru-objektivi/",114)):
        for p in range(1,m+1):
            u=f"{H}{c}page-{p}/"
            try: d=BeautifulSoup(f.get(u),"html.parser")
            except FetchError as e: P("pro",u,e); continue
            for h,v in cards(d,u,r"item-\d+").items():
                if h not in s or len(v[0])>len(s[h][0]): s[h]=v
    for h,(t,x) in s.items():
        if not re.search("nikon|fuji|l-mount|mft|m4/3|olympus|panasonic|leica",t.lower()): R("promix",h,t,x)
    P("promix",len(s))
def dat():
    f=Fetcher(3); s={}
    for c in ("digitalas-kameras","spogulkameru-objektivi"):
        for p in range(1,30):
            u=f"https://dateks.lv/cenas/{c}/pg/{p}"
            try: d=BeautifulSoup(f.get(u),"html.parser")
            except FetchError as e: P("dat",u,e); break
            n=len(s)
            for h,v in cards(d,u,r"dateks\.lv/cenas/[^/]+/\d+-").items(): s.setdefault(h,v)
            if len(s)==n: break
    for q in ("canon+eos+r","canon+rf","sony+a7","sony+alpha","sony+fe","sony+sel","sony+zv","sony+e-mount","ilce","tamron","sigma+sony","viltrox"):
        for p in range(1,5):
            u=f"https://dateks.lv/meklet/pg/{p}?q={q}"
            try: d=BeautifulSoup(f.get(u),"html.parser")
            except FetchError: break
            n=len(s)
            for h,v in cards(d,u,r"dateks\.lv/cenas/[^/]+/\d+-").items(): s.setdefault(h,v)
            if len(s)==n: break
    for h,(t,x) in s.items():
        if re.search("canon|sony|"+B,(h+t).lower()): R("dateks",h,t,x)
    P("dateks",len(s))
def ven():
    f=Fetcher(3); V="https://www.venuslens.net/wp-json/wc/store/v1/products"
    a=json.loads(f.get(V+"?per_page=100&page=1"))+json.loads(f.get(V+"?per_page=100&page=2"))
    for x in a:
        for v in x.get("variations",[]):
            z=", ".join(f"{q['name'].replace(',','')}: {q['value']}" for q in v["attributes"])
            if re.search(r"sony|canon.?rf",z.lower()): R("laowa",f"{V}/{v['id']}#{x['permalink']}",x["name"]+" | "+z,int(x["prices"]["price"])/100)
def vil():
    f=Fetcher(3)
    for p in range(1,4):
        a=json.loads(f.get(f"https://viltrox.com/products.json?limit=250&page={p}"))["products"]
        for x in a:
            if re.search(r"(?i)sony|canon|\brf\b|e-mount",x["title"]): R("viltrox",f"https://viltrox.com/products/{x['handle']}.js",x["title"],min(float(v["price"]) for v in x["variants"]))
        if not a: break
with ThreadPoolExecutor(11) as ex:
    for n,x in [(g.__name__,ex.submit(g)) for g in (maps,cdori,einf,mpp,ff,erh,pro,dat,ven,vil)]:
        try: x.result()
        except Exception as e: P("ERR",n,repr(e)[:300])

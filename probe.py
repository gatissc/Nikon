import re,json
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from tracker.fetch import Fetcher, FetchError
from tracker import extract
Z=r"nikon[ -]*z|nikkor[ -]*z|z[ -]mount|\bftz|[ -]z adapter|e-z af|ef-z|eftz|\bpl-z\b|\bnik z\b|nikon zr"
def pro():
    f=Fetcher(3); seen={}; H="https://www.pro-mix.lv/lv/"
    for c,m in (("brand/nikon/",13),("foto/fotokameras/hibridkameras-bezspogulu-kameras/",36),("foto/objektivi/hibridkameru-objektivi/",114),("foto/objektivi/adapteri/",47)):
        for p in range(1,m+1):
            u=f"{H}{c}page-{p}/"
            try: d=BeautifulSoup(f.get(u),"html.parser")
            except FetchError as e: print("@@ pro FAIL",u,e,flush=True); continue
            for a in d.find_all("a",href=True):
                h=urljoin(u,a["href"]); k=re.search(r"item-\d+",h)
                if k:
                    t=a.get_text(" ",strip=True) or (a.img and a.img.get("alt")) or ""
                    if len(t)>len(seen.get(k[0],("",""))[1]): seen[k[0]]=(h,t)
        print("@@ pro",c,len(seen),flush=True)
    L=[(h,t) for h,t in seen.values() if re.search(Z,t.lower()) and not re.search(r"\+ ?(nikkor|z |dx|\d\d|with)|battery|grip|filter for|cage",t.lower())]
    print("@@ pro Z",len(L),flush=True); n=0
    for h,t in L:
        try: d=BeautifulSoup(f.get(h),"html.parser")
        except FetchError as e: print("@@ pro FAIL",h,e,flush=True); continue
        P=d.select_one(".product-main-block") or d; pr=P.select_one(".price")
        o=pr and pr.select_one(".old-price"); old=o.get_text(strip=True) if o else ""
        if o: o.extract()
        txt=P.get_text(" ",strip=True); a=re.findall(r"(?i)[^.|]{0,50}(?:noliktav|pieejam|piegād|pasūt|uz vietas|izpārd)[^.|]{0,60}",txt)[:3]
        print("@P",json.dumps([h,d.h1.get_text(" ",strip=True) if d.h1 else "",pr.get_text(" ",strip=True) if pr else "",old,a],ensure_ascii=False),flush=True)
        n+=1
        if n in(1,2): print("@@ pro TXT",txt[:900],"PRICES",len(P.select(".price")),flush=True)
def dat():
    f=Fetcher(3); seen={}
    def grab(u):
        try: b=f.get(u)
        except FetchError as e: print("@@ dat FAIL",u,e,flush=True); return 0
        n=0
        for a in BeautifulSoup(b,"html.parser").find_all("a",href=True):
            h=urljoin(u,a["href"]); t=a.get_text(" ",strip=True)
            if re.search(r"dateks\.lv/cenas/[^/]+/\d+-",h):
                if h not in seen: n+=1
                if len(t)>len(seen.get(h,"")): seen[h]=t
        return n
    for c in ("digitalas-kameras","spogulkameru-objektivi","spogulkameru-aksesuari","spogulkameras","objektivi"):
        for p in range(0,40):
            if not grab(f"https://dateks.lv/cenas/{c}/pg/{p}"): 
                if p: break
        print("@@ dat",c,p,len(seen),flush=True)
    for q in ("nikon","nikkor","nikon+z5","nikon+z6","nikon+z8","nikon+z50","nikon+z30","nikon+zf","nikon+z+objektivs","nikon+z+lens","viltrox+z","tamron+z","sigma+z","laowa+z","viltrox","tamron","laowa"):
        for p in range(0,4):
            if not grab(f"https://dateks.lv/meklet/pg/{p}?q={q}") and p: break
    L=[(h,t) for h,t in seen.items() if re.search(r"nikon|nikkor|z-mount|\bz\b",(t+" "+h.replace("-"," ")).lower())]
    print("@@ dat all",len(seen),"nikon",len(L),flush=True)
    for h,t in L:
        try: o=extract.jsonld(f.get(h)); print("@D",json.dumps([h,o.title,str(o.price),o.stock],ensure_ascii=False),flush=True)
        except Exception as e: print("@D",json.dumps([h,t,"",str(e)[:60]],ensure_ascii=False),flush=True)
with ThreadPoolExecutor(2) as ex:
    for x in [ex.submit(pro),ex.submit(dat)]:
        try: x.result()
        except Exception as e: print("@@ ERR",repr(e))

import json,re
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from concurrent.futures import ThreadPoolExecutor
from tracker.fetch import Fetcher, FetchError
def mpp():
    f=Fetcher(3); seen=set(); out=[]
    for q in ("nikon%20z","z-mount","nikon","nikkor"):
        for p in range(1,20):
            try: a=json.loads(f.get(f"https://mpphoto.lv/wp-json/wc/store/v1/products?search={q}&per_page=100&page={p}"))
            except Exception as e: out.append(f"#mpp {q} {p} {e}"); break
            for x in a:
                if x["slug"] in seen: continue
                seen.add(x["slug"]); out.append("@ mpphoto %s | %s | %s | %s | %s"%(x["slug"],x["name"],x["prices"]["price"],x["is_in_stock"],",".join(c["name"] for c in x.get("categories",[]))))
            if len(a)<100: break
        out.append(f"#mpp {q} pages {p} total {len(seen)}")
    return out
def lst(shop,bases,nexts,maxp):
    f=Fetcher(3); seen=set(); out=[]
    for base in bases:
        for p in range(1,maxp+1):
            u=base if p==1 else nexts(base,p); n=0
            try: b=f.get(u)
            except FetchError as e: out.append(f"#{shop} FAIL {u} {e}"); break
            d=BeautifulSoup(b,"html.parser")
            for a in d.find_all("a",href=True):
                h=urljoin(u,a["href"]).split("#")[0].split("?")[0]; t=(a.get_text(" ",strip=True) or a.get("title") or "")[:140]
                if (h,)in seen or not re.search(r"nikon[ -]?z|z[ -]mount|nikkor[ -]z|\bz[ -]bajonet",(h+" "+t).lower()): continue
                seen.add((h,)); n+=1; out.append(f"@ {shop} {h} | {t}")
            out.append(f"#{shop} {u} new={n}")
            if n==0: break
    return out
FF="https://www.fotofoto.lt/"
def ff():
    f=Fetcher(3); out=[]; seen=set()
    d=BeautifulSoup(f.get(FF+"objektyvai-ir-aksesuarai/objektyvai-sisteminiams-fotoaparatams"),"html.parser")
    out.append("#ffcats "+" ".join(sorted({a["href"].split("lt/")[-1] for a in d.find_all("a",href=True) if re.search("adapter|perejim|zied|aksesuar",a["href"])}))[:3500])
    for base,m in ((FF+"objektyvai-ir-aksesuarai/objektyvai-sisteminiams-fotoaparatams",25),):
        for p in range(1,m+1):
            try: d=BeautifulSoup(f.get(f"{base}/{p}"),"html.parser")
            except FetchError as e: out.append(f"#ff {p} {e}"); break
            n=0
            for a in d.find_all("a",href=True):
                h=urljoin(FF,a["href"]).split("#")[0].split("?")[0]; t=(a.get("title") or a.get_text(" ",strip=True) or "")[:150]
                if h in seen or not re.search(r"nikon|nikkor",(h+t).lower()): continue
                seen.add(h); n+=1; out.append(f"@ fotofoto {h} | {t}")
            out.append(f"#ff {p} new={n}")
    return out
def erh(): return lst("erhardt",["https://www.foto-erhardt.de/objektive/nikon-z-objektive.html"],lambda b,p:f"{b}/{p}",14)
with ThreadPoolExecutor(3) as ex:
    for r in ex.map(lambda g:g(),(mpp,ff,erh)): print("\n".join(r))

import re,json
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from tracker.fetch import Fetcher, FetchError
RX=r"nikon|nikkor|viltrox|tamron|sigma|laowa|samyang|artisan|meike|sirui|voigtl|z-mount|\bz\b"
def pro():
    f=Fetcher(3); o=[]; seen={}
    H="https://www.pro-mix.lv/lv/"
    for c in ("brand/nikon/","foto/fotokameras/hibridkameras-bezspogulu-kameras/","foto/objektivi/hibridkameru-objektivi/","foto/objektivi/adapteri/"):
        nxt=[H+c]; done=set()
        while nxt and len(done)<45:
            u=nxt.pop(0)
            if u in done: continue
            done.add(u)
            try: b=f.get(u)
            except FetchError as e: o.append(f"@@ pro FAIL {u} {e}"); continue
            d=BeautifulSoup(b,"html.parser"); n=0
            for a in d.find_all("a",href=True):
                h=urljoin(u,a["href"]); t=a.get_text(" ",strip=True) or a.get("title") or (a.img and a.img.get("alt")) or ""
                if re.search(r"item-\d+",h):
                    if h not in seen: n+=1
                    if len(t)>len(seen.get(h,"")): seen[h]=t
                elif u.split("?")[0].rstrip("/") in h and re.search(r"[?&/](page|p|PAGEN_\d+)[=\-/]?\d+",h) and h not in done and h not in nxt: nxt.append(h)
            if len(done)<3: o.append(f"@@ pro {u} items {n} next {nxt[:4]} hrefs "+str([a['href'] for a in d.find_all('a',href=True) if re.fullmatch(r'\s*(\d+|>|»)\s*',a.get_text())][:8]))
        o.append(f"@@ pro {c} pages {len(done)} total {len(seen)}")
    o+=[f"@H pro {h} | {t[:150]}" for h,t in seen.items() if re.search(RX,t.lower())]
    b=f.get("https://www.pro-mix.lv/lv/foto/objektivi/hibridkameru-objektivi/item-64321/"); d=BeautifulSoup(b,"html.parser")
    e=d.select_one(".price"); 
    while e and len(e.get_text(strip=True))<160 and e.parent: e=e.parent
    o.append("@@ pro HTML "+re.sub(r"\s+"," ",str(e))[:2500]); return o
def dat():
    f=Fetcher(3); o=[]; seen={}
    b=f.get("https://dateks.lv/cenas/digitalas-kameras"); d=BeautifulSoup(b,"html.parser")
    o.append("@@ dat forms "+str([(x.get("action"),x.get("method"),[(i.get("name"),i.get("value")) for i in x.find_all("input")][:8]) for x in d.find_all("form")][:4]))
    o.append("@@ dat pag "+str([a["href"] for a in d.find_all("a",href=True) if re.search(r"page|lapa|pg|/\d+$|brand|razot|nikon",a["href"],re.I)][:15]))
    o.append("@@ dat cats "+str(sorted({a["href"] for a in d.find_all("a",href=True) if re.search("foto|kamer|objekt",a["href"])})[:50]))
    Q=("nikon z","nikkor z","nikon","viltrox","tamron nikon z","sigma nikon z","laowa","nikon z adapteris","voigtlander","samyang nikon z","meike","ttartisan")
    for q in Q:
        for tpl in ("https://dateks.lv/meklet?q=%s","https://dateks.lv/cenas?q=%s","https://dateks.lv/search?q=%s"):
            u=tpl%q.replace(" ","+")
            try: b=f.get(u)
            except FetchError as e:
                if q==Q[0]: o.append(f"@@ dat {u} {e}")
                continue
            d=BeautifulSoup(b,"html.parser"); n=0
            for a in d.find_all("a",href=True):
                h=urljoin(u,a["href"])
                if re.search(r"/cenas/[^/]+/\d+-",h):
                    t=a.get_text(" ",strip=True) or a.get("title") or ""
                    if h not in seen: n+=1
                    if len(t)>len(seen.get(h,"")): seen[h]=t
            o.append(f"@@ dat {u} len {len(b)} new {n} pag "+str([a['href'] for a in d.find_all('a',href=True) if re.fullmatch(r'\s*(\d+|>|»)\s*',a.get_text())][:6]))
            if n: break
    o+=[f"@H dat {h} | {t[:150]}" for h,t in seen.items() if re.search(RX,(t+h).lower())]
    return o
with ThreadPoolExecutor(2) as ex:
    for x in [ex.submit(pro),ex.submit(dat)]:
        try: print("\n".join(x.result()),flush=True)
        except Exception as e: print("@@ ERR",repr(e))

import re,json,gzip
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from tracker.fetch import Fetcher, FetchError
from tracker import extract
RX=r"nikon|nikkor|viltrox|tamron|sigma|laowa|samyang|ttartisan|7artisans|meike|sirui|voigtl|z-mount"
def run(a):
    n,host,pages=a; o=[]; p=lambda *x:o.append("@@ "+n+" "+" ".join(map(str,x))); f=Fetcher(3)
    try: _,rules=f._rules(host+"/")
    except FetchError as e: p("ROBOTS",e); return o
    p("robots ok; crawl-delay",rules.crawl_delay("NikonCenuTrekeris"),"sitemaps",list(rules.sitemaps)[:6])
    for u in pages:
        try: b=f.get(u)
        except FetchError as e: p("FAIL",u,e); continue
        d=BeautifulSoup(b,"html.parser"); p("PAGE",u,len(b),"h1:",d.h1 and d.h1.get_text(" ",strip=True)[:100])
        for s in ("jsonld","meta"):
            try: p("  ",s,extract.STRATEGIES[s](b))
            except Exception as e: p("  ",s,"-",e)
        for e in d.select("[itemprop=price],[class*=price],[id*=price]")[:6]: p("   el",e.name,e.get("id"),e.get("class"),e.get("content"),e.get_text(" ",strip=True)[:70])
        L=sorted({urljoin(u,x["href"]) for x in d.find_all("a",href=True) if re.search(RX,(x["href"]+x.get_text()).lower())}); p("   links",len(L),L[:12])
    todo=list(rules.sitemaps) or [host+"/sitemap.xml"]; seen=set(); H=[]
    while todo and len(seen)<45:
        u=todo.pop(0)
        if u in seen: continue
        seen.add(u)
        try: b=f.get(u)
        except FetchError as e: p("MAPFAIL",u,e); continue
        L=[x.replace("&amp;","&") for x in re.findall(r"<loc>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</loc>",b,re.S)]
        p("MAP",u,len(L),L[:1])
        if "<sitemapindex" in b: todo+=[x for x in L if not re.search(r"/(ru|fi|et|lt|en)[/_-]|image|blog|news",x)]
        else: H+=[x for x in L if re.search(RX,x.lower())]
    H=list(dict.fromkeys(H)); p("HITS",len(H))
    o+=["@H "+n+" "+x for x in H[:3000]]
    return o
def mpp():
    f=Fetcher(3); o=[]; seen=set()
    for q in ("nikon","z-mount","viltrox","tamron","sigma","laowa","samyang","ttartisan","7artisans","meike","sirui","voigtlander","zeiss","adapter"):
        for pg in range(1,5):
            try: a=json.loads(f.get(f"https://mpphoto.lv/wp-json/wc/store/v1/products?search={q}&per_page=100&page={pg}"))
            except Exception as e: o.append(f"@@ mpp {q} {e}"); break
            for x in a:
                if x["slug"] not in seen: seen.add(x["slug"]); o.append(f'@M {x["slug"]} | {x["name"]} | {x["prices"]["price"]} | {x["is_in_stock"]}')
            if len(a)<100: break
    return o
S=[("dateks","https://dateks.lv",["https://dateks.lv/en/cenas/digitalas-kameras/1159453-nikon-zf-body","https://dateks.lv/cenas/digitalas-kameras"]),
("smartech","https://www.smartech.ee",["https://www.smartech.ee/lv/products/fototehnika-ja-valvekaamerad/foto-spordikaamerad-binoklid/fotokaamerad/4722061-nikon-z6-iii-jrjestelmkamera--24-120-mm-f4-objektiivi-voa130k002"]),
("promix","https://www.pro-mix.lv",["https://www.pro-mix.lv/ru/foto-video-optika/zerkaljnye-fotokamery/objektivy-dlya-bezzerkaljnykh-kamer/item-64321/"])]
with ThreadPoolExecutor(4) as ex:
    a=[ex.submit(run,s) for s in S]+[ex.submit(mpp)]
    for x in a:
        try: print("\n".join(x.result()),flush=True)
        except Exception as e: print("@@ ERR",repr(e))

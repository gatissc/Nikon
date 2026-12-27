import re,json
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup
from tracker.fetch import Fetcher, FetchError
def P(*x): print("@@",*x,flush=True)
def page(f,u):
    try: b=f.get(u)
    except FetchError as e: P("FAIL",u,e); return
    d=BeautifulSoup(b,"html.parser"); P("PAGE",u,len(b),d.title and d.title.get_text(strip=True)[:90])
    for m in d.find_all("meta"):
        k=m.get("property") or m.get("itemprop") or ""
        if re.search("price|currency",k): P("  meta",k,m.get("content"))
    for s in d.find_all("script",type="application/ld+json")[:3]: P("  LD",(s.string or "")[:500])
    t=d.get_text(" ",strip=True)
    for m in list(re.finditer(r"(?i)\bVAT\b|customs|import dut|ship(s|ping)? (from|to)|warehouse|warranty|Europe",t))[:8]: P("  txt",t[max(0,m.start()-80):m.end()+110])
def vil():
    f=Fetcher(3); H="https://viltrox.com"
    page(f,H+"/"); page(f,H+"/policies/shipping-policy")
    for u in (H+"/cart.js",H+"/meta.json"):
        try: P(u,f.get(u)[:700])
        except FetchError as e: P("FAIL",u,e)
    n=0
    for p in range(1,8):
        try: a=json.loads(f.get(f"{H}/products.json?limit=250&page={p}"))["products"]
        except Exception as e: P("products.json",p,repr(e)[:200]); break
        if not a: break
        for x in a:
            n+=1
            for v in x["variants"]:
                if re.search(r"(?i)nikon|\bz\b|z.mount",x["title"]+" "+v["title"]): print("@V",json.dumps([x["handle"],x["title"],v["id"],v["title"],v["price"],v.get("compare_at_price"),v["available"]],ensure_ascii=False),flush=True)
    P("viltrox products",n)
    try: P("contextual EUR",json.dumps(json.loads(f.get(H+"/products.json?limit=2&country=LV"))["products"][0]["variants"][0])[:300])
    except Exception as e: P("ctx",repr(e)[:150])
def ven():
    f=Fetcher(3); H="https://www.venuslens.net"
    page(f,H+"/")
    for u in (H+"/shipping/",H+"/shipping-policy/",H+"/faq/"): page(f,u)
    n=0
    for p in range(1,12):
        try: a=json.loads(f.get(f"{H}/wp-json/wc/store/v1/products?per_page=100&page={p}"))
        except Exception as e: P("woo",p,repr(e)[:200]); break
        for x in a:
            n+=1; pr=x["prices"]
            at=[(z["name"],[y["name"] for y in z.get("terms",[])]) for z in x.get("attributes",[])]
            print("@L",json.dumps([x["slug"],x["name"],x["type"],pr["price"],pr["regular_price"],pr["currency_code"],pr.get("price_range"),x["is_in_stock"],at,[(v["id"],[(q["name"],q["value"]) for q in v["attributes"]]) for v in x.get("variations",[]) if re.search("nikon.?z|z.?mount",json.dumps(v).lower())]],ensure_ascii=False),flush=True)
        if len(a)<100: break
    P("venus products",n)
def ecb():
    f=Fetcher(1)
    try: b=f.get("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"); P("ECB",re.findall(r"time='([\d-]+)'",b),re.findall(r"currency='USD' rate='([\d.]+)'",b))
    except FetchError as e: P("ECB",e)
with ThreadPoolExecutor(3) as ex:
    for x in [ex.submit(g) for g in (vil,ven,ecb)]:
        try: x.result()
        except Exception as e: P("ERR",repr(e))

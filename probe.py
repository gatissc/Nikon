import re,json
from bs4 import BeautifulSoup
from tracker.fetch import Fetcher, FetchError
f=Fetcher(3)
def P(*x): print("@@",*x,flush=True)
for u in ("https://viltrox.com/policies/shipping-policy","https://viltrox.com/pages/faq","https://www.venuslens.net/faq/"):
    try: t=BeautifulSoup(f.get(u),"html.parser")
    except FetchError as e: P(u,e); continue
    m=t.select_one(".shopify-policy__body") or t.select_one("main") or t; x=m.get_text(" ",strip=True)
    P(u,len(x),x[:3800])
for u in ("https://viltrox.com/products/af-35mm-f1-8-z.js","https://viltrox.com/products/viltrox-af-23mm-f1-4-aps-c-lens-for-nikon-z-mount.js","https://viltrox.com/products/af-35mm-f1-8-z.json"):
    try:
        j=json.loads(f.get(u)); j=j.get("product",j); P(u,j["title"],json.dumps([{k:v.get(k) for k in("id","title","price","compare_at_price","available","price_currency")} for v in j["variants"]]))
    except Exception as e: P(u,repr(e)[:200])
for i in (65901,64639,65118,65835):
    try:
        j=json.loads(f.get(f"https://www.venuslens.net/wp-json/wc/store/v1/products/{i}")); P(i,j["name"],"|",j.get("variation"),"|",j["type"],j["parent"],j["permalink"],j["prices"]["price"],j["prices"]["regular_price"],j["is_in_stock"],j.get("is_on_backorder"),j.get("stock_availability"))
    except Exception as e: P(i,repr(e)[:200])

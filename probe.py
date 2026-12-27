from tracker.fetch import Fetcher, FetchError
import time
for i in range(3):
    f=Fetcher(3)
    for u in ["https://www.rdveikals.lv/products/lv/520/762386/sort/5/filter/0_0_0_0/Z5-II-Black-hibr%C4%ABdkamera.html"]:
        try:
            b=f.get(u); print("@@ OK",len(b),b[b.find("og:title")-20:b.find("og:title")+120].replace("\n"," "))
        except FetchError as e: print("@@",e)
    r=f.session.get("https://www.rdveikals.lv/robots.txt",timeout=30); print("@@ robots",r.status_code,r.headers.get("server"),r.headers.get("cf-mitigated"),r.text[:160].replace("\n"," "))
    time.sleep(60)

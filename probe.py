import re,time
from tracker.fetch import Fetcher
f=Fetcher(3)
for k in range(2):
    for p in ("/robots.txt","/sitemap.xml","/lv/nikon-z5-ii-body","/en/nikon-z5-ii-body"):
        r=f._get("https://bm.market"+p); t=re.sub(r"\s+"," ",r.text)
        print("@@",p,r.status_code,r.headers.get("server"),"mitigated:",r.headers.get("cf-mitigated"),len(r.text),"|",t[:1200 if "robots" in p and k==0 else 160],flush=True); time.sleep(5)
    time.sleep(60)

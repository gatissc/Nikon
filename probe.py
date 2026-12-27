import re,collections
from bs4 import BeautifulSoup
from urllib.parse import urljoin,urlsplit
from tracker.fetch import Fetcher, FetchError
f=Fetcher(3); H="https://www.balticdata.lv"
L=re.findall(r"<loc>\s*(.*?)\s*</loc>",f.get(H+"/sitemap.xml"),re.S)
lv=[x for x in L if "/lv/" in x]
print("@@ depth",collections.Counter(urlsplit(x).path.count("/") for x in lv))
print("@@ top",collections.Counter(urlsplit(x).path.split("/")[2] for x in lv).most_common(25))
print("@@ foto",[x for x in lv if re.search("foto|kamer|objektiv|canon|sony-a|fuji",x.lower())][:60])
print("@@ sample",lv[5000:5006])
for q in ("nikon","nikkor","nikon z","viltrox","tamron","sigma","canon eos","fotokamera","objektīvs"):
    try: b=f.get(H+"/lv/produkti-meklet?q="+q.replace(" ","+"))
    except FetchError as e: print("@@ Q",q,e); continue
    d=BeautifulSoup(b,"html.parser")
    for x in d(["script","style","nav","header","footer"]): x.decompose()
    t=d.get_text(" ",strip=True)
    links=list(dict.fromkeys(urljoin(H,a["href"])+" | "+a.get_text(" ",strip=True)[:90] for a in d.find_all("a",href=True) if a.get_text(strip=True)))
    print("@@ Q",q,len(b),"h1",d.h1 and d.h1.get_text(strip=True),"|",t[:260].replace("\n"," "))
    for l in links[:14]: print("@@    ",l)
for c in ("/lv/audio-foto-video",):
    d=BeautifulSoup(f.get(H+c),"html.parser")
    print("@@ sub",sorted({a["href"].replace(H,"")+"="+a.get_text(" ",strip=True)[:40] for a in d.find_all("a",href=True) if "audio-foto-video" in a["href"]}))

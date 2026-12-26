import re
from bs4 import BeautifulSoup
from tracker.fetch import Fetcher, FetchError
from tracker import extract
U="""https://www.fotofoto.lt/fotoaparatai/sisteminiai-fotoaparatai/nikon-z6-iii-body
https://www.fotofoto.lt/en/cameras/mirrorless-cameras/nikon-z5-ii-body32774
https://www.fotoaparatas.lt/en/nikon-z6-iii-body
https://www.fotoaparatas.lt/en/nikon-z8-body
https://www.fotokoch.de/Nikon-Z5-II_61498.html
https://www.fotokoch.de/Nikon-Z8-Gehaeuse_64917.html
https://www.foto-erhardt.de/kameras/vollformat-kameras/nikon-z6-iii-gehaeuse.html""".split()
f=Fetcher(3)
for u in U:
    print("\n=====",u)
    try: b=f.get(u)
    except FetchError as e: print("FAIL",e); continue
    for s in ("jsonld","meta"):
        try: o=extract.STRATEGIES[s](b); print(s,o)
        except Exception as e: print(s,"-",e)
    d=BeautifulSoup(b,"html.parser")
    print(len(b),"h1:",d.h1 and d.h1.get_text(" ",strip=True)[:120])
    for m in d.select('[itemprop=price]')[:4]: print("itemprop",m.name,m.attrs,m.get_text(strip=True)[:30])
    n=0
    for e in d.find_all(True):
        t=e.get_text(" ",strip=True)
        if e.name not in("script","style","option") and len(t)<45 and re.search(r"\d[\d\s.,]*(-)?\s*(€|EUR)|€\s*\d|\d,-",t) and not any(re.search(r"\d",c.get_text()) for c in e.find_all(True)):
            path=" > ".join(x.name+("#"+x["id"] if x.get("id") else "")+"".join("."+c for c in x.get("class",[])) for x in list(e.parents)[2::-1]+[e])
            print("  ",path[:200],"|",t); n+=1
            if n>=14: break

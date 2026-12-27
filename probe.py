import base64,re,zlib
from tracker.fetch import Fetcher
f=Fetcher(3); H="https://center.lv/lv/sony/Fotokameras-Videokameras-un-Optika/"
for n,u in (("kam",H+"Fotokameras/"),("obj",H+"Objektivi/")):
    b=base64.b64encode(zlib.compress(f.get(u).encode(),9)).decode()
    for i in range(0,len(b),4000): print("@Z",n,b[i:i+4000],flush=True)

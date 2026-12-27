import requests
from tracker import fetch
ua=getattr(fetch,"USER_AGENT",None) or getattr(fetch,"UA",None)
print("UA",ua)
r=requests.get("https://center.lv/robots.txt",headers={"User-Agent":ua} if ua else {},timeout=40)
print(r.status_code,r.headers.get("server"),len(r.text));print(r.text[:9000])

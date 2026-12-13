import re, json, urllib.request, html, time
def get(u):
    r=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0 (kaitaku-map; personal use; hourly)","Accept-Language":"ja"})
    return urllib.request.urlopen(r,timeout=30).read().decode("utf-8","replace")
def T(s): return html.unescape(re.sub(r"<[^>]+>","",s or "")).strip()
out={}
for u in ["https://transit.yahoo.co.jp/diainfo"]+[f"https://transit.yahoo.co.jp/diainfo/area/{a}" for a in range(0,13)]:
    try: p=get(u)
    except Exception as e: out[u]=str(e); continue
    time.sleep(0.5)
    hits=[(a,T(b)) for a,b in re.findall(r'href="([^"]*diainfo[^"]*)"[^>]*>(.*?)</a>',p,re.S) if re.search("成田|エクスプレス|特急",T(b))]
    i=p.find("成田エクスプレス")
    out[u]={"hits":hits[:20],"ctx":re.sub(r"\s+"," ",p[max(0,i-400):i+200]) if i>=0 else "","areas":sorted(set(re.findall(r'/diainfo/area/\d+',p)))}
json.dump(out,open("probe/out.json","w"),ensure_ascii=False,indent=1)

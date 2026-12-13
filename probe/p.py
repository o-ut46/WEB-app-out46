import re, json, urllib.request, html, time
def get(u):
    r=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0 (kaitaku-map; personal use; daily)","Accept-Language":"ja"})
    return urllib.request.urlopen(r,timeout=30).read().decode("utf-8","replace")
def T(s): return html.unescape(re.sub(r"<[^>]+>","",s or "")).strip()
out={}
p=get("https://transit.yahoo.co.jp/timetable/22709")
out["list_links"]=[(a,T(b)) for a,b in re.findall(r'href="(/timetable/22709/[^"]*)"[^>]*>(.*?)</a>',p,re.S)]
i=p.find('/timetable/22709/'); out["list_ctx"]=re.sub(r"\s+"," ",p[max(0,i-3000):i+1500])
for kind in ["", "?kind=1","?kind=2","?kind=4"]:
    q=get("https://transit.yahoo.co.jp/timetable/22911/3230"+kind); time.sleep(1)
    m=re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',q,re.S)
    if m:
        nd=json.loads(m[1]); s=json.dumps(nd,ensure_ascii=False)
        out["nd"+kind]=s[:200]
        def walk(o,path,acc):
            if isinstance(o,dict):
                for k,v in o.items(): walk(v,path+"/"+k,acc)
            elif isinstance(o,list):
                acc.append((path,len(o))); 
                for j,v in enumerate(o[:2]): walk(v,path+f"[{j}]",acc)
        acc=[]; walk(nd,"",acc); out["nd_paths"+kind]=acc[:120]
        j=s.find('"hour"'); out["nd_hour_ctx"+kind]=s[max(0,j-1500):j+2500]
        out["nd_len"+kind]=len(s)
    else:
        out["nohd"+kind]=True
        j=q.rfind("23"); out["tail"+kind]=re.sub(r"\s+"," ",T(q))[-3000:]
    out["kindlinks"+kind]=[(a,T(b)) for a,b in re.findall(r'href="([^"]*kind=[^"]*)"[^>]*>(.*?)</a>',q,re.S)][:10]
json.dump(out,open("probe/out.json","w"),ensure_ascii=False,indent=1)

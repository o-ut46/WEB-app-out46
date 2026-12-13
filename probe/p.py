import re, json, urllib.request, html, urllib.parse, time
def get(u):
    r=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0 (kaitaku-map; personal use; daily)","Accept-Language":"ja"})
    return urllib.request.urlopen(r,timeout=30).read().decode("utf-8","replace")
def T(s): return html.unescape(re.sub(r"<[^>]+>","",s or "")).strip()
out={}
for name in ["羽田空港第1・第2ターミナル(京急)","羽田空港第1ターミナル(東京モノレール)","品川"]:
    u="https://transit.yahoo.co.jp/station/search?q="+urllib.parse.quote(name)
    try: p=get(u)
    except Exception as e: out[name]=str(e); continue
    links=re.findall(r'href="([^"]*(?:/station/|/timetable/)[^"]*)"[^>]*>(.*?)</a>',p,re.S)
    out[name]={"links":[(a,T(b)) for a,b in links][:80],"len":len(p)}
    time.sleep(1)
# follow first timetable link found
tt=[l for v in out.values() if isinstance(v,dict) for l in v["links"] if "/timetable/" in l[0]]
out["tt_sample_links"]=tt[:10]
if tt:
    u=tt[0][0]; u=u if u.startswith("http") else "https://transit.yahoo.co.jp"+u
    p=get(u); out["tt_url"]=u
    out["tt_links"]=[(a,T(b)) for a,b in re.findall(r'href="([^"]*timetable[^"]*)"[^>]*>(.*?)</a>',p,re.S)][:60]
    i=p.find("tblDiaDetail"); 
    if i<0: i=p.find("時刻表")
    out["tt_html"]=p[i:i+6000]
    out["tt_tail_hours"]=re.findall(r'<tr[^>]*id="hh_(\d+)"',p)
    j=p.rfind('id="hh_'); out["tt_last_rows"]=p[j:j+3000] if j>=0 else ""
json.dump(out,open("probe/out.json","w"),ensure_ascii=False,indent=1)

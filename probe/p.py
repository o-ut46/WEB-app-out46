import re, json, urllib.request, html, time
UA={"User-Agent":"Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1","Accept-Language":"ja"}
def get(u):
    try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40).read().decode("utf-8","replace")
    except Exception as e: return "ERR "+str(e)
out={}
for u in ["https://www.bushikaku.net/robots.txt","https://www.enjoytokyo.jp/robots.txt"]:
    out[u]=get(u)[:3000]
p=get("https://www.bushikaku.net/expedition/event/shows/209/")
out["bus_len"]=len(p)
i=p.find("杏里"); out["bus_ctx"]=re.sub(r"\s+"," ",p[max(0,i-4000):i+3000])
out["bus_links"]=sorted(set(re.findall(r'href="([^"]*(?:shows|area|pref|page)[^"]*)"',p)))[:120]
out["bus_forms"]=re.findall(r'<(?:select|option|input)[^>]{0,200}>',p)[:150]
time.sleep(1)
for u in ["https://www.enjoytokyo.jp/event/list/cat0314/","https://www.enjoytokyo.jp/event/list/cat0314/2/","https://www.enjoytokyo.jp/event/list/pref13/cat0314/"]:
    q=get(u); i=q.find('/event/'+'')
    m=[x for x in re.finditer(r'href="(https://www\.enjoytokyo\.jp)?/event/\d+/"',q)]
    out[u]={"len":len(q),"n_event_links":len(m),"ctx":re.sub(r"\s+"," ",q[m[0].start()-2500:m[0].start()+2500]) if m else q[:1500]}
    time.sleep(1)
json.dump(out,open("probe/out.json","w"),ensure_ascii=False,indent=1)

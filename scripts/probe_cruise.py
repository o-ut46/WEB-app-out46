"""一時的な調査用：港湾局の客船入港予定（Power BI 公開レポート）のデータ取得テスト"""
import os, re, json, gzip, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36", "Accept-Language": "ja", "Accept-Encoding": "gzip"}
os.makedirs("probe", exist_ok=True)
def req(u, data=None, h=None):
    hh = dict(UA); hh.update(h or {})
    try:
        with urllib.request.urlopen(urllib.request.Request(u, data=data, headers=hh), timeout=60) as r:
            b = r.read()
            if b[:2] == b"\x1f\x8b": b = gzip.decompress(b)
            return r.status, b.decode("utf-8", "replace")
    except Exception as e:
        b = ""
        try:
            x = e.read(); x = gzip.decompress(x) if x[:2] == b"\x1f\x8b" else x; b = x.decode("utf-8", "replace")[:1500]
        except Exception: pass
        return f"{e} {b}", ""
idx = []
KEY = "2dbe2395-035d-4768-9248-9942b106efb0"
API = "https://wabi-japan-east-b-primary-api.analysis.windows.net"
H = {"X-PowerBI-ResourceKey": KEY, "Accept": "application/json"}
st, s = req(f"{API}/public/reports/{KEY}/modelsAndExploration?preferReadOnlySession=true", h=H)
open("probe/pbi_models.json", "w").write(s); idx.append(f"models {st} {len(s)}")
m = json.loads(s); model = m["models"][0]; mid = model["id"]; dsid = model.get("dbName") or model.get("id")
ex = m["exploration"]; rid = ex["report"]["objectId"] if "report" in ex else ""
idx.append(f"model {mid} db {model.get('dbName')} report {rid}")
n = 0
for sec in ex["sections"]:
    idx.append("SECTION " + str(sec.get("displayName")))
    for v in sec["visualContainers"]:
        c = json.loads(v["config"]); sv = c.get("singleVisual", {}); pq = sv.get("prototypeQuery")
        idx.append(f"  visual {sv.get('visualType')} {json.dumps(pq, ensure_ascii=False)[:800] if pq else ''}")
        if not pq or not pq.get("Select"): continue
        body = {"version": "1.0.0", "queries": [{"Query": {"Commands": [{"SemanticQueryDataShapeCommand": {"Query": pq,
                 "Binding": {"Primary": {"Groupings": [{"Projections": list(range(len(pq["Select"])))}]}, "DataReduction": {"DataVolume": 3, "Primary": {"Window": {"Count": 1000}}}, "Version": 1}}}]},
                 "QueryId": "", "ApplicationContext": {"DatasetId": model.get("dbName"), "Sources": [{"ReportId": rid}]}}], "cancelQueries": [], "modelId": mid}
        st2, s2 = req(f"{API}/public/reports/querydata?synchronous=true", json.dumps(body).encode(), dict(H, **{"Content-Type": "application/json;charset=UTF-8"}))
        n += 1; open(f"probe/pbi_q{n}.json", "w").write(s2); idx.append(f"    -> q{n} {str(st2)[:300]} {len(s2)}")
open("probe/_index.txt", "w").write("\n".join(idx)); print("\n".join(idx))

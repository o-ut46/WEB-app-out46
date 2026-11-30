"""一時的な調査用：港湾局の客船入港予定（Power BI 公開レポート）の中身と竹芝の係留予定を取得する"""
import os, re, json, time, urllib.request
UA = {"User-Agent": "Mozilla/5.0", "Accept-Language": "ja"}
os.makedirs("probe", exist_ok=True)
def req(u, data=None, h=None):
    hh = dict(UA); hh.update(h or {})
    try:
        with urllib.request.urlopen(urllib.request.Request(u, data=data, headers=hh), timeout=40) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except Exception as e:
        body = ""
        try: body = e.read().decode("utf-8", "replace")[:2000]
        except Exception: pass
        return f"{e} {body}", ""
idx = []
KEY = "2dbe2395-035d-4768-9248-9942b106efb0"; TEN = "d0302fcc-3e81-49c3-8235-d311a3684cfc"
st, s = req(f"https://api.powerbi.com/public/routing/cluster/{TEN}"); idx.append(f"cluster {st} {s[:300]}")
cl = ""
try: cl = json.loads(s)["FixedClusterUri"].rstrip("/")
except Exception: cl = "https://wabi-japan-east-a-primary-redirect.analysis.windows.net"
api = re.sub(r"^https://([^.]+)-redirect", r"https://\1-api", cl).replace("-redirect", "-api")
if "-api" not in api: api = cl
idx.append("api " + api)
H = {"X-PowerBI-ResourceKey": KEY, "Accept": "application/json"}
st, s = req(f"{api}/public/reports/{KEY}/modelsAndExploration?preferReadOnlySession=true", h=H); idx.append(f"models {st} {len(s)}")
open("probe/pbi_models.json", "w").write(s)
try:
    m = json.loads(s); mid = m["models"][0]["id"]; idx.append(f"modelId {mid}")
    st, s2 = req(f"{api}/public/reports/conceptualschema", json.dumps({"modelIds": [mid]}).encode(), dict(H, **{"Content-Type": "application/json"}))
    idx.append(f"schema {st} {len(s2)}"); open("probe/pbi_schema.json", "w").write(s2)
except Exception as e: idx.append(f"err {e}")
for u in ["https://www.tptc.co.jp/terminal/guide/takeshiba/waiting", "https://www.tptc.co.jp/terminal/guide/harumi", "https://www.tptc.co.jp/terminal/guide/harumi/arrival"]:
    st, h = req(u); open("probe/" + re.sub(r"[^A-Za-z0-9]+", "_", u)[:140] + ".html", "w").write(h); idx.append(f"{st}\t{len(h)}\t{u}")
open("probe/_index.txt", "w").write("\n".join(idx)); print("\n".join(idx))

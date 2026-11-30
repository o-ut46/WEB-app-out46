"""一時的な調査用：港湾局の客船入港予定（Power BI 公開レポート）"""
import os, re, json, time, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36", "Accept-Language": "ja"}
os.makedirs("probe", exist_ok=True)
def req(u, data=None, h=None):
    hh = dict(UA); hh.update(h or {})
    try:
        with urllib.request.urlopen(urllib.request.Request(u, data=data, headers=hh), timeout=40) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except Exception as e:
        b = ""
        try: b = e.read().decode("utf-8", "replace")[:1500]
        except Exception: pass
        return f"{e} {b}", ""
idx = []
R = "eyJrIjoiMmRiZTIzOTUtMDM1ZC00NzY4LTkyNDgtOTk0MmIxMDZlZmIwIiwidCI6ImQwMzAyZmNjLTNlODEtNDljMy04MjM1LWQzMTFhMzY4NGNmYyJ9"
KEY = "2dbe2395-035d-4768-9248-9942b106efb0"
st, h = req("https://app.powerbi.com/view?r=" + R); open("probe/pbi_view.html", "w").write(h); idx.append(f"view {st} {len(h)}")
for m in sorted(set(re.findall(r"https://wabi-[a-z0-9-]+\.analysis\.windows\.net", h))): idx.append("  host " + m)
m = re.search(r"resolvedClusterUri\s*=\s*'([^']+)'", h); idx.append("  resolved " + (m[1] if m else "-"))
hosts = []
if m: hosts.append(m[1].rstrip("/"))
hosts += [x for x in sorted(set(re.findall(r"https://wabi-[a-z0-9-]+\.analysis\.windows\.net", h)))]
H = {"X-PowerBI-ResourceKey": KEY, "Accept": "application/json"}
for base in hosts[:6]:
    api = base.replace("-redirect", "").replace("global-cdn", "x")
    for a in [base.replace("-redirect", "-api"), base]:
        st, s = req(f"{a}/public/reports/{KEY}/modelsAndExploration?preferReadOnlySession=true", h=H)
        idx.append(f"  try {a} -> {str(st)[:200]} {len(s)}")
        if s:
            open("probe/pbi_models.json", "w").write(s)
            try:
                mm = json.loads(s); mid = mm["models"][0]["id"]
                st2, s2 = req(f"{a}/public/reports/conceptualschema", json.dumps({"modelIds": [mid]}).encode(), dict(H, **{"Content-Type": "application/json"}))
                open("probe/pbi_schema.json", "w").write(s2); idx.append(f"  schema {st2} {len(s2)} model {mid}")
            except Exception as e: idx.append(f"  err {e}")
            break
    if os.path.exists("probe/pbi_schema.json"): break
open("probe/_index.txt", "w").write("\n".join(idx)); print("\n".join(idx))

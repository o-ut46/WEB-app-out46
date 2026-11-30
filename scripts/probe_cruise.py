"""一時的な調査用：東京港港湾情報システム（係船施設使用希望状況）"""
import os, re, json, time, urllib.request, urllib.parse, http.cookiejar
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36", "Accept-Language": "ja"}
os.makedirs("probe", exist_ok=True)
cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
B = "https://www.kouwan2.metro.tokyo.jp"
def req(u, data=None, h=None):
    hh = dict(UA); hh.update(h or {})
    if data is not None: hh["Content-Type"] = "application/x-www-form-urlencoded"
    try:
        with op.open(urllib.request.Request(u, data=data, headers=hh), timeout=40) as r:
            return r.status, r.read().decode("cp932", "replace"), r.geturl()
    except Exception as e:
        return f"{e}", "", u
idx = []
st, h, _ = req(B + "/app/keisen"); open("probe/keisen.html", "w").write(h)
forms = re.findall(r'<form[^>]*action="([^"]+)"[^>]*>(.*?)</form>', h, flags=re.S)
# 地図の area と a タグからラベルを推定
labels = re.findall(r'<a[^>]*href="JavaScript:document\.forms\[(\d+)\]\.submit\(\);"[^>]*>(.*?)</a>', h, flags=re.S)
lab = {int(i): re.sub(r"<[^>]+>|\s+", "", t) for i, t in labels}
idx.append("labels " + json.dumps(lab, ensure_ascii=False))
for i, (act, body) in enumerate(forms):
    fields = dict(re.findall(r'name="([^"]+)"\s+value="([^"]*)"', body))
    idx.append(f"form{i} {act} {fields} {lab.get(i,'')}")
    if "keisen_search" not in act: continue
    st, r, fu = req(urllib.parse.urljoin(B + "/app/", act), urllib.parse.urlencode(fields).encode(), {"Referer": B + "/app/keisen"})
    open(f"probe/search_{i}_{fields.get('FuKbn','')}.html", "w").write(r); idx.append(f"   -> {st} {len(r)} {fu}")
    time.sleep(1.5)
open("probe/_index.txt", "w").write("\n".join(idx)); print("\n".join(idx))

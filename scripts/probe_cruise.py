"""一時的な調査用：東京港港湾情報システム（係船施設使用希望状況）"""
import os, re, json, time, urllib.request, http.cookiejar
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36", "Accept-Language": "ja"}
os.makedirs("probe", exist_ok=True)
cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
def req(u, data=None, h=None):
    hh = dict(UA); hh.update(h or {})
    try:
        with op.open(urllib.request.Request(u, data=data, headers=hh), timeout=40) as r:
            return r.status, r.read().decode("utf-8", "replace"), r.geturl()
    except Exception as e:
        b = ""
        try: b = e.read().decode("utf-8", "replace")[:3000]
        except Exception: pass
        return f"{e}", b, u
idx = []
for u in ["https://www.kouwan2.metro.tokyo.jp/", "https://www.kouwan2.metro.tokyo.jp/app/keisen"]:
    st, h, fu = req(u); fn = "probe/" + re.sub(r"[^A-Za-z0-9]+", "_", u)[:100] + ".html"
    open(fn, "w").write(h); idx.append(f"{st}\t{len(h)}\t{u} -> {fu}")
    for a in sorted(set(re.findall(r'(?:href|src|action)="([^"]+)"', h)))[:80]: idx.append("   link " + a)
    for s in re.findall(r'<script[^>]*src="([^"]+)"', h)[:10]:
        su = s if s.startswith("http") else "https://www.kouwan2.metro.tokyo.jp" + (s if s.startswith("/") else "/app/" + s)
        st2, h2, _ = req(su); open("probe/js_" + re.sub(r"[^A-Za-z0-9]+", "_", s)[-80:], "w").write(h2); idx.append(f"   js {st2} {len(h2)} {su}")
    time.sleep(1)
open("probe/_index.txt", "w").write("\n".join(idx)); print("\n".join(idx))

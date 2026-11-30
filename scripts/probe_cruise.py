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
import datetime as dt
T=dt.date.today(); E=T+dt.timedelta(days=45)
req(B + "/app/keisen")
for fk, name in [("H","晴海"),("A","青海"),("D","竹芝"),("C","日の出"),("S","品川"),("all","全て")]:
    req(B + "/app/keisen_search", urllib.parse.urlencode({"FuKbn": fk, "KeiCd": "1"}).encode(), {"Referer": B + "/app/keisen"})
    body = {"Sty": T.year, "Stm": T.month, "Std": T.day, "Ety": E.year, "Etm": E.month, "Etd": E.day, "FuKbn": fk, "KeiCd": "1"}
    st, r, fu = req(B + "/app/keisen_result", urllib.parse.urlencode(body).encode(), {"Referer": B + "/app/keisen_search"})
    open(f"probe/result_{fk}.html", "w").write(r); idx.append(f"{name} {fk} -> {st} {len(r)} {fu}")
    time.sleep(1.5)
open("probe/_index.txt", "w").write("\n".join(idx)); print("\n".join(idx))

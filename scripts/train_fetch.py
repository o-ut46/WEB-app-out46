#!/usr/bin/env python3
"""関東の電車の運行情報（遅延・運転見合わせなど）を Yahoo!路線情報（情報提供：レスキューナウ）から取り出し、
アプリ用の小さなJSON（data/train.json）にまとめる。

- 一覧：https://transit.yahoo.co.jp/diainfo/area/4 の「現在運行情報のある路線」
- 詳細：各路線のページの運行状況と「（M月D日 H時M分掲載）」の時刻
"""
import json, os, re, sys, time, urllib.request, datetime as dt, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "train.json")
BASE = "https://transit.yahoo.co.jp"
AREA = BASE + "/diainfo/area/4"
JST = dt.timezone(dt.timedelta(hours=9))

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (kaitaku-map; personal use; hourly)", "Accept-Language": "ja"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")

def text(s):
    s = re.sub(r"<br\s*/?>", "\n", s or "")
    s = re.sub(r"<[^>]+>", "", s)
    return html.unescape(s).strip()

def main():
    now = dt.datetime.now(JST)
    page = get(AREA)
    m = re.search(r"(\d+)月(\d+)日\s*(\d+)時(\d+)分更新", text(page))
    src_upd = f"{now.year}-{int(m[1]):02d}-{int(m[2]):02d}T{int(m[3]):02d}:{int(m[4]):02d}" if m else ""
    # 会社名：見出し（h3）の下の表にある路線
    company = {}; cur = ""
    for t in re.finditer(r'<h3[^>]*>(.*?)</h3>|href="(?:https://transit\.yahoo\.co\.jp)?/diainfo/(\d+/\d+)"', page, re.S):
        if t.group(1) is not None: cur = text(t.group(1))
        elif cur and t.group(2) not in company: company[t.group(2)] = cur
    a = page.find("mdStatusTroubleLine")
    if a < 0: a = page.find("のある路線")
    if a < 0:
        mm = re.search(r"現在.{0,80}?運行情報.{0,80}?のある路線", page, re.S); a = mm.start() if mm else -1
    items = []
    if a >= 0:
        sec = page[a: page.find("</table>", a)]
        for row in re.findall(r"<tr[^>]*>(.*?)</tr>", sec, re.S):
            lk = re.search(r'href="(?:https://transit\.yahoo\.co\.jp)?/diainfo/(\d+/\d+)"[^>]*>(.*?)</a>', row, re.S)
            if not lk: continue
            tds = [text(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
            items.append({"id": lk[1], "line": text(lk[2]), "status": tds[1] if len(tds) > 1 else "", "short": tds[2] if len(tds) > 2 else "",
                          "company": company.get(lk[1], ""), "url": f"{BASE}/diainfo/{lk[1]}"})
    for it in items:
        try:
            d = get(it["url"]); time.sleep(0.5)
        except Exception as e:
            print("detail failed", it["url"], e, file=sys.stderr); continue
        dts = re.search(r"<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", d, re.S)
        if dts:
            st = text(dts[1]); body = text(dts[2])
            if st: it["status"] = st
            if body: it["text"] = body
        p = re.search(r"（(\d+)月(\d+)日\s*(\d+)時(\d+)分掲載）", it.get("text", "") or d)
        if p:
            y = now.year - (1 if int(p[1]) > now.month else 0)
            it["posted"] = f"{y}-{int(p[1]):02d}-{int(p[2]):02d}T{int(p[3]):02d}:{int(p[4]):02d}"
    items.sort(key=lambda x: x.get("posted", ""), reverse=True)
    out = {"updated": now.strftime("%Y-%m-%dT%H:%M"), "src_upd": src_upd,
           "source": "Yahoo!路線情報 運行情報（関東）／情報提供：レスキューナウ", "items": items}
    if a < 0:
        i=page.find("五日市"); print("section not found; page format changed?", len(page), page[max(0,i-3000):i+200] if i>=0 else page[:3000], file=sys.stderr); sys.exit(1)
    with open(OUT, "w", encoding="utf-8") as f: json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("items", len(items), [ (i["line"], i["status"], i.get("posted")) for i in items ])

if __name__ == "__main__":
    main()

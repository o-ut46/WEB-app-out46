"""一時的な調査用：クルーズ関係サイトのHTMLを保存する（結果はArtifactとして取り出す）"""
import os, re, time, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1", "Accept-Language": "ja"}
SEEDS = [
 "https://www.kouwan.metro.tokyo.lg.jp/kanko/cruise/nyukou/2026", "https://www.kouwan.metro.tokyo.lg.jp/kanko/cruise/nyukou/2027",
 "https://www.kouwan.metro.tokyo.lg.jp/kanko/cruise/nyukou",
 "https://www.symphony-cruise.co.jp/", "https://www.vingtetun.co.jp/", "https://nihonbashi-cruise.jp/",
 "https://www.harumiya.co.jp/", "https://www.funasei.com/", "https://www.amitatsu.jp/", "https://www.funayado-mikawaya.com/",
 "https://www.yakatabune-tsurishin.com/", "https://www.yakatabune-kumiai.jp/", "https://www.anniversary-cruise.com/",
 "https://cruise-frontier.com/", "https://www.suijobus.co.jp/", "https://www.tokyo-park.or.jp/water/waterbus/",
 "https://www.tptc.co.jp/terminal/", "https://www.tokaikisen.co.jp/", "https://www.urbanlaunch.net/", "https://cctokyo.co.jp/",
]
KW = re.compile(r"calendar|schedule|カレンダー|スケジュール|運航|運休|乗合|nori|event|イベント|nyukou|入港|plan|course|cruise", re.I)
os.makedirs("probe", exist_ok=True)
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except Exception as e:
        return str(e), ""
idx = []
for s in SEEDS:
    st, h = get(s); fn = re.sub(r"[^A-Za-z0-9]+", "_", s)[:120] + ".html"
    open(os.path.join("probe", fn), "w").write(h); idx.append(f"{st}\t{len(h)}\t{s}")
    host = urllib.parse.urlparse(s).netloc
    links = []
    for href, txt in re.findall(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', h, flags=re.S | re.I):
        u = urllib.parse.urljoin(s, href); t = re.sub(r"<[^>]+>|\s+", " ", txt).strip()
        if urllib.parse.urlparse(u).netloc == host and (KW.search(u) or KW.search(t)) and u not in links and u != s: links.append(u)
    for u in links[:8]:
        time.sleep(1)
        st2, h2 = get(u); fn2 = re.sub(r"[^A-Za-z0-9]+", "_", u)[:140] + ".html"
        open(os.path.join("probe", fn2), "w").write(h2); idx.append(f"  {st2}\t{len(h2)}\t{u}")
    time.sleep(1)
open("probe/_index.txt", "w").write("\n".join(idx))
print("\n".join(idx))

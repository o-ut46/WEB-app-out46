# 一時的：候補サイトの乗合・運航スケジュールページを探して中身を保存する
import sys, os, re, json, time
sys.path.insert(0, "scripts")
from tokyo_events import get, lines, lines_l
SITES = """komatuya.net ishikawamaru.com hiraimaru.com funayado-miuraya.co.jp f-fujimi.co.jp team-yoshinoya.com
yakatabuneuchida.com nishinoyacruising.com amisada.com yakata-bune.com senjyu-irifune.jp amitake.com amikou.co.jp amishin.com
amisei.com amitei.jp ebiyamaru.com o-edo.net yakatabune.com funatabi.jp tatukin.com takeuchi-ship.com tanakaya.net
yakatabune-komagata.com yakata-turisho.com nakakin.com nawasada.com nawayasu.com 6230.jp yakatabune.ne.jp
reservedcruise.com zeal.ne.jp water-taxi.tokyo funaasobi-mizuha.jp""".split()
KW = re.compile(r"乗合|のりあい|ノリアイ|カレンダー|スケジュール|運航|出船|空き|空席|イベント|noriai|calendar|schedule", re.I)
os.makedirs("probe", exist_ok=True); res = {}
for d in SITES:
    out = {}
    for host in ("https://www." + d + "/", "https://" + d + "/"):
        if d.startswith(("6230", "water", "o-edo")) is False and host.startswith("https://" + d) and out: break
        s = get(host, tries=1)
        if s: out["top"] = host; break
    if not out: res[d] = {"err": "no top"}; continue
    out["robots"] = get(out["top"] + "robots.txt", tries=1)[:600]
    L, H = lines_l(s, out["top"])
    links = []
    for t, h in zip(L, H):
        if h and KW.search(t + " " + h) and d.split(".")[0] in h and h not in links: links.append(h)
    out["links"] = [(t, h) for t, h in zip(L, H) if h in links][:30]
    out["pages"] = {}
    for h in links[:6]:
        x = lines(get(h, tries=1)); out["pages"][h] = x[:400]; time.sleep(1)
    res[d] = out
    print(d, out["top"], len(links), flush=True)
json.dump(res, open("probe/only.json", "w"), ensure_ascii=False, indent=1)

#!/usr/bin/env python3
"""羽田空港の到着便（国内線・国際線）を羽田空港旅客ターミナル公式サイトのデータから取り出し、
アプリ用の小さなJSON（data/hnd.json）にまとめる。

- 便の情報：tokyo-haneda.com のフライト情報（各航空会社提供のデータ）
- 国内線の乗客数の目安：国土交通省「航空輸送統計年報」第3表（路線別・月別）の
  旅客数÷運航回数（同じ月・往復の平均）。data/hnd/route2025.xlsx から data/hnd-routes.json を作る
- 国際線の乗客数の目安：機種ごとの標準的な座席数 × 国際線の座席利用率（国土交通省 航空輸送統計速報）
"""
import json, os, re, sys, urllib.request, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "hnd.json")
ROUTES = os.path.join(ROOT, "data", "hnd-routes.json")
XLSX = os.path.join(ROOT, "data", "hnd", "route2025.xlsx")
SRC = {"D": "https://tokyo-haneda.com/app_resource/flight/data/dms/hdacfarv.json",
       "I": "https://tokyo-haneda.com/app_resource/flight/data/int/hdacfarv.json"}
JST = dt.timezone(dt.timedelta(hours=9))

# 統計の路線名 → 空港コード（羽田発着の路線）
ROUTE_CODE = {"新千歳": "CTS", "大阪": "ITM", "関西": "KIX", "福岡": "FUK", "沖縄（那覇）": "OKA", "稚内": "WKJ",
  "釧路": "KUH", "函館": "HKD", "旭川": "AKJ", "帯広": "OBO", "中標津": "SHB", "女満別": "MMB", "紋別": "MBE",
  "青森": "AOJ", "三沢": "MSJ", "秋田": "AXT", "大館": "ONJ", "山形": "GAJ", "庄内": "SYO", "八丈島": "HAC",
  "富山": "TOY", "金沢（小松）": "KMQ", "能登": "NTQ", "中部": "NGO", "南紀白浜": "SHM", "神戸": "UKB",
  "鳥取": "TTJ", "米子（美保）": "YGJ", "出雲": "IZO", "石見": "IWJ", "岡山": "OKJ", "広島": "HIJ",
  "岩国": "IWK", "山口宇部": "UBJ", "徳島": "TKS", "高松": "TAK", "松山": "MYJ", "高知": "KCZ",
  "北九州": "KKJ", "佐賀": "HSG", "長崎": "NGS", "熊本": "KMJ", "大分": "OIT", "宮崎": "KMI",
  "鹿児島": "KOJ", "奄美大島": "ASJ", "久米島": "UEO", "宮古島": "MMY", "下地島": "SHI", "石垣": "ISG"}

# 国際線：機種コード（IATA）→ 標準的な座席数の目安（会社や仕様で大きく変わるので「目安」）
def seats_for(ac):
    ac = (ac or "").upper()
    if not ac: return None
    T = {"388": 500, "380": 500, "74H": 360, "748": 360, "744": 380, "77W": 300, "77N": 300, "77I": 300, "773": 300,
         "772": 280, "777": 290, "779": 340, "359": 290, "351": 300, "350": 290, "333": 290, "332": 250, "339": 280,
         "330": 270, "788": 220, "789": 250, "78J": 290, "78X": 290, "763": 220, "76W": 220, "76E": 220, "767": 220,
         "321": 190, "32Q": 190, "32B": 190, "320": 170, "32N": 175, "32A": 170, "32E": 175, "319": 140,
         "738": 165, "73H": 165, "7M8": 170, "7M9": 180, "73G": 140, "739": 180, "E90": 95, "E95": 110, "E75": 80, "E70": 76}
    if ac in T: return T[ac]
    if ac.startswith("78"): return 240   # 787の各型
    if ac.startswith("77"): return 300
    if ac.startswith("35"): return 290
    if ac.startswith("33"): return 280
    if ac.startswith("32"): return 175
    if ac.startswith("73") or ac.startswith("7M"): return 165
    if ac.startswith("76"): return 220
    return None

INT_LF = 0.826   # 国際線の座席利用率（国交省 航空輸送統計速報 令和8年8月分 82.6%）
INT_LF_NOTE = "国交省 航空輸送統計速報（令和8年8月分）国際線の座席利用率82.6%"

def build_routes():
    """統計の表から、羽田の路線ごと・月ごとの『1便あたりの旅客数』を作る"""
    if os.path.exists(ROUTES) and (not os.path.exists(XLSX) or os.path.getmtime(ROUTES) >= os.path.getmtime(XLSX)):
        with open(ROUTES, encoding="utf-8") as f: return json.load(f)
    import openpyxl
    wb = openpyxl.load_workbook(XLSX, read_only=True)
    out = {}
    for sn in wb.sheetnames:
        cur = None; blk = 0
        for r in wb[sn].iter_rows(values_only=True):
            if r[0] is None and isinstance(r[3], str) and r[3].strip().endswith("線"):
                cur = r[3].strip(); blk = 0; continue
            if cur is None: continue
            if r[0] == "暦": blk = 1
            if blk == 0 and isinstance(r[0], int) and 1 <= r[0] <= 12 and isinstance(r[2], (int, float)) and r[2] and isinstance(r[5], (int, float)):
                m = re.match(r"東京（羽田）―(.+)線$", cur)
                if not m or m.group(1) not in ROUTE_CODE: continue
                code = ROUTE_CODE[m.group(1)]
                out.setdefault(code, {"name": m.group(1), "m": {}})["m"][str(r[0])] = round(r[5] / r[2])
    data = {"source": "国土交通省「航空輸送統計年報」令和7年（2025年）第3表 国内定期航空路線別、区間別、月別運航及び輸送実績（旅客数÷運航回数、往復の平均）",
            "routes": out}
    with open(ROUTES, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    return data

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (kaitaku-map; personal use)"})
    with urllib.request.urlopen(req, timeout=40) as r: return json.loads(r.read().decode("utf-8"))

def ts(s):
    """'2026/12/03 07:55:00' か '202612030755' を 'YYYY-MM-DDTHH:MM' に"""
    s = (s or "").strip()
    m = re.match(r"(\d{4})/(\d{2})/(\d{2}) (\d{2}):(\d{2})", s)
    if m: return f"{m[1]}-{m[2]}-{m[3]}T{m[4]}:{m[5]}"
    m = re.match(r"(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})$", s)
    if m: return f"{m[1]}-{m[2]}-{m[3]}T{m[4]}:{m[5]}"
    return None

def z2h(s):
    return (s or "").translate(str.maketrans("０１２３４５６７８９・", "0123456789・")).replace(" ", "").strip()

def main():
    routes = build_routes().get("routes", {})
    now = dt.datetime.now(JST)
    keep_from = (now - dt.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
    flights = []; upd = {}
    for kind, url in SRC.items():
        try: d = get(url)
        except Exception as e:
            print("fetch failed", kind, e, file=sys.stderr); continue
        upd[kind] = d.get("last_upd", "")
        seen = {}
        for f in d.get("flight_info", []):
            als = [[(a.get("ＡＬコード") or "").strip(), (a.get("便名") or "").lstrip("0") or "0", z2h(a.get("ＡＬ和名称"))] for a in f.get("航空会社", [])]
            sch = ts(f.get("定刻")); chg = ts(f.get("変更時刻"))
            if not sch: continue
            rem = (f.get("備考和名称") or "").strip()
            cancel = "欠航" in rem
            if kind == "D":
                eta = ts(f.get("ETA")); ata = ts(f.get("ATA"))
            else:
                at = (f.get("AT") or "").strip(); et = (f.get("ET") or "").strip()
                base = (chg or sch)[:10]
                ata = f"{base}T{at[:2]}:{at[2:]}" if re.match(r"^\d{4}$", at) else None
                eta = f"{base}T{et[:2]}:{et[2:]}" if re.match(r"^\d{4}$", et) else None
            arrived = bool(ata) or ("到着" in rem and "予定" not in rem) or "手荷物" in rem
            est = ata or chg or eta or sch
            if arrived and not cancel and est < keep_from: continue
            if cancel and sch < keep_from: continue
            spot = (f.get("スポット番号") or "").strip()
            key = (f.get("出発地空港コード"), sch, f.get("ターミナル区分"), spot or est)
            rec = {"k": kind, "al": als, "o": (f.get("出発地空港和名称") or "").strip(), "oc": (f.get("出発地空港コード") or "").strip(),
                   "v": (f.get("経由地空港和名称") or "").strip(), "s": sch, "e": est, "a": ata, "t": (f.get("ターミナル区分") or "").strip(),
                   "w": (f.get("ウイング区分") or "").strip(), "x": z2h(f.get("出口")), "b": z2h(f.get("バゲージベルト名称") or f.get("バゲージベルト番号")),
                   "sp": spot, "rm": rem, "r": (f.get("遅延理由") or "").strip(), "c": 1 if cancel else 0, "ar": 1 if arrived else 0}
            if kind == "I":
                rec["ac"] = (f.get("機種コード") or "").strip()
            if key in seen:   # 国内線の共同運航（同じ便が会社ごとに別の行で載る）をまとめる
                p = seen[key]
                for a in als:
                    if a[:2] not in [x[:2] for x in p["al"]]: p["al"].append(a)
                continue
            seen[key] = rec; flights.append(rec)
    # 乗客数の目安
    for r in flights:
        mon = str(int(r["s"][5:7]))
        if r["k"] == "D":
            rt = routes.get(r["oc"])
            if rt and rt["m"].get(mon):
                r["p"] = rt["m"][mon]; r["pb"] = "R"
        else:
            st = seats_for(r.get("ac"))
            if st:
                r["p"] = round(st * INT_LF); r["pb"] = "S"
    out = {"updated": now.strftime("%Y-%m-%dT%H:%M"), "src_upd": upd, "intLF": INT_LF_NOTE,
           "routeSrc": "国土交通省「航空輸送統計年報」令和7年 第3表（羽田発着の路線ごと・同じ月の1便あたり旅客数、往復平均）",
           "flights": sorted(flights, key=lambda r: r["e"])}
    if not flights:
        print("no flights; keep old file", file=sys.stderr); sys.exit(0)
    with open(OUT, "w", encoding="utf-8") as f: json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("flights", len(flights), "D", sum(r["k"] == "D" for r in flights), "I", sum(r["k"] == "I" for r in flights))

if __name__ == "__main__":
    main()

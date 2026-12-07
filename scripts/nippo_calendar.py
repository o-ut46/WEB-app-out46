"""O-UT 乗務日報リーダー用の祝日・天気データを作る。
- 祝日: 内閣府「国民の祝日」CSV（公式）
- 天気: 気象庁「過去の気象データ」東京(47662) 1時間ごとの値（降水量・気温・日照時間・天気）
出力: data/nippo-calendar.json（祝日と直近の天気）
      data/wx/YYYY.json と tokyo-events/nippo/wx-YYYY.js（年ごとの天気。過去にさかのぼって少しずつ集める）
"""
import json, os, re, sys, time, datetime as dt, urllib.request, html

OUT = "data/nippo-calendar.json"
START = dt.date(2025, 11, 1)          # nippo-calendar.json に入れる天気の始まり
OLDEST = dt.date(2016, 1, 1)          # 年ごとの天気はここまでさかのぼる
BACKFILL = int(os.environ.get("WX_BACKFILL", "150"))   # 1回の実行でさかのぼって取る日数
SNOWFIX = int(os.environ.get("WX_SNOWFIX", "400"))     # 1回の実行で雪の欄を取り直す日数（12〜3月）
WXDIR = "data/wx"
APPDIR = "tokyo-events/nippo"
JST = dt.timezone(dt.timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0 (o-ut46 nippo-calendar; GitHub Actions)"}

def get(url, enc="utf-8"):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode(enc, errors="replace")

def holidays():
    txt = get("https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv", "shift_jis")
    out = {}
    for line in txt.splitlines()[1:]:
        p = line.strip().split(",")
        if len(p) >= 2:
            m = re.match(r"(\d{4})/(\d{1,2})/(\d{1,2})", p[0])
            if m:
                out[f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}"] = p[1].strip()
    return out

def num(s):
    s = s.strip().replace(")", "").replace("]", "").replace(" ", "")
    if s in ("--",):
        return 0.0
    try:
        return float(s)
    except ValueError:
        return None

def strip(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()

def weather_day(d):
    url = ("https://www.data.jma.go.jp/stats/etrn/view/hourly_s1.php"
           f"?prec_no=44&block_no=47662&year={d.year}&month={d.month}&day={d.day}&view=")
    page = get(url)
    rows = []
    for tr in re.findall(r"<tr class=\"mtx\"[^>]*>(.*?)</tr>", page, re.S):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
        if len(tds) < 12:
            continue
        hour = strip(tds[0])
        if not hour.isdigit():
            continue
        alt = re.search(r'alt="([^"]*)"', tds[14]) if len(tds) > 14 else None
        # [降水量mm, 気温℃, 日照時間h, 天気, 降雪cm, 積雪cm]（降雪・積雪は気象庁の表の「雪」欄）
        rows.append([num(strip(tds[3])), num(strip(tds[4])), num(strip(tds[10])),
                     (alt.group(1) if alt else strip(tds[14]) if len(tds) > 14 else ""),
                     num(strip(tds[12])) if len(tds) > 13 else None, num(strip(tds[13])) if len(tds) > 13 else None])
    return rows

def main():
    data = {}
    if os.path.exists(OUT):
        try:
            data = json.load(open(OUT, encoding="utf-8"))
        except Exception:
            data = {}
    wx = data.get("wx", {})
    try:
        data["holidays"] = holidays()
    except Exception as e:
        print("holiday fetch failed:", e)
    today = dt.datetime.now(JST).date()
    d, n, first_logged = START, 0, False
    while d <= today:
        key = d.isoformat()
        recent = (today - d).days <= 3
        old = (wx.get(key) or [[0]*6])[0]
        if recent or key not in wx or len(wx.get(key) or []) < 24 or (len(old) < 6 and d.month in (12, 1, 2, 3)):
            try:
                rows = weather_day(d)
                if not first_logged:
                    print("sample", key, rows[:2], "rows", len(rows)); first_logged = True
                if rows:
                    wx[key] = rows
                n += 1
                time.sleep(1.0)
            except Exception as e:
                print("weather fetch failed", key, e)
        d += dt.timedelta(days=1)
    # ---- 年ごとの天気（過去分） ----
    os.makedirs(WXDIR, exist_ok=True)
    years = {}
    for fn in os.listdir(WXDIR):
        m = re.match(r"(\d{4})\.json$", fn)
        if m:
            try: years[int(m[1])] = json.load(open(os.path.join(WXDIR, fn), encoding="utf-8"))
            except Exception: years[int(m[1])] = {}
    for k, v in wx.items():                       # 直近の分も年ごとに入れる
        years.setdefault(int(k[:4]), {})[k] = v
    have = set(k for y in years.values() for k in y)
    todo = []
    d = START - dt.timedelta(days=1)
    while d >= OLDEST and len(todo) < BACKFILL:
        if d.isoformat() not in have: todo.append(d)
        d -= dt.timedelta(days=1)
    got = 0
    for d in todo:
        try:
            rows = weather_day(d)
            if rows:
                years.setdefault(d.year, {})[d.isoformat()] = rows; got += 1
            time.sleep(0.7)
        except Exception as e:
            print("backfill failed", d, e); time.sleep(3)
    # 雪の欄がない前の取り込み分（12〜3月だけ。東京で雪が降る時期）を取り直す
    snow_todo = sorted(k for y in years.values() for k, v in y.items()
                       if int(k[5:7]) in (12, 1, 2, 3) and v and len(v[0]) < 6 and k not in wx)
    snow_got = 0
    for k in snow_todo[:SNOWFIX]:
        d = dt.date.fromisoformat(k)
        try:
            rows = weather_day(d)
            if rows:
                years[d.year][k] = rows; snow_got += 1
            time.sleep(0.6)
        except Exception as e:
            print("snow refetch failed", k, e); time.sleep(3)
    print("snow refetch:", snow_got, "left:", max(0, len(snow_todo) - snow_got))
    for y, v in years.items():
        v = dict(sorted(v.items()))
        with open(os.path.join(WXDIR, f"{y}.json"), "w", encoding="utf-8") as f:
            json.dump(v, f, ensure_ascii=False, separators=(",", ":"))
        if os.path.isdir(APPDIR):
            with open(os.path.join(APPDIR, f"wx-{y}.js"), "w", encoding="utf-8") as f:
                f.write("/* 気象庁「過去の気象データ」東京 1時間ごとの値（降水量mm・気温℃・日照時間・天気・降雪cm・積雪cm） */\n"
                        f"(window.NIPPO_WX=window.NIPPO_WX||{{}})[{y}]=" + json.dumps(v, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print("backfill days:", got, "years:", sorted(years))
    data.update({"updated": dt.datetime.now(JST).isoformat(timespec="minutes"),
                 "station": "東京（気象庁）", "wx": dict(sorted(wx.items()))})
    os.makedirs("data", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print("fetched days:", n, "total days:", len(wx), "holidays:", len(data.get("holidays", {})))

if __name__ == "__main__":
    main()

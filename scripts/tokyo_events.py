"""東京都内のイベント・催し物・クルーズ情報を各公式サイト等から集めて data/tokyo-events.json に保存する。
各項目: d=開始日, e=終了日, t=タイトル, v=施設名, a=場所（区など）, s=開始時刻, x=終了時刻, c=分類, src=出典, u=URL
"""
import json, os, re, sys, time, html, datetime as dt, urllib.request

OUT = "data/tokyo-events.json"
JST = dt.timezone(dt.timedelta(hours=9))
TODAY = dt.datetime.now(JST).date()
KEEP_FROM = TODAY - dt.timedelta(days=7)
UA = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1",
      "Accept-Language": "ja"}
LOCAL = os.environ.get("EVENTS_LOCAL")  # テスト用：ローカルのHTMLを読む
log = lambda *a: print(*a, flush=True)

def get(u, tries=3):
    if LOCAL:
        p = os.path.join(LOCAL, LOCAL_MAP.get(u, "__none__"))
        return open(p, encoding="utf-8").read() if os.path.exists(p) else ""
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            log("  retry", u, e); time.sleep(3 + i * 3)
    return ""
LOCAL_MAP = {}

def lines(s):
    s = re.sub(r"<(script|style|noscript)\b.*?</\1>", "", s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = html.unescape(re.sub(r"<[^>]+>", "\n", s)).replace("\xa0", " ")
    return [re.sub(r"[ \t　]+", " ", l).strip() for l in s.split("\n") if l.strip()]

from urllib.parse import urljoin
def lines_l(s, base=""):
    """lines() と同じ行の並びに、その行が入っているリンク先（なければ空）を添えて返す"""
    s = re.sub(r"<(script|style|noscript)\b.*?</\1>", "", s, flags=re.S | re.I)
    def rep(m):
        h = html.unescape(m[1]).strip()
        if h.startswith(("javascript:", "#", "mailto:", "tel:")): h = ""
        elif h: h = urljoin(base, h)
        inner = re.sub(r"<br\s*/?>", "\n", m[2], flags=re.I)
        parts = [x for x in re.sub(r"<[^>]+>", "\n", inner).split("\n")]
        return "\n" + "\n".join(x + ("\x02" + h if h and x.strip() else "") for x in parts) + "\n"
    s = re.sub(r'<a\b[^>]*?href\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s>"\']+))[^>]*>(.*?)</a>',
               lambda m: rep([None, m[1] or m[2] or m[3] or "", m[4]]), s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = html.unescape(re.sub(r"<[^>]+>", "\n", s)).replace("\xa0", " ")
    L, H = [], []
    for l in s.split("\n"):
        t, _, h = l.partition("\x02")
        t = re.sub(r"[ \t　]+", " ", t).strip()
        if t: L.append(t); H.append(h.strip())
    return L, H
def site_ok(u, own=""):
    """一覧ページ自身や、ただのトップ・チケット案内ではない、そのイベントのページらしいか"""
    if not u or not u.startswith("http"): return False
    if own and u.rstrip("/") == own.rstrip("/"): return False
    return True

def hhmm(h, m="00"): return f"{int(h):02d}:{int(m):02d}"
def iso(y, m, d): return dt.date(int(y), int(m), int(d)).isoformat()
def year_for(m, base=TODAY):
    # 月だけ分かるとき、今日から見て近い年を選ぶ
    y = base.year
    if int(m) < base.month - 6: y += 1
    elif int(m) > base.month + 6: y -= 1
    return y
def months_ahead(n):
    y, m = TODAY.year, TODAY.month
    out = []
    for i in range(n):
        mm = m + i; yy = y + (mm - 1) // 12; mm = (mm - 1) % 12 + 1
        out.append((yy, mm))
    # 過去1週間が前月にかかるとき前月も
    if KEEP_FROM.month != TODAY.month: out.insert(0, (KEEP_FROM.year, KEEP_FROM.month))
    return out

def ev(d, t, v, a="", s="", x="", c="", src="", u="", e=None):
    return {"d": d, "e": e or d, "t": t.strip(), "v": v, "a": a, "s": s, "x": x, "c": c, "src": src, "u": u}

# ---------- 東京ビッグサイト ----------
def bigsight():
    out = []
    for p in range(1, 12):
        L, H = lines_l(get(f"https://www.bigsight.jp/visitor/event/search.php?page={p}"), "https://www.bigsight.jp/visitor/event/")
        if not L: break
        n0 = len(out)
        for i, l in enumerate(L):
            if l != "開催期間" or i + 1 >= len(L): continue
            m = re.findall(r"(\d{4})年(\d{1,2})月(\d{1,2})日", L[i + 1])
            if not m: continue
            d0 = iso(*m[0]); d1 = iso(*m[-1])
            # タイトル：「入場区分」より前の、説明文の前の行
            j = i
            while j > 0 and L[j] != "入場区分": j -= 1
            k = j - 1
            if k >= 0 and L[k] != "新規タブで開きます": k -= 1  # 説明文を飛ばす
            if k >= 0 and L[k] == "新規タブで開きます": k -= 1
            title = L[k] if k >= 0 else ""
            hall = ""
            for q in range(j, i):
                if L[q] == "利用施設": hall = L[q + 1]
            s = x = ""
            for q in range(i, min(i + 6, len(L))):
                if L[q] == "開催時間" and q + 1 < len(L):
                    mt = re.search(r"(\d{1,2}):(\d{2})\s*[-－~〜～]\s*(\d{1,2}):(\d{2})", L[q + 1])
                    if mt: s, x = hhmm(*mt.groups()[:2]), hhmm(*mt.groups()[2:])
            out.append(ev(d0, title, "東京ビッグサイト" + (f"（{hall}）" if hall else ""), "江東区有明", s, x, "展示会", "東京ビッグサイト",
                          "https://www.bigsight.jp/visitor/event/", e=d1))
            w = next((H[q] for q in range(max(0, k - 1), j) if site_ok(H[q], "https://www.bigsight.jp/visitor/event/") and "/visitor/event/search" not in H[q]), "")
            if w: out[-1]["w"] = w
        if len(out) == n0: break
        if not LOCAL: time.sleep(1.5)
    return out

# ---------- 東京ドーム／後楽園ホール ----------
def dome_like(path, venue, area, src):
    out = []
    for y, m in months_ahead(6):
        L, H = lines_l(get(f"https://www.tokyo-dome.co.jp/{path}?date={y}-{m:02d}"), f"https://www.tokyo-dome.co.jp/{path}")
        cur = None
        for i, l in enumerate(L):
            md = re.fullmatch(r"(\d{1,2})月(\d{1,2})日（.）", l)
            if md:
                cur = iso(year_for(md[1], dt.date(y, m, 1)) if False else (y if int(md[1]) >= m or m - int(md[1]) < 6 else y + 1), md[1], md[2]); continue
            mt = re.search(r"(開演|開始|試合開始)\s*[①]?(\d{1,2}):(\d{2})", l)
            if cur and mt and i >= 1:
                title = L[i - 1]
                cat = L[i - 2] if i >= 2 else ""
                if re.fullmatch(r"\d{1,2}月\d{1,2}日（.）", title): continue
                op = re.search(r"開場\s*(\d{1,2}):(\d{2})", l)
                out.append(ev(cur, title, venue, area, hhmm(mt[2], mt[3]), "", cat if len(cat) <= 8 else "", src,
                              f"https://www.tokyo-dome.co.jp/{path}"))
                if op: out[-1]["o"] = hhmm(*op.groups())
                w = next((H[q] for q in (i - 1, i, i + 1, i + 2) if q < len(H) and site_ok(H[q], f"https://www.tokyo-dome.co.jp/{path}")), "")
                if w: out[-1]["w"] = w
        if not LOCAL: time.sleep(1.5)
    # 同じ日・同じタイトルの重複を除く
    seen, res = set(), []
    for e in out:
        k = (e["d"], e["t"])
        if k not in seen: seen.add(k); res.append(e)
    return res

# ---------- 有明アリーナ ----------
def ariake():
    out = []
    for slug in ["", "next/", "two/", "three/"]:
        L, H = lines_l(get(f"https://ariake-arena.tokyo/event/{slug}"), f"https://ariake-arena.tokyo/event/{slug}")
        for i, l in enumerate(L):
            if l != "公演時間": continue
            nx = next((q for q in range(i + 1, len(L)) if L[q] == "公演時間"), len(L))
            w = next((H[q + 1] for q in range(i + 1, min(nx, len(L) - 1)) if L[q] == "公式サイト" and site_ok(H[q + 1])), "") or next((H[q] for q in (i - 2, i - 1) if site_ok(H[q], "https://ariake-arena.tokyo/event/")), "")
            title = L[i - 1]; artist = L[i - 2] if i >= 2 else ""
            name = title if artist in title or re.match(r"\d", artist) else f"{artist}　{title}"
            for q in range(i + 1, min(i + 8, len(L))):
                mt = re.match(r"(\d{1,2})\.(\d{1,2})\s*\w*\s*(?:開場\s*(\d{1,2}):(\d{2}))?\s*/?\s*開演\s*(\d{1,2}):(\d{2})", L[q])
                if not mt: 
                    if L[q] in ("料金", "公式サイト"): break
                    continue
                mo, da = int(mt[1]), int(mt[2])
                e = ev(iso(year_for(mo), mo, da), name, "有明アリーナ", "江東区有明", hhmm(mt[5], mt[6]), "", "", "有明アリーナ",
                       "https://ariake-arena.tokyo/event/")
                if mt[3]: e["o"] = hhmm(mt[3], mt[4])
                if w: e["w"] = w
                out.append(e)
        if not LOCAL: time.sleep(1.5)
    return out

# ---------- 東京ガーデンシアター ----------
def garden():
    out = []
    for y, m in months_ahead(5):
        L, H = lines_l(get(f"https://www.shopping-sumitomo-rd.com/tokyo_garden_theater/schedule/?date={y}-{m:02d}"), "https://www.shopping-sumitomo-rd.com/tokyo_garden_theater/schedule/")
        try: st = L.index("すべて") + 1
        except ValueError: continue
        i = st
        while i < len(L) - 3:
            if re.fullmatch(r"\d{1,2}", L[i]) and re.fullmatch(r"\d{2}", L[i + 1]) and re.fullmatch(r"[A-Z][a-z]{2}\.", L[i + 2]):
                d0 = (int(L[i]), int(L[i + 1])); i += 3; d1 = d0
                if i < len(L) - 2 and re.fullmatch(r"\d{1,2}", L[i]) and re.fullmatch(r"\d{2}", L[i + 1]) and re.fullmatch(r"[A-Z][a-z]{2}\.", L[i + 2]):
                    d1 = (int(L[i]), int(L[i + 1])); i += 3
                cat = L[i] if i < len(L) else ""
                artist = L[i + 1] if i + 1 < len(L) else ""
                title = L[i + 2] if i + 2 < len(L) else ""
                if re.fullmatch(r"\d{1,2}|\d{4}", title) or title in ("東京ガーデンシアター",): title = artist; artist = ""
                name = title if not artist or artist in title else f"{title}（{artist}）"
                if len(name) > 90: name = title
                y0 = year_for(d0[0], dt.date(y, m, 15)); y1 = year_for(d1[0], dt.date(y, m, 15))
                out.append(ev(iso(y0, *d0), name, "東京ガーデンシアター", "江東区有明", "", "", cat, "東京ガーデンシアター",
                              "https://www.shopping-sumitomo-rd.com/tokyo_garden_theater/schedule/", e=iso(y1, *d1)))
                w = next((H[q] for q in range(i, min(i + 3, len(H))) if site_ok(H[q], "https://www.shopping-sumitomo-rd.com/tokyo_garden_theater/schedule/")), "")
                if w: out[-1]["w"] = w
                i += 3
            elif L[i] in ("東京ガーデンシアター",) and i > st + 5:
                break
            else:
                i += 1
        if not LOCAL: time.sleep(1.5)
    seen, res = set(), []
    for e in out:
        k = (e["d"], e["t"])
        if k not in seen: seen.add(k); res.append(e)
    return res

# ---------- 東京国際フォーラム ----------
def forum():
    out = []
    for y, m in months_ahead(4):
        L, H = lines_l(get(f"https://www.t-i-forum.co.jp/visitors/event/?year={y}&month={m}"), "https://www.t-i-forum.co.jp/visitors/event/")
        cur = None
        for i, l in enumerate(L):
            md = re.fullmatch(r"(\d{4})年(\d{2})月(\d{2})日（.）", l)
            if md: cur = iso(*md.groups()); continue
            if cur and l in ("一般", "一般&関係者") and i + 1 < len(L):
                t = L[i + 1]
                if i + 2 < len(L) and not re.fullmatch(r"(一般|関係者|一般&関係者|\d{4}年.*)", L[i + 2]) and len(L[i + 2]) < 40 and L[i + 2].startswith(("～", "〜", "【", "(", "（")):
                    t += " " + L[i + 2]
                out.append(ev(cur, t, "東京国際フォーラム", "千代田区丸の内", "", "", "", "東京国際フォーラム",
                              "https://www.t-i-forum.co.jp/visitors/event/"))
                if site_ok(H[i + 1], "https://www.t-i-forum.co.jp/visitors/event/"): out[-1]["w"] = H[i + 1]
            if l in ("ページトップへ", "このページのトップへ"): cur = None
        if not LOCAL: time.sleep(1.5)
    # 連続する日をまとめる
    by, wo = {}, {}
    for e in out:
        by.setdefault(e["t"], []).append(e["d"])
        if e.get("w"): wo[e["t"]] = e["w"]
    res = []
    for t, ds in by.items():
        ds = sorted(set(ds)); start = prev = ds[0]
        for d in ds[1:] + [None]:
            if d and dt.date.fromisoformat(d) - dt.date.fromisoformat(prev) == dt.timedelta(days=1): prev = d; continue
            res.append(ev(start, t, "東京国際フォーラム", "千代田区丸の内", "", "", "", "東京国際フォーラム", "https://www.t-i-forum.co.jp/visitors/event/", e=prev))
            if wo.get(t): res[-1]["w"] = wo[t]
            if d: start = prev = d
    return res

# ---------- ウォーカープラス（東京都） ----------
def walker(cache):
    found = {}
    days = [TODAY + dt.timedelta(days=k) for k in range(0, 15)]
    for di, day in enumerate(days):
        pages = 5 if di == 0 else 2
        for p in range(1, pages + 1):
            u = f"https://www.walkerplus.com/event_list/{day:%m%d}/ar0313/" + (f"{p}.html" if p > 1 else "")
            s = get(u, tries=2)
            if not s: break
            for blk in re.findall(r'<li class="m-mainlist__item">(.*?)</li>\s*(?=<li class="m-mainlist__item">|</ul>)', s, re.S):
                m = re.search(r'href="/event/(ar0313e\d+)/">([^<]+)</a>', blk)
                per = re.search(r'm-mainlist-item-event__period">(.*?)</span>\s*</p>', blk, re.S)
                if not m or not per: continue
                pt = re.sub(r"<[^>]+>", " ", per.group(1))
                ds = re.findall(r"(?:(\d{4})年)?(\d{1,2})月(\d{1,2})日", pt)
                if not ds: continue
                y0 = int(ds[0][0] or TODAY.year)
                d0 = iso(y0, ds[0][1], ds[0][2])
                y1 = int(ds[-1][0] or y0)
                if int(ds[-1][1]) < int(ds[0][1]) and not ds[-1][0]: y1 = y0 + 1
                d1 = iso(y1, ds[-1][1], ds[-1][2])
                wards = re.findall(r'm-mainlist-item-event__maplink"[^>]*>([^<]+)</a>', blk)
                place = re.search(r'm-mainlist-item-event__place">(?:<a[^>]*>)?([^<]+)', blk)
                tags = re.findall(r'm-mainlist-item-event__tagslink"[^>]*>([^<]+)</a>', blk)
                found[m[1]] = ev(d0, html.unescape(m[2]), html.unescape(place[1].strip()) if place else "",
                                 "".join(w for w in wards if w != "東京都"), "", "", tags[0] if tags else "", "ウォーカープラス",
                                 f"https://www.walkerplus.com/event/{m[1]}/", e=d1)
            if not LOCAL: time.sleep(1.2)
    # 時間は詳細ページから（キャッシュして同じイベントは読み直さない）
    n = 0
    for k, e in found.items():
        c = cache.get(k)
        if (c is None or ("w2:" + k) not in cache) and n < 150:
            L, H = lines_l(get(e["u"] + "data.html", tries=2), e["u"] + "data.html"); n += 1   # 詳細データ：開催時間と公式サイト
            c = ""
            for i, l in enumerate(L):
                if l == "開催時間" and i + 1 < len(L): c = L[i + 1][:120]; break
            w = ""
            for i, l in enumerate(L):
                if l in ("URL", "公式サイト", "ホームページ", "公式HP", "関連URL", "WEBサイト", "Webサイト"):
                    w = next((H[q] for q in range(i, min(i + 3, len(H))) if site_ok(H[q]) and "walkerplus.com" not in H[q]), "")
                    if w: break
            if L: cache[k] = c; cache["w2:" + k] = w
            if not LOCAL: time.sleep(1.0)
        if c:
            mt = re.search(r"(\d{1,2})[:：](\d{2})\s*[〜～~\-－]\s*(\d{1,2})[:：](\d{2})", c)
            if mt: e["s"], e["x"] = hhmm(mt[1], mt[2]), hhmm(mt[3], mt[4])
            else:
                m1 = re.search(r"(\d{1,2})[:：](\d{2})", c)
                if m1: e["s"] = hhmm(*m1.groups())
            e["h"] = c
        if cache.get("w2:" + k): e["w"] = cache["w2:" + k]
    return list(found.values())

# ---------- 東京港の客船（クルーズ）入出港 ----------
def cruise(cache):
    out = []
    arts = []
    for p in range(1, 5):
        u = "https://www.tptc.co.jp/terminal/guide/news" + (f"?cmdarticlesearch=1&posted_sort=d&absolutepage={p}" if p > 1 else "")
        s = get(u)
        if p == 1 and not s: s = get("https://www.tptc.co.jp/terminal/")
        arts += re.findall(r'href="((?:https://www\.tptc\.co\.jp)?/terminal/guide/news/detail/\d+)"[^>]*>\s*([^<]*入出?港[^<]*)', s)
        if not LOCAL: time.sleep(1.2)
    seen = set()
    for h, title in arts:
        u = h if h.startswith("http") else "https://www.tptc.co.jp" + h
        if u in seen: continue
        seen.add(u)
        c = cache.get(u)
        if c is None:
            L = lines(get(u)); c = {}
            for i, l in enumerate(L):
                if l in ("入出港場所", "客船名", "入港予定日時", "出港予定日時") and i + 1 < len(L):
                    c[l] = " ".join(L[i + 1:i + 4]) if "日時" in l else L[i + 1]
            if c: cache[u] = c
            if not LOCAL: time.sleep(1.0)
        if not c.get("入港予定日時"): continue
        a = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日.*?(\d{1,2})\s*時\s*(\d{2})\s*分", c.get("入港予定日時", ""))
        b = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日.*?(\d{1,2})\s*時\s*(\d{2})\s*分", c.get("出港予定日時", ""))
        if not a: continue
        term = c.get("入出港場所", "")
        out.append(ev(iso(*a.groups()[:3]), f"客船入出港：{c.get('客船名','')}", term or "東京港客船ターミナル",
                      "江東区青海" if "国際" in term else ("中央区晴海" if "晴海" in term else ""), hhmm(a[4], a[5]),
                      hhmm(b[4], b[5]) if b else "", "クルーズ", "東京港客船ターミナル（東京港埠頭）", u,
                      e=iso(*b.groups()[:3]) if b else None))
    return out


# ---------- 客船の入港予定（東京都港湾局「東京港客船入港予定」Power BI 公開レポート） ----------
PBI_KEY = "2dbe2395-035d-4768-9248-9942b106efb0"
PBI_API = "https://wabi-japan-east-b-primary-api.analysis.windows.net"
PBI_VIEW = "https://app.powerbi.com/view?r=eyJrIjoiMmRiZTIzOTUtMDM1ZC00NzY4LTkyNDgtOTk0MmIxMDZlZmIwIiwidCI6ImQwMzAyZmNjLTNlODEtNDljMy04MjM1LWQzMTFhMzY4NGNmYyJ9"
PORT_PAGE = "https://www.kouwan.metro.tokyo.lg.jp/kanko/cruise/nyukou"

def http(u, data=None, headers=None, enc="utf-8", tries=3):
    import gzip
    h = dict(UA); h.update(headers or {})
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h), timeout=60) as r:
                b = r.read()
                if b[:2] == b"\x1f\x8b": b = gzip.decompress(b)
                return b.decode(enc, "replace")
        except Exception as e:
            log("  retry", u, e); time.sleep(3 + i * 3)
    return ""

def dsr_rows(resp):
    """Power BI の圧縮された結果（DSR）を行のリストに戻す"""
    d = resp["results"][0]["result"]["data"]["dsr"]
    ds = d["DS"][0]; dicts = ds.get("ValueDicts", {})
    out, schema, prev = [], None, []
    for row in ds["PH"][0].get("DM0", []):
        if "S" in row: schema = row["S"]
        n = len(schema); C = row.get("C"); R = row.get("R", 0); N = row.get("Ø", 0)
        if C is None:  # {"G0": 値} の形
            vals = [row.get(sc["N"]) for sc in schema]
        else:
            vals, ci = [], 0
            for i in range(n):
                if R >> i & 1: v = prev[i] if i < len(prev) else None
                elif N >> i & 1: v = None
                else: v = C[ci]; ci += 1
                vals.append(v)
        for i, sc in enumerate(schema):
            if "DN" in sc and isinstance(vals[i], int) and not (R >> i & 1 if C is not None else 0):
                vals[i] = dicts.get(sc["DN"], [])[vals[i]]
        prev = vals; out.append(vals)
    return out

def _pbi_date(v):
    if v is None: return ""
    if isinstance(v, (int, float)): return dt.datetime.fromtimestamp(v / 1000, dt.timezone.utc).date().isoformat()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(v)); return m and m.group(0) or ""
def _pbi_time(v):
    if v is None: return ""
    if isinstance(v, (int, float)): x = int(v // 1000) % 86400; return f"{x // 3600:02d}:{x // 60 % 60:02d}"
    m = re.search(r"T(\d{2}):(\d{2})", str(v)) or re.search(r"(\d{1,2}):(\d{2})", str(v))
    return hhmm(m[1], m[2]) if m else ""

def port_calls():
    H = {"X-PowerBI-ResourceKey": PBI_KEY, "Accept": "application/json", "Accept-Encoding": "gzip"}
    m = json.loads(http(f"{PBI_API}/public/reports/{PBI_KEY}/modelsAndExploration?preferReadOnlySession=true", headers=H) or "{}")
    model = m["models"][0]; rid = m["exploration"]["report"]["objectId"]
    col = lambda src, prop: {"Column": {"Expression": {"SourceRef": {"Source": src}}, "Property": prop}}
    cols = [("t", "到着日"), ("t", "到着時刻"), ("t", "出発日"), ("t", "出発時刻"), ("t", "港名"), ("t", "港名_島名"), ("t", "前港"), ("t", "次港"), ("t", "備考１"), ("s", "客船名_日本語")]
    since = (TODAY - dt.timedelta(days=7)).isoformat()
    q = {"Version": 2, "From": [{"Name": "t", "Entity": "T03_入港スケジュール", "Type": 0}, {"Name": "s", "Entity": "T02_船マスタ", "Type": 0}],
         "Select": [dict(col(a, b), Name=f"{a}.{b}") for a, b in cols],
         "Where": [{"Condition": {"Comparison": {"ComparisonKind": 2, "Left": col("t", "到着日"), "Right": {"Literal": {"Value": f"datetime'{since}T00:00:00'"}}}}},
                   {"Condition": {"In": {"Expressions": [col("t", "港名_島名")], "Values": [[{"Literal": {"Value": "'東京国際'"}}], [{"Literal": {"Value": "'晴海'"}}]]}}}]}
    body = {"version": "1.0.0", "queries": [{"Query": {"Commands": [{"SemanticQueryDataShapeCommand": {"Query": q,
             "Binding": {"Primary": {"Groupings": [{"Projections": list(range(len(cols)))}]}, "DataReduction": {"DataVolume": 3, "Primary": {"Window": {"Count": 3000}}}, "Version": 1}}}]},
             "QueryId": "", "ApplicationContext": {"DatasetId": model.get("dbName"), "Sources": [{"ReportId": rid}]}}], "cancelQueries": [], "modelId": model["id"]}
    r = json.loads(http(f"{PBI_API}/public/reports/querydata?synchronous=true", json.dumps(body).encode(), dict(H, **{"Content-Type": "application/json;charset=UTF-8"})))
    out = []
    for v in dsr_rows(r):
        d1, t1, d2, t2, term, area, prev, nxt, note, name = v
        d1, d2 = _pbi_date(d1), _pbi_date(d2) or _pbi_date(d1)
        if not d1 or not name: continue
        term = term or ("晴海客船ターミナル" if area == "晴海" else "東京国際クルーズターミナル")
        prev, nxt = [x if x and x != "未定" else "" for x in (prev, nxt)]
        route = f"（{prev or '?'}→{nxt or '?'}）" if (prev or nxt) else ""
        out.append(ev(d1, f"客船寄港：{name}{route}" + (f"【{note}】" if note else ""), term,
                      "中央区晴海" if "晴海" in term else "江東区青海", _pbi_time(t1), _pbi_time(t2), "クルーズ",
                      "東京都港湾局（東京港客船入港予定）", PORT_PAGE, e=d2))
    return out

# ---------- 東京港港湾情報システム（東京都港湾局）の係船施設使用希望状況：日の出（レストラン船）・竹芝（島しょ航路の客船） ----------
KEISEN = "https://www.kouwan2.metro.tokyo.jp/app/"
def keisen():
    import http.cookiejar, urllib.parse
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def req(u, data=None):
        h = dict(UA); h["Referer"] = KEISEN + "keisen"
        if data is not None: h["Content-Type"] = "application/x-www-form-urlencoded"
        for i in range(3):
            try:
                with op.open(urllib.request.Request(u, data=urllib.parse.urlencode(data).encode() if data else None, headers=h), timeout=50) as r:
                    return r.read().decode("cp932", "replace")
            except Exception as e:
                log("  retry", u, e); time.sleep(3 + i * 3)
        return ""
    req(KEISEN + "keisen")
    end = TODAY + dt.timedelta(days=60)
    rows = []
    for fk in ("C", "D"):   # C=日の出, D=竹芝
        req(KEISEN + "keisen_search", {"FuKbn": fk, "KeiCd": "1"})
        s = req(KEISEN + "keisen_result", {"Sty": TODAY.year, "Stm": TODAY.month, "Std": TODAY.day, "Ety": end.year, "Etm": end.month, "Etd": end.day, "FuKbn": fk, "KeiCd": "1"})
        for tr in re.findall(r"<tr.*?</tr>", s, flags=re.S):
            c = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip() for x in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, flags=re.S)]
            if len(c) >= 11 and c[0] != "ふ頭": rows.append(c)
        time.sleep(1.5)
    return keisen_events(rows)

def _kdt(s):
    m = re.match(r"(\d{1,2})/(\d{1,2})\s+(\d{1,2}):(\d{2})", s or "")
    if not m: return None
    y = TODAY.year + (1 if int(m[1]) < TODAY.month - 6 else 0)
    return dt.datetime(y, int(m[1]), int(m[2]), int(m[3]), int(m[4]))

def keisen_events(rows):
    out = []
    by = {}
    for c in rows:
        pier, berth, a, b, name, kind, gt, flag, agent, prev, nxt = c[:11]
        if "客" not in kind: continue
        A, B = _kdt(a), _kdt(b)
        if not A: continue
        try: gt = float(gt.replace(",", ""))
        except ValueError: gt = 0
        by.setdefault((pier, name), []).append((A, B, prev, nxt, gt, agent))
    for (pier, name), L in by.items():
        L.sort()
        if pier == "日の出" and "シンフォニー" in name:
            # 着岸している間の記録から、クルーズ（離岸→次の着岸）を作る
            for (A, B, *_), (A2, *_r) in zip(L, L[1:]):
                if B and A2 and dt.timedelta(minutes=20) <= A2 - B <= dt.timedelta(hours=5):
                    out.append(ev(B.date().isoformat(), f"東京湾レストランクルーズ：{name}", "日の出ふ頭（シンフォニー乗り場）", "港区海岸",
                                  B.strftime("%H:%M"), A2.strftime("%H:%M"), "クルーズ", "東京都港湾局（東京港港湾情報システム）", KEISEN + "keisen"))
        elif pier == "竹芝":
            for A, B, prev, nxt, gt, agent in L:
                if gt < 1000: continue   # ジェットフォイルなど小型の高速船は省く
                out.append(ev(A.date().isoformat(), f"島しょ航路の客船 着岸：{name}" + (f"（{prev}から）" if prev else ""), "竹芝客船ターミナル", "港区海岸",
                              A.strftime("%H:%M"), B.strftime("%H:%M") if B else "", "クルーズ", "東京都港湾局（東京港港湾情報システム）", KEISEN + "keisen",
                              e=B.date().isoformat() if B else None))
    return out

# ---------- 乗合屋形船（各船宿の公式サイトの乗合スケジュール） ----------
def _add(t, mins):
    h, m = map(int, t.split(":")); x = h * 60 + m + mins
    return f"{x // 60 % 24:02d}:{x % 60:02d}"
def _mins(s):
    m = re.search(r"(\d+)時間(?:(\d+)分)?", s or ""); n = re.findall(r"(\d+)分", s or "")
    return int(m[1]) * 60 + int(m[2] or 0) if m else (int(n[-1]) if n else 0)

def tsurishin():
    out = []
    for k in range(3):
        y, mo = TODAY.year, TODAY.month + k
        y += (mo - 1) // 12; mo = (mo - 1) % 12 + 1
        u = f"https://www.yakatabune-tsurishin.com/schedule/index/{y}{mo:02d}"
        L = lines(get(u)); seen = set()
        for i, l in enumerate(L):
            m = re.match(r"^(\d{1,2})月(\d{1,2})日\((.)\)$", l)
            if not m or i + 3 >= len(L): continue
            t = L[i + 1]
            if not re.match(r"^\d{1,2}:\d{2}$", t): continue
            st = L[i + 3] if L[i + 2] in ("募集", "満席", "なし") else L[i + 2]
            if "取りやめ" in st or "予定なし" in st or int(m[1]) != mo: continue
            st = "満席" if "満席" in st else "出航決定・空席あり" if "空席" in st else "募集中"
            dur = 150
            for j in range(i, min(i + 12, len(L))):
                if L[j] == "所要時間" and j + 1 < len(L): dur = _mins(L[j + 1]) or dur; break
            yy = y + 1 if (mo == 12 and int(m[1]) == 1) else (y - 1 if (mo == 1 and int(m[1]) == 12) else y)
            d = iso(yy, m[1], m[2]); key = (d, t)
            if key in seen: continue
            seen.add(key)
            out.append(ev(d, f"乗合屋形船：船宿釣新（{st}）", "船宿釣新 乗船場（蔵前）", "台東区蔵前",
                          hhmm(*t.split(":")), _add(t, dur), "クルーズ", "船宿釣新（公式サイト）", "https://www.yakatabune-tsurishin.com/schedule.html"))
        if not LOCAL: time.sleep(1.2)
    return out

def funasei():
    out = []
    L = lines(get("https://www.funasei.com/cal/"))
    y = mo = None; day = None
    for i, l in enumerate(L):
        m = re.match(r"^(\d{4})年(\d{1,2})月$", l)
        if m and i + 1 < len(L) and "横スクロール" in L[i + 1]:
            y, mo, day = int(m[1]), int(m[2]), None; continue
        if y is None: continue
        if re.match(r"^\d{1,2}$", l): day = int(l); continue
        m = re.match(r"^\[(夜|昼)\]\s*(\d{1,2}):(\d{2})$", l)
        if m and day and i + 1 < len(L):
            st = L[i + 1]
            if st not in ("予定", "決定", "満席"): continue
            t = hhmm(m[2], m[3])
            out.append(ev(iso(y, mo, day), f"乗合屋形船：船清（{ {'予定': '募集中', '決定': '出船決定', '満席': '満席'}[st] }）", "船清 乗船場（北品川）", "品川区北品川",
                          t, _add(t, 165), "クルーズ", "屋形船 船清（公式サイト）", "https://www.funasei.com/cal/"))
    return out

# 船宿が自社サイトに埋め込んで公開している Googleカレンダー（乗合船スケジュール）の iCal 配信
def gcal_ics(cid):
    from urllib.parse import quote
    s = get("https://calendar.google.com/calendar/ical/" + quote(cid) + "/public/basic.ics")
    s = s.replace("\r\n", "\n").replace("\n ", "")
    out = []
    for b in re.findall(r"BEGIN:VEVENT\n(.*?)END:VEVENT", s, flags=re.S):
        if "\nRRULE:" in "\n" + b: continue   # 繰り返し予定（「毎週募集中」等）は使わない
        m = re.search(r"^DTSTART(?:;VALUE=DATE)?:(\d{8})\s*$", b, flags=re.M)
        su = re.search(r"^SUMMARY:(.*)$", b, flags=re.M)
        if m and su: out.append((iso(m[1][:4], m[1][4:6], m[1][6:]), nk(su[1].replace("\\,", ","))))
    return out

def amisei():
    out = []; seen = set()
    for d, su in gcal_ics("calendar@amisei.com"):
        m = re.match(r"^(\d{1,2}):(\d{2})\s*(.*)$", su)
        if not m or d < KEEP_FROM.isoformat(): continue
        st = m[3]
        if "満席" in st: st = "満席"
        elif "決定" in st: st = "出船決定・空席あり"
        elif "応募待ち" in st: st = "募集中"
        else: continue
        t = hhmm(m[1], m[2])
        if (d, t) in seen: continue
        seen.add((d, t))
        out.append(ev(d, f"乗合屋形船：船宿あみ清（{st}）", "浅草屋形船 船宿あみ清（雷門）", "台東区雷門", t, "",
                      "クルーズ", "船宿あみ清（公式サイトの乗合船スケジュール）", "https://amisei.com/schedule/"))
    return out

def nakakin():
    # 「出船決定日」カレンダーのみ使う（「募集中」は毎日の繰り返し予定、「満員御礼」は時刻がないため）
    out = []; seen = set()
    for d, su in gcal_ics("3j1ap0il9cguulme6b17mgmu8c@group.calendar.google.com"):
        m = re.match(r"^出船決定日?\s*(\d{1,2}):(\d{2})", su)
        if not m or d < KEEP_FROM.isoformat(): continue
        t = hhmm(m[1], m[2])
        if (d, t) in seen: continue
        seen.add((d, t))
        out.append(ev(d, "乗合屋形船：船宿中金（出船決定）", "船宿 中金（東品川）", "品川区東品川", t, _add(t, 150),
                      "クルーズ", "船宿中金（公式サイトの乗合船運航カレンダー）", "https://nakakin.com/passenger/"))
    return out

# イープラスの会場ページ（屋形船の船宿が会場の、チケット制のコラボ・イベントクルーズ）
EPLUS_BOATS = [("1400290", "船清（北品川乗船）", "品川区北品川", 70)]   # 刀剣乱舞ONLINE×屋形船など（1便約70分）
def eplus_venue_boats():
    out = []
    for vid, venue, area, dur in EPLUS_BOATS:
        days = {}
        for p in range(1, 9):
            u = f"https://eplus.jp/sf/venue/{vid}/events" + (f"/p{p}" if p > 1 else "")
            s = ""
            for k in range(3):   # 「混雑のお知らせ」のページが返ったときは待って読み直す
                s = get(u, tries=4)
                if LOCAL or "混雑のお知らせ" not in s: break
                time.sleep(15 + k * 15)
            if "混雑のお知らせ" in s: s = ""
            L = lines(s); n0 = sum(len(v["t"]) for v in days.values())
            for i in range(len(L) - 4):
                if not re.fullmatch(r"(20\d\d)/", L[i]): continue
                md = re.fullmatch(r"(\d{1,2})/(\d{1,2})\(.+?\)", L[i + 1])
                if not md: continue
                k = i + 2
                if L[k] in ("先着", "抽選", "受付前", "受付中"): k += 1
                title = L[k]; tl = L[k + 1] if k + 1 < len(L) else ""
                a = re.search(r"出航\s*[：:]\s*(\d{1,2}):(\d{2})", tl)
                if not a or "中止" in title: continue
                title = re.sub(r"\s*【[前後]期】\s*$", "", title)
                d = iso(L[i][:4], md[1], md[2])
                if d < KEEP_FROM.isoformat(): continue
                v = days.setdefault((d, title), {"t": set()}); v["t"].add(hhmm(a[1], a[2]))
            if sum(len(v["t"]) for v in days.values()) == n0: break
            if not LOCAL: time.sleep(6)   # 続けて読むと 503 が返りやすい
        for (d, title), v in sorted(days.items()):
            ts = sorted(v["t"])
            nb = f"・1日{len(ts)}便 " + "・".join(ts) + "発" if len(ts) > 1 else ""
            out.append(ev(d, f"{title}（{venue.split('（')[0]}{nb}）", f"屋形船 {venue}", area, ts[0], _add(ts[-1], dur),
                          "クルーズ", "イープラス（屋形船のイベントクルーズ）", f"https://eplus.jp/sf/venue/{vid}/events"))
    return out

def yakata():
    r = []
    for fn in (tsurishin, funasei, amisei, nakakin, eplus_venue_boats):
        try: x = fn(); log("  ", fn.__name__, len(x)); r += x
        except Exception as e: log("  ", fn.__name__, "FAILED", e)
    return r

# ---------- イベントクルーズ（東京水辺ライン・東京クルーズ（水上バス）の公式サイト） ----------
def _dates_in(s, y0, m0):
    out = []; y, m = y0, m0
    for a in re.finditer(r"(?:(\d{4})[年/])?(?:(\d{1,2})[月/])?(\d{1,2})日?\s*[（(]", s):
        if a[1]: y = int(a[1])
        if a[2]: m = int(a[2])
        try: out.append(iso(y, m, a[3]))
        except ValueError: pass
    return out

def waterbus():
    out = []; base = "https://www.tokyo-park.or.jp"
    links = []
    for k in range(2):   # 一覧が読めない・リンクがないときは少し待って読み直す（12/8〜12/12に0件が続いたため）
        s = get(base + "/water/waterbus/event/")
        links = list(dict.fromkeys(re.findall(r'href="(?:https://www\.tokyo-park\.or\.jp)?(/water/waterbus/event/waterbus_event_\d+\.html)"', s)))
        if links or LOCAL: break
        log("   waterbus: 一覧にリンクなし。読み直す"); time.sleep(20)
    for h in links[:12]:
        u = base + h; L = lines(get(u))
        if not L: continue
        title = next((l for l in L if "クルーズ" in l and ("【" in l or "～" in l)), "") or next((l for l in L if "クルーズ" in l), "")
        if "募集中" not in L[:200] and "募集中" not in " ".join(L): pass
        def after(k):
            for i, l in enumerate(L):
                if l == k and i + 1 < len(L): return L[i + 1]
            return ""
        ds = _dates_in(after("運航日") or after("開催日"), TODAY.year, TODAY.month)
        times = []
        for l in L:
            m = re.search(r"(\d{1,2}):(\d{2})\s*[～〜~-]\s*(\d{1,2}):(\d{2})", l)
            if m and "便" in l: times.append((hhmm(m[1], m[2]), hhmm(m[3], m[4])))
        if not times:   # 「当日スケジュール」形式（14:30 の次の行が「○○乗船」）。ツアーの終わりは別の場所のことがあるので、出発時刻だけ使う
            for i in range(len(L) - 1):
                m = re.match(r"^(\d{1,2}):(\d{2})$", L[i])
                if m and "乗船" in L[i + 1] and "受付" not in L[i + 1]: times.append((hhmm(m[1], m[2]), "")); break
        place = after("のりば") or after("乗船場") or after("集合場所")
        nb = f"・1日{len(times)}便" if len(times) > 1 else ""
        for d in ds:
            if any(o["d"] == d and o["u"] == u for o in out): continue
            out.append(ev(d, f"{title}（東京水辺ライン{nb}）", place or "東京水辺ライン", wardof(place), times[0][0] if times else "", times[-1][1] if times else "",
                          "クルーズ", "東京水辺ライン（東京都公園協会）", u))
        if not LOCAL: time.sleep(1)
    return out

def suijobus():
    out = []; base = "https://www.suijobus.co.jp"
    s = get(base + "/event_cru/")
    links = list(dict.fromkeys(u for u in re.findall(r'href="(https://www\.suijobus\.co\.jp/event_cru/[^"#?]+/)"', s)))
    for u in links[:10]:
        raw = get(u); L = lines(raw)
        if not L: continue
        st0 = next((i for i, l in enumerate(L) if "イベント詳細" in l), 0)
        def after(k):
            for i in range(st0, len(L) - 1):
                if L[i] == k: return L[i + 1]
            return ""
        m = re.search(r"<title>(.*?)</title>", raw, flags=re.S)
        title = re.split(r"\s*[|｜]\s*", html.unescape(m[1]).strip())[0] if m else ""
        if not title or "TOKYO CRUISE" in title:
            title = next((l for l in L if l.startswith("【") or ("クルーズ" in l and 6 < len(l) < 60 and l not in ("イベントクルーズ", "チャータークルーズ", "パーティークルーズ"))), "イベントクルーズ")
        ds = _dates_in(after("運航日"), TODAY.year, TODAY.month)
        tl = after("出航時間"); tm = re.findall(r"(\d{1,2})[:：](\d{2})", tl)
        place = after("乗船場")
        s0 = hhmm(*tm[0]) if tm else ""
        du = after("所要時間"); dur = _mins(du.split("～")[-1] if "～" in du else du)
        for d in ds:
            if d < KEEP_FROM.isoformat() or any(o["d"] == d and o["u"] == u for o in out): continue
            out.append(ev(d, f"{title}（東京クルーズ）", f"{place}発" if place else "東京クルーズ", wardof(place), s0, _add(s0, dur) if s0 and dur else "",
                          "クルーズ", "東京クルーズ（水上バス）", u))
        if not LOCAL: time.sleep(1)
    return out

def wardof(p):
    p = p or ""
    for k, w in [("浅草", "台東区浅草"), ("両国", "墨田区両国"), ("日の出", "港区海岸"), ("お台場", "港区台場"), ("豊洲", "江東区豊洲"), ("竹芝", "港区海岸"),
                 ("越中島", "江東区越中島"), ("明石町", "中央区明石町"), ("浜離宮", "中央区浜離宮庭園"), ("葛西", "江戸川区臨海町"), ("墨田区", "墨田区"), ("台東区", "台東区"), ("江東区", "江東区")]:
        if k in p: return w
    return ""

def boats():
    r = []
    for fn in (waterbus, suijobus):
        try: x = fn(); log("  ", fn.__name__, len(x)); r += x
        except Exception as e: log("  ", fn.__name__, "FAILED", e)
    return r


# ---------- Zepp（羽田・ダイバーシティ・新宿） ----------
def zepp():
    out = []
    for slug, name, area in [("haneda", "Zepp Haneda", "大田区羽田空港"), ("divercity", "Zepp DiverCity", "江東区青海"), ("shinjuku", "Zepp Shinjuku", "新宿区歌舞伎町")]:
        for y, m in months_ahead(4):
            L, H = lines_l(get(f"https://www.zepp.co.jp/hall/{slug}/schedule/?_y={y}&_m={m}"), f"https://www.zepp.co.jp/hall/{slug}/schedule/")
            for i in range(len(L) - 8):
                if not (re.fullmatch(r"20\d\d", L[i]) and re.fullmatch(r"\d{1,2}\.\d{1,2}", L[i + 1]) and re.fullmatch(r"[A-Z]{3}", L[i + 2])): continue
                try: j = L.index("[OPEN]", i)
                except ValueError: continue
                if j - i > 8: continue
                body = L[i + 3:j]
                title = body[-1] if body else ""
                artist = body[0] if len(body) > 1 else ""
                name_ = title if not artist or artist in title else f"{title}（{artist}）"
                mo, da = L[i + 1].split(".")
                op = L[j + 1] if re.fullmatch(r"\d{1,2}:\d{2}", L[j + 1]) else ""
                st = ""
                if j + 3 < len(L) and L[j + 2] == "[START]" and re.fullmatch(r"\d{1,2}:\d{2}", L[j + 3]): st = L[j + 3]
                e = ev(iso(L[i], mo, da), name_, name, area, hhmm(*st.split(":")) if st else "", "", "ライブ", name,
                       f"https://www.zepp.co.jp/hall/{slug}/schedule/")
                if op: e["o"] = hhmm(*op.split(":"))
                w = next((H[q] for q in range(i + 3, j) if site_ok(H[q], f"https://www.zepp.co.jp/hall/{slug}/schedule/")), "")
                if w: e["w"] = w
                out.append(e)
            if not LOCAL: time.sleep(1.2)
    seen, res = set(), []
    for e in out:
        k = (e["d"], e["t"], e["v"])
        if k not in seen: seen.add(k); res.append(e)
    return res

# ---------- 日本武道館（公式の行事予定）・京王アリーナTOKYO（旧 武蔵野の森総合スポーツプラザ、公式のイベントスケジュール） ----------
def budokan():
    """日本武道館の行事予定：今日から先の催しが日付順に何ページかに並ぶ（12/21 (月) 一般 一般 名前 開場：17:30 / 開会・開演：18:30 主催）"""
    out, y, pm = [], TODAY.year, TODAY.month
    for p in range(1, 13):
        L = lines(get("https://www.nipponbudokan.or.jp/event/" + (f"page/{p}/" if p > 1 else "")))
        n0 = len(out); i = 0
        while i < len(L) - 3:
            m = re.fullmatch(r"(\d{1,2})/(\d{1,2})", L[i])
            if not (m and re.fullmatch(r"\((.)\)", L[i + 1])): i += 1; continue
            mo, da = int(m[1]), int(m[2])
            if mo < pm - 6: y += 1
            pm = mo
            k = i + 2
            while k < len(L) and L[k] in ("一般", "武道", "書道"): k += 1
            if k >= len(L): break
            title = L[k]; j = k + 1; times = []
            while j < len(L) and not re.fullmatch(r"\d{1,2}/\d{1,2}", L[j]) and j < k + 12:
                times.append(L[j]); j += 1
            blk = " ".join(times)
            ops = re.findall(r"開場\s*[：:]\s*(\d{1,2}):(\d{2})", blk); sts = re.findall(r"開演\s*[：:]\s*(\d{1,2}):(\d{2})", blk)
            e = ev(iso(y, mo, da), title, "日本武道館", "千代田区北の丸公園", hhmm(*sts[0]) if sts else "", "", "武道" if re.search(r"剣道|柔道|空手|弓道|合気道|なぎなた|銃剣道|少林寺|武道", title) else "ライブ" if "開演" in blk else "イベント",
                   "日本武道館", "https://www.nipponbudokan.or.jp/event/")
            if ops: e["o"] = hhmm(*ops[0])
            if len(sts) > 1: e["h"] = "・".join(f"開場{hhmm(*o)} 開演{hhmm(*t)}" for o, t in zip(ops, sts))
            if not re.fullmatch(r"(ソーゴー東京|キョードー東京|ディスクガレージ|H\.I\.P\.|.*主催.*)", title): out.append(e)
            i = j
        if len(out) == n0: break
        if not LOCAL: time.sleep(1.2)
    seen, res = set(), []
    for e in out:
        k = (e["d"], e["t"])
        if k not in seen: seen.add(k); res.append(e)
    return res
def keio_arena():
    """京王アリーナTOKYO（調布市）：月ごとのイベントスケジュール。メインアリーナの催しだけ（教室・サブアリーナは入れない）"""
    out = []
    for y, m in months_ahead(4):
        L = lines(get(f"https://keio-arena.tokyo/schedule/{y}/{m:02d}/"))
        i = 0
        while i < len(L) - 2:
            m1 = re.fullmatch(r"(\d{1,2})\.(\d{1,2})(?:\s*[月火水木金土日])?", L[i])
            if not m1: i += 1; continue
            k = i + 1
            if k < len(L) and re.fullmatch(r"[月火水木金土日]", L[k]): k += 1
            j = k; blk = []
            while j < len(L) and not re.fullmatch(r"\d{1,2}\.\d{1,2}(?:\s*[月火水木金土日])?", L[j]) and L[j] != "詳細はこちら": blk.append(L[j]); j += 1
            i = j + 1
            if "メインアリーナ" not in blk: continue
            cut = next((q for q, x in enumerate(blk) if x in ("コンサート", "イベント", "スポーツ", "🏃 スポーツ体験", "展示会") or x == "メインアリーナ"), len(blk))
            title = re.sub(r"\s*💡\s*$", "", " ".join(blk[:cut])).strip()
            if not title or re.search(r"教室|スクール|体験", title): continue
            tx = " ".join(blk).translate(str.maketrans("：　", ": "))
            o = re.search(r"開場\s*(\d{1,2}):(\d{2})", tx); st = re.search(r"(?:開演|開始|試合開始)\s*(\d{1,2}):(\d{2})", tx)
            cat = "スポーツ" if re.search(r"選手権|大会|リーグ|カップ|杯|vs|VS|バスケ|バレー|バドミントン|卓球|体操", title) else "ライブ" if "コンサート" in blk else "イベント"
            e = ev(iso(y, m1[1], m1[2]), title, "京王アリーナTOKYO（武蔵野の森総合スポーツプラザ）", "調布市西町", hhmm(*st.groups()) if st else "", "", cat,
                   "京王アリーナTOKYO", f"https://keio-arena.tokyo/schedule/{y}/{m:02d}/")
            if o: e["o"] = hhmm(*o.groups())
            out.append(e)
        if not LOCAL: time.sleep(1.2)
    seen, res = set(), []
    for e in out:
        k = (e["d"], e["t"])
        if k not in seen: seen.add(k); res.append(e)
    return res

# ---------- ブルーノート東京（南青山）・ブルーノート・プレイス（恵比寿） ----------
def _ampm(t):
    m = re.match(r"\s*(\d{1,2}):(\d{2})\s*([ap]m)?", t or "", re.I)
    if not m: return ""
    h = int(m[1]) % 12 + (12 if (m[3] or "").lower() == "pm" else 0) if m[3] else int(m[1])
    return hhmm(h, m[2])
def _plus(t, mins):
    if not t: return ""
    h, m = map(int, t.split(":")); v = h * 60 + m + mins
    return hhmm(v // 60 % 24, v % 60)
def bluenote(base="https://reserve.bluenote.co.jp", venue="ブルーノート東京", area="港区南青山", src="ブルーノート東京"):
    """ブルーノート東京（同じ予約の仕組みのコットンクラブも）：予約サイトの月の一覧から公演を集め、公演ごとの情報（日付・各回の開場と開演）を読む"""
    ids = []
    for y, m in months_ahead(4):
        for mm in re.findall(r"/reserve/schedule/exec/(\d+)", get(f"{base}/reserve/schedule/move/{y}{m:02d}")):
            if mm not in ids: ids.append(mm)
        if not LOCAL: time.sleep(1)
    out = []
    for i in ids:
        try: js = json.loads(get(f"{base}/reserve/schedule/read_event_info/{i}", tries=2) or "{}")
        except Exception: continue
        b = js.get("basic_info") or {}; tt = b.get("titles") or {}
        en = " ".join(x for x in [tt.get("en_prefix"), tt.get("en_title")] if x and not x.startswith("★")).strip()
        jp = " ".join(x for x in [tt.get("jp_prefix"), tt.get("jp_title")] if x and not x.startswith("★")).strip()
        title = en if not jp or jp == en else (f"{en}（{jp}）" if en else jp)
        if not title: continue
        u = (js.get("links") or {}).get("detail_page_url") or f"{base}/reserve/schedule/exec/{i}"
        for d in js.get("schedule_list") or []:
            day = d.get("date_iso") or ""
            if not re.fullmatch(r"\d{4}-\d\d-\d\d", day): continue
            st = d.get("stages") or []
            ops = [_ampm(x.get("open_time")) for x in st]; sts = [_ampm(x.get("start_time")) for x in st]
            sts_ok = [x for x in sts if x]
            e = ev(day, title, venue, area, sts_ok[0] if sts_ok else "", _plus(sts_ok[-1], 80) if sts_ok else "", "ライブ", src, u)
            if ops and ops[0]: e["o"] = ops[0]
            e["h"] = "・".join(f"{x.get('label') or ''} 開場{o} 開演{t}".strip() for x, o, t in zip(st, ops, sts) if t)
            if b.get("music_charge_label"): e["h"] += ("　" if e["h"] else "") + b["music_charge_label"]
            out.append(e)
        if not LOCAL: time.sleep(0.8)
    return out
def cottonclub(): return bluenote("https://reserve.cottonclubjapan.co.jp", "コットンクラブ（丸の内）", "千代田区丸の内", "コットンクラブ")
def triphony():
    """すみだトリフォニーホール（錦糸町）：月ごとの公演一覧（/concert/202701list.html）。大ホールの公演だけ"""
    out = []
    for y, m in months_ahead(4):
        L = lines(get(f"https://www.triphony.com/concert/{y}{m:02d}list.html"))
        for i in range(len(L) - 4):
            if L[i] != "大ホール" or not re.fullmatch(r"\d{1,2}", L[i + 1]) or not re.fullmatch(r"（.+?）", L[i + 2]): continue
            if not re.fullmatch(r"\d{1,2}:\d{2}", L[i + 3]): continue
            title = L[i + 4]
            if title in ("時間", "休館日"): continue
            if i + 5 < len(L) and L[i + 5] not in ("時間", "出演", "曲目") and len(L[i + 5]) < 60: title += " " + L[i + 5]
            blk = " ".join(L[i + 4:i + 12])
            o = re.search(r"(\d{1,2}):(\d{2})開場", blk)
            e = ev(iso(y, m, L[i + 1]), title, "すみだトリフォニーホール", "墨田区錦糸", hhmm(*L[i + 3].split(":")), "", "コンサート", "すみだトリフォニーホール",
                   f"https://www.triphony.com/concert/{y}{m:02d}list.html")
            if o: e["o"] = hhmm(o[1], o[2])
            out.append(e)
        if not LOCAL: time.sleep(1.2)
    seen, res = set(), []
    for e in out:
        k = (e["d"], e["s"], e["t"])
        if k not in seen: seen.add(k); res.append(e)
    return res
def oi_keiba():
    """大井競馬（TCK）の開催日：地方競馬全国協会（keiba.go.jp）の月別開催日程の「大井」の行。☆＝ナイター、●＝通常（昼）、Ｄ＝ダート交流重賞の日"""
    out = []
    for y, m in months_ahead(3):
        s = get(f"https://www.keiba.go.jp/KeibaWeb/MonthlyConveneInfo/MonthlyConveneInfoTop?k_year={y}&k_month={m}")
        i = s.find("<td>大井</td>")
        if i < 0: continue
        row = s[i:s.find("</tr>", i)]
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.S)[1:]
        for n, c in enumerate(cells):
            v = re.sub(r"<[^>]+>|\s", "", c)
            if v not in ("☆", "●", "Ｄ"): continue
            try: d = iso(y, m, n + 1)
            except ValueError: continue
            kind = {"☆": "ナイター", "●": "昼の開催", "Ｄ": "ダート交流重賞の日"}[v]
            e = ev(d, f"大井競馬（{kind}）", "大井競馬場（TCK）", "品川区勝島", "", "", "スポーツ", "地方競馬全国協会（開催日程）",
                   f"https://www.keiba.go.jp/KeibaWeb/MonthlyConveneInfo/MonthlyConveneInfoTop?k_year={y}&k_month={m}")
            e["h"] = "東京シティ競馬（TCK）。☆はナイター（夜の開催）" if v == "☆" else "東京シティ競馬（TCK）"
            out.append(e)
        if not LOCAL: time.sleep(1.2)
    return out
def takarazuka():
    """東京宝塚劇場（日比谷）：宝塚歌劇の公式の公演一覧（active_schedule.json）から東京の公演を選び、公演ごとの日程ページで日ごとの開演時刻を読む"""
    try: js = json.loads(get("https://kageki.hankyu.co.jp/revue/active_schedule.json") or "{}")
    except Exception: return []
    out = []
    for x in js.get("data") or []:
        if x.get("theater") != "東京宝塚劇場" or not x.get("scheduleUrl"): continue
        title = "宝塚歌劇 " + (x.get("troupe") or "") + "公演 " + "・".join(re.sub(r"<[^>]+>", "", t.get("main") or "") for t in x.get("title") or [] if t.get("main"))
        L = lines(get(x["scheduleUrl"]))
        y0 = int((x.get("startDate") or "2000")[:4]); pm = int((x.get("startDate") or "2000-01")[5:7])
        i = 0
        while i < len(L) - 2:
            m = re.fullmatch(r"(\d{1,2})/(\d{1,2})", L[i])
            if not (m and re.fullmatch(r"[月火水木金土日]", L[i + 1])): i += 1; continue
            mo = int(m[1])
            if mo < pm: y0 += 1
            pm = mo
            j = i + 2; blk = []
            while j < len(L) and not re.fullmatch(r"\d{1,2}/\d{1,2}", L[j]): blk.append(L[j]); j += 1
            i = j
            b = " ".join(blk)
            if "休演日" in b: continue
            ts = [hhmm(*t) for t in re.findall(r"(\d{1,2}):(\d{2})", b)]
            e = ev(iso(y0, mo, m[2]), title, "東京宝塚劇場", "千代田区有楽町", ts[0] if ts else "", "", "舞台", "宝塚歌劇団（公式）", x.get("url") or x["scheduleUrl"])
            h = []
            if len(ts) > 1: h.append("開演 " + "・".join(ts))
            if "貸切" in b: h.append("貸切公演あり")
            if h: e["h"] = "　".join(h)
            out.append(e)
        if not LOCAL: time.sleep(1.2)
    return out
BOAT_TOKYO = {"03": ("ボートレース江戸川", "江戸川区東小松川"), "04": ("ボートレース平和島", "大田区平和島"), "05": ("ボートレース多摩川", "府中市是政")}
def boatrace():
    """東京都内のボートレース場（江戸川・平和島・多摩川）の開催日：BOAT RACE オフィシャル（boatrace.jp）の月間スケジュール"""
    out = []
    for y, m in months_ahead(3):
        s = get(f"https://www.boatrace.jp/owpc/pc/race/monthlyschedule?ym={y}{m:02d}")
        i = s.find("関東地区")
        if i < 0: continue
        tb = s[i:s.find("</table>", i)]
        hd = re.findall(r"<th[^>]*>(\d{1,2})<br>", tb)
        # 見出しの日付（前の月の終わり〜次の月の初め）を実際の日付に
        days, mm, yy = [], (m - 2) % 12 + 1, y - (1 if m == 1 else 0)
        prev = 99
        for d in hd:
            d = int(d)
            if d < prev and prev != 99: mm += 1; yy += mm > 12; mm = (mm - 1) % 12 + 1
            if prev == 99 and d < 15: mm, yy = m, y
            days.append((yy, mm, d)); prev = d
        for row in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, flags=re.S):
            j = re.search(r"jcd=(\d\d)", row)
            if not j or j[1] not in BOAT_TOKYO: continue
            venue, area = BOAT_TOKYO[j[1]]; col = 0
            for cs, cls, body in re.findall(r'<td(?:\s+colspan\s*=\s*"(\d+)")?(?:\s+class="([^"]*)")?[^>]*>(.*?)</td>', row, flags=re.S):
                n = int(cs or 1); title = html.unescape(re.sub(r"<[^>]+>", "", body)).replace("\xa0", "").strip()
                g = re.search(r"is-gradeColor(\w+)", cls or ""); grade = {"SG": "SG", "G1": "G1", "G2": "G2", "G3": "G3"}.get(g[1] if g else "", "")
                if title:
                    for k in range(col, min(col + n, len(days))):
                        yy, mo, da = days[k]
                        if mo != m: continue
                        e = ev(iso(yy, mo, da), f"{venue}「{unicodedata.normalize('NFKC', title)}」" + (f"（{grade}）" if grade else ""), venue, area, "", "", "スポーツ",
                               "BOAT RACE オフィシャル（月間スケジュール）", f"https://www.boatrace.jp/owpc/pc/race/monthlyschedule?ym={y}{m:02d}")
                        out.append(e)
                col += n
        if not LOCAL: time.sleep(1.2)
    seen, res = set(), []
    for e in out:
        k = (e["d"], e["v"])
        if k not in seen: seen.add(k); res.append(e)
    return res
KEIRIN_GRADE = {"6": "GP", "5": "GI", "4": "GII", "3": "GIII", "2": "FI", "1": "FII"}
def tachikawa_keirin():
    """立川競輪場の本場開催：たちかわ競輪公式サイトの開催スケジュール（races.js）"""
    out = []
    for x in json.loads(get("https://www.tachikawakeirin.jp/races/races.js").lstrip("\ufeff")):
        if str(x.get("honjo")) != "1" or x.get("cancel"): continue
        t = re.sub(r"※.*", "", x.get("title") or "").strip("（）() ") or "立川"
        t = re.sub(r"^第\d+回(?:前節|後節)?立川市営\s*", "", t).strip()
        if t in ("立川",): t = ""
        g = KEIRIN_GRADE.get(str(x.get("grade")), "")
        tt = "立川競輪" + (f"「{t}」" if t else "") + (f"（{g}）" if g else "")
        if str(x.get("race_time")) == "3": tt += "・モーニング"
        if x.get("girls_race"): tt += "・ガールズあり"
        out.append(ev(x["start"], tt, "立川競輪場", "立川市曙町", "", "", "スポーツ",
                      "たちかわ競輪（開催スケジュール）", "https://www.tachikawakeirin.jp/schedule/", e=x.get("end") or x["start"]))
    return out

def keiokaku():
    """京王閣競輪場の本場開催：東京オーヴァル京王閣の開催日程"""
    out = []
    for y, m in months_ahead(4):
        u = f"https://keiokaku.com/schedule/?ym={y}-{m:02d}"
        s = get(u)
        for d0, d1, jo, body in re.findall(r'-date">\s*(\d{1,2}/\d{1,2})\([^)]*\)\s*～\s*(\d{1,2}/\d{1,2})\([^)]*\)</span>\s*<span class="-jo">([^<]+)</span>(.*?)</li>', s, flags=re.S):
            if "京王閣" not in jo: continue
            g = re.search(r'c-grade[^>]*>([^<]+)<', body); t = re.search(r'-title">([^<]+)<', body)
            m0, a0 = map(int, d0.split("/")); m1, a1 = map(int, d1.split("/"))
            y0 = y - (1 if m0 > m + 6 else 0); y1 = y0 + (1 if m1 < m0 else 0)
            tt = "京王閣競輪" + (f"「{html.unescape(t[1]).strip()}」" if t else "") + (f"（{g[1].strip()}）" if g else "")
            out.append(ev(iso(y0, m0, a0), tt, "京王閣競輪場", "調布市多摩川", "", "", "スポーツ", "東京オーヴァル京王閣（開催日程）", u, e=iso(y1, m1, a1)))
        if not LOCAL: time.sleep(1.2)
    seen, res = set(), []
    for e in out:
        if (e["d"], e["e"]) not in seen: seen.add((e["d"], e["e"])); res.append(e)
    return res
def yoyogi():
    """国立代々木競技場（第一・第二体育館）の公式イベント情報（JSC）"""
    out = []
    for key, venue in (("1st", "国立代々木競技場 第一体育館"), ("2nd", "国立代々木競技場 第二体育館")):
        for i, (y, m) in enumerate(months_ahead(4)):
            u = f"https://www.jpnsport.go.jp/yoyogi/event/{key}.html" if (y, m) == (TODAY.year, TODAY.month) else f"https://www.jpnsport.go.jp/yoyogi/event/{key}_{y}{m:02d}.html"
            try: s = get(u)
            except Exception: continue
            for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, flags=re.S):
                try: g = json.loads(b).get("@graph", [])
                except Exception: continue
                for x in g:
                    if x.get("@type") != "Event" or not x.get("startDate"): continue
                    sd = x["startDate"]; d = sd[:10]
                    if d[:7] != f"{y}-{m:02d}": continue
                    st = sd[11:16] if len(sd) > 10 else ""
                    t = html.unescape(unicodedata.normalize("NFKC", x.get("name") or "")).strip()
                    c = "スポーツ" if re.search(r"LEAGUE|リーグ|選手権|大会|杯|バレー|バスケ|体操|空手|KNOCK|プロレス|格闘", t) else "ライブ"
                    out.append(ev(d, t, venue, "渋谷区神南", st, "", c, "国立代々木競技場（公式イベント情報）", u))
            if not LOCAL: time.sleep(1)
    seen, res = set(), []
    for e in out:
        k = (e["d"], e["v"], e["s"], e["t"])
        if k not in seen: seen.add(k); res.append(e)
    return res

def ajista():
    """味の素スタジアム（スタジアム本体）の公式イベントスケジュール"""
    out = []
    for y, m in months_ahead(4):
        u = f"https://www.ajinomotostadium.com/schedule/{y}/{m:02d}/"
        try: s = get(u)
        except Exception: continue
        day = None
        for blk in re.split(r'<div class="scheduleBox', s)[1:]:
            dm = re.search(r'columnBlock01"><p>(\d{1,2})\.(\d{1,2})', blk)
            if dm: day = (int(dm[1]), int(dm[2]))
            if not day or day[0] != m: continue
            if '<li class="icon01">' not in blk: continue  # 味の素スタジアム本体のみ
            t = re.search(r"<h3>(.*?)</h3>", blk, flags=re.S)
            t = html.unescape(re.sub(r"<[^>]+>|&#\d+;", "", t[1] if t else "")).strip()
            t = re.sub(r"[\U0001F300-\U0001FAFF]", "", t).strip()
            kind = re.search(r'<li class="iconA">([^<]+)', blk); kind = kind[1] if kind else ""
            if kind == "サッカー" and re.search(r"×|vs", t): continue  # Jリーグ公式で取得済み
            tm = re.search(r"開始時間[:：]\s*(?:第1試合)?\s*(\d{1,2}:\d{2})", blk)
            c = "スポーツ" if kind in ("サッカー", "ラグビー", "アメフト", "スポーツ", "陸上") else ("ライブ" if kind in ("コンサート", "ライブ") else "イベント")
            t = unicodedata.normalize("NFKC", t)
            out.append(ev(iso(y, *day), t + (f"（{kind}）" if kind and kind not in t and kind not in ("スポーツ", "イベント", "フリーマーケット") else ""), "味の素スタジアム", "調布市西町", tm[1] if tm else "", "", c, "味の素スタジアム（公式イベントスケジュール）", u))
        if not LOCAL: time.sleep(1)
    return out
def operacity():
    """東京オペラシティ コンサートホールの公式コンサートカレンダー"""
    out = []
    for y, m in months_ahead(4):
        u = f"https://www.operacity.jp/contents/performance?lang=ja&past=0&year={y}&month={m}&presented_only=0&calendar=0"
        try: s = get(u)
        except Exception: continue
        for li in re.findall(r'<li class="c-calendar__list([^"]*)">(.*?)</li>', s, flags=re.S):
            cls, b = li
            if "_private" in cls or "_concert" not in b: continue
            dm = re.search(r"__date\">\s*(\d{1,2})/(\d{1,2})", b)
            if not dm or int(dm[1]) != m: continue
            tm = re.findall(r"\d{1,2}:\d{2}", re.search(r"__time\">(.*?)</div>", b, flags=re.S)[1])
            t = re.search(r"__title\">(.*?)</div>", b, flags=re.S)
            t = html.unescape(re.sub(r"<[^>]+>", "", t[1] if t else "")).strip()
            if not t or re.search(r"リハーサル|調律|貸切", t): continue
            lk = re.search(r'href="(/concert/calendar/detail\.php\?id=\d+)"', b)
            e = ev(iso(y, m, int(dm[2])), unicodedata.normalize("NFKC", re.sub(r"\s+", " ", t)), "東京オペラシティ コンサートホール", "新宿区西新宿", tm[0] if tm else "", "", "ライブ",
                   "東京オペラシティ（公式コンサートカレンダー）", "https://www.operacity.jp" + lk[1] if lk else "https://www.operacity.jp/concert/calendar/")
            if len(tm) > 1: e["h"] = "開演 " + "／".join(tm)
            out.append(e)
        if not LOCAL: time.sleep(1)
    return out

def jingu():
    """明治神宮野球場の公式スケジュール（プロ野球以外：大学・高校野球など）"""
    out = []
    d = json.loads(get("https://www.jingu-stadium.com/event/json/data.json").lstrip("\ufeff"))
    for z in d:
        for b in (z if isinstance(z, list) else [z]):
            yy = b.get("year")
            for md in b.get("yearData", []):
                for dd in md.get("monthData", []):
                    for it in dd.get("dayData", []):
                        cat = unicodedata.normalize("NFKC", (it.get("category") or "")).replace("\u3000", " ").strip()
                        if not cat or "プロ野球" in cat: continue
                        day = iso(yy, md["month"], dd["day"])
                        if day < KEEP_FROM.isoformat(): continue
                        teams = []
                        for v in it.get("value") or []:
                            for k in ("team1", "team2"):
                                a = re.search(r"alt='([^']+)'", v.get(k) or "") or re.search(r"^([^<]+)$", (v.get(k) or "").strip())
                                if a: teams.append(a[1].strip())
                        t = cat + (f"（{'・'.join(dict.fromkeys(teams))}）" if teams and len(teams) <= 8 else "")
                        lk = it.get("categoryLink") or "/event/"
                        out.append(ev(day, t, "明治神宮野球場", "新宿区霞ヶ丘町", (it.get("time") or "")[:5], "", "スポーツ",
                                      "明治神宮野球場（公式スケジュール）", "https://www.jingu-stadium.com" + lk if lk.startswith("/") else lk))
    seen, res = set(), []
    for e in out:
        k = (e["d"], e["s"], e["t"])
        if k not in seen: seen.add(k); res.append(e)
    return res
SHIKI_DUR = {}
SHIKI_TOKYO = (("春", "JR東日本四季劇場［春］（竹芝）", "港区海岸"), ("秋", "JR東日本四季劇場［秋］（竹芝）", "港区海岸"),
               ("自由劇場", "自由劇場（竹芝）", "港区海岸"), ("海", "電通四季劇場［海］（汐留）", "港区東新橋"), ("有明", "有明四季劇場", "江東区有明"))
def shiki():
    """劇団四季の東京の専用劇場（春・秋・自由・海・有明）の公演日と開演時刻：劇団四季公式の週間スケジュール"""
    out = []
    h = dict(UA); h["Referer"] = "https://www.shiki.jp/stage_schedule/weekly"; h["X-Requested-With"] = "XMLHttpRequest"
    td = TODAY.strftime("%Y%m%d"); last = (TODAY + dt.timedelta(days=95)).strftime("%Y%m%d")
    for _ in range(15):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://www.shiki.jp/api_stage_schedule/weeklyCalendar?target_date={td}&event=", headers=h), timeout=40) as r:
                res = json.loads(r.read().decode("utf-8"))["results"]
        except Exception as ex:
            log("  shiki", td, ex); break
        for sl in res.get("stage_list") or []:
            for st in sl.get("stages") or []:
                th = unicodedata.normalize("NFKC", st.get("theater_name") or "")
                hit = next((x for x in SHIKI_TOKYO if (f"[{x[0]}]" in th if len(x[0]) == 1 else x[0] in th)), None)
                if not hit or st.get("schedule_exists") != "1": continue
                name = unicodedata.normalize("NFKC", st.get("koen_name") or "").replace(" 東京", "").strip()
                dk = (st.get("enmoku_id"), st.get("geki_grp_code"))
                if dk not in SHIKI_DUR:
                    SHIKI_DUR[dk] = 0
                    try:
                        pg = re.sub(r"<[^>]+>", " ", get(f"https://www.shiki.jp/stage_schedule/?aj=0&rid={dk[0]}&ggc={dk[1]}"))
                        m = re.search(r"合計\s*約?\s*(\d)時間\s*(\d{1,2})分", pg) or re.search(r"合計\s*約?\s*(\d)時間()", pg)
                        if m: SHIKI_DUR[dk] = int(m[1]) * 60 + int(m[2] or 0)
                    except Exception: pass
                    if not LOCAL: time.sleep(1)
                dur = SHIKI_DUR[dk]
                for c in st.get("calendar") or []:
                    if c.get("suspend_flg") == "1": continue
                    times = [x.get("time") for x in (c.get("mor") or {}, c.get("aft") or {}) if x.get("time")]
                    if not times: continue
                    k = c["koen_day"]; d = f"{k[:4]}-{k[4:6]}-{k[6:]}"
                    xe = ""
                    if dur:
                        hh, mm = map(int, times[0].split(":")); mm += hh * 60 + dur; xe = hhmm(mm // 60 % 24, mm % 60)
                    e = ev(d, f"劇団四季『{name}』", hit[1], hit[2], times[0], xe, "舞台", "劇団四季（公式スケジュール）", "https://www.shiki.jp" + (st.get("applause_url") or "/stage_schedule/weekly"))
                    if len(times) > 1: e["h"] = "開演 " + "／".join(times)
                    if dur: e["h"] = ((e.get("h") or "") + f" 上演時間 約{dur // 60}時間{dur % 60}分（公式）").strip()
                    out.append(e)
        td = res.get("next_date") or ""
        if not td or td > last: break
        if not LOCAL: time.sleep(1.5)
    seen, res2 = set(), []
    for e in out:
        kk = (e["d"], e["v"], e["s"])
        if kk not in seen: seen.add(kk); res2.append(e)
    return res2

def toho_endtimes():
    """東宝「今月の上演時間」：会場・公演名ごとの、開演時刻→終演時刻と上演時間（分）"""
    s = get("https://www.toho.co.jp/stage/timetable/")
    out = []
    for sec in re.findall(r"<section>(.*?)</section>", s, flags=re.S):
        h2 = re.search(r"<h2[^>]*>(.*?)</h2>", sec, flags=re.S); h3 = re.search(r"<h3[^>]*>(.*?)</h3>", sec, flags=re.S)
        if not h2 or not h3: continue
        vs = [v.strip() for v in re.split(r"[、,]", html.unescape(re.sub(r"<[^>]+>", "", h2[1]))) if v.strip()]
        title = html.unescape(re.sub(r"<[^>]+>", "", h3[1])).strip()
        title = re.sub(r"^\d{4}年[\d月・年]+公演\s*", "", title).strip()
        ends = {}
        for li in re.findall(r"<li>(.*?)</li>", sec, flags=re.S):
            st = re.search(r"(\d{1,2}:\d{2})開演", li); tt = re.findall(r"～(\d{1,2}:\d{2})", li)
            if st and tt: ends[hhmm(*st[1].split(":"))] = hhmm(*tt[-1].split(":"))
        txt = re.sub(r"<[^>]+>", " ", sec)
        durs = [int(h) * 60 + int(m or 0) for h, m in re.findall(r"(\d)時間\s*(\d{1,2})?分?", txt)]
        dur = max(durs) if durs else 0  # 「2時間20分～2時間40分」なら長いほう
        alias = {"EXシアター有明": "EX THEATER ARIAKE", "東京国際フォーラム ホールA": "東京国際フォーラム ホールA"}
        vs += [alias[v] for v in vs if v in alias and alias[v] not in vs]
        out.append({"v": vs, "t": title, "ends": ends, "dur": dur})
    return out

def apply_endtimes(events, tt):
    """終演時刻の分からない公演に、公式の上演時間から終演の目安を入れる"""
    n = 0
    for e in events:
        if e.get("x"): continue
        for r in tt:
            def strict(a, b):
                A, B = tkey(a), tkey(b); k = min(6, len(A), len(B))
                return k >= 3 and (A[:k] in B or B[:k] in A)
            core = lambda t: (re.search(r"[『「](.+?)[』」]", unicodedata.normalize("NFKC", t)) or [None, re.sub(r"ミュージカル|コンサート|公演", "", t)])[1]
            if not any(th_vm(v, e.get("v", "")) for v in r["v"]) or not strict(core(e["t"]), core(r["t"])): continue
            if not e.get("s"):
                # 期間でまとめた公演：開演ごとの終演の目安を説明に添える
                note = "／".join(f"{k}開演→{v}終演" for k, v in sorted(r["ends"].items())) or (f"上演時間 約{r['dur'] // 60}時間{r['dur'] % 60}分" if r["dur"] else "")
                if note and note not in (e.get("h") or ""): e["h"] = ((e.get("h") or "") + " 終演の目安：" + note).strip(); n += 1
                break
            x = r["ends"].get(e["s"])
            if not x and r["dur"]:
                h, m = map(int, e["s"].split(":")); m += h * 60 + r["dur"]; x = hhmm(m // 60 % 24, m % 60)
            if x: e["x"] = x; n += 1
            break
    return n

def bluenote_place():
    """ブルーノート・プレイス（恵比寿ガーデンプレイス）：月のスケジュールから公演ページを集め、日付・開場・開演・終演を読む"""
    links = []
    for y, m in months_ahead(3):
        for mm in re.findall(r'href="(https://www\.bluenoteplace\.jp/live/[a-z0-9\-_%]+-\d{6}/?)"', get(f"https://www.bluenoteplace.jp/live/?cal={y}{m:02d}")):
            u = mm.rstrip("/") + "/"
            if u not in links: links.append(u)
        if not LOCAL: time.sleep(1)
    out = []
    for u in links:
        L = lines(get(u, tries=2))
        if not L: continue
        try: k = L.index("Date & Showtimes")
        except ValueError: k = -1
        title = L[L.index("Title") + 1] if "Title" in L and L.index("Title") + 1 < len(L) else ""
        blk = " ".join(L[k:k + 18]) if k >= 0 else ""
        blk = re.split(r"food L\.O|Close|CHARGE|Music Selector", blk, flags=re.I)[0] + (" Close " + (re.search(r"Close\s*(\d{1,2}:\d{2})", " ".join(L[k:k + 18]), re.I) or [None, ""])[1] if k >= 0 else "")
        md_ = re.search(r"(20\d\d)\s*(\d{1,2})\.(\d{1,2})", blk)
        if md_: day = iso(md_[1], md_[2], md_[3])
        else:
            m6 = re.search(r"-(\d\d)(\d\d)(\d\d)/$", u)
            if not m6: continue
            day = iso(2000 + int(m6[1]), m6[2], m6[3])
        if not title:
            t2 = re.search(r"<title>([^<|｜]+)", get(u, tries=1) or ""); title = (t2[1].strip() if t2 else "")
        if not title: continue
        ops = re.findall(r"OPEN\s*[：:]\s*(\d{1,2}:\d{2})", blk, re.I)
        sts = re.findall(r"(?:START|LIVE)\s*[：:]?\s*(\d{1,2}:\d{2})", blk, re.I)
        cl = re.search(r"Close\s*(\d{1,2}:\d{2})", blk, re.I)
        s0 = hhmm(*sts[0].split(":")) if sts else ""
        x0 = hhmm(*cl[1].split(":")) if cl else (_plus(hhmm(*sts[-1].split(":")), 90) if sts else "")
        e = ev(day, title, "ブルーノート・プレイス（恵比寿ガーデンプレイス）", "渋谷区恵比寿", s0, x0, "ライブ", "ブルーノート・プレイス", u)
        if ops: e["o"] = hhmm(*ops[0].split(":"))
        if len(sts) > 1: e["h"] = "・".join(f"{n+1}回目 開場{hhmm(*o.split(':'))} 開演{hhmm(*t.split(':'))}" for n, (o, t) in enumerate(zip(ops, sts)))
        out.append(e)
        if not LOCAL: time.sleep(0.8)
    return out

# ---------- イープラスの一覧（ディナーショー・舞台） ----------
def eplus_list(path, cat, maxpages, limit_days, pstyle="/p{}"):
    out = []
    until = (TODAY + dt.timedelta(days=limit_days)).isoformat()
    for p in range(1, maxpages + 1):
        L, H = lines_l(get(f"https://eplus.jp/sf/{path}" + (pstyle.format(p) if p > 1 else ""), tries=4), "https://eplus.jp/")
        n0 = len(out); last = ""
        for i in range(len(L) - 5):
            if not re.fullmatch(r"(20\d\d)/", L[i]): continue
            md = re.fullmatch(r"(\d{1,2})/(\d{1,2})\(.\)", L[i + 1])
            if not md: continue
            k = i + 2
            if L[k] in ("先着", "抽選", "受付前", "受付中"): k += 1
            title, venue = L[k], L[k + 1] if k + 1 < len(L) else ""
            if not venue.endswith("(東京都)"): continue  # 東京都内の会場だけ
            tl = L[k + 2] if k + 2 < len(L) else ""
            a = re.search(r"(開演|お食事|ディナー|試合開始|開始)\s*[：:]\s*(\d{1,2}):(\d{2})", tl)
            o = re.search(r"(開場|受付)\s*[：:]\s*(\d{1,2}):(\d{2})", tl)
            d = iso(L[i][:4], md[1], md[2]); last = d
            e = ev(d, title, venue[:-5], "", hhmm(a[2], a[3]) if a else "", "", cat, "イープラス", f"https://eplus.jp/sf/{path}")
            if a and a[1] != "開演": e["sl"] = a[1]
            if o: e["o"] = hhmm(o[2], o[3]); e["ol"] = o[1]
            w = next((H[q] for q in range(i, k + 2) if site_ok(H[q], f"https://eplus.jp/sf/{path}") and "/sf/" in H[q]), "")
            if w: e["w"] = w
            out.append(e)
        if len(out) == n0 and p > 1: break
        if last and last > until: break
        if not LOCAL: time.sleep(1.5)
    seen, res = set(), []
    for e in out:
        key = (e["d"], e["t"], e["s"], e["v"])
        if key not in seen: seen.add(key); res.append(e)
    return res
# ---------- チケットぴあ：ジャンルごとの一覧から各公演のページを開き、東京都内の会場の公演だけ ----------
PIA = "https://t.pia.jp/event/dinnershow/"
# チケットぴあは、ジャンルごとの一覧と公演ページをまとめて読みに行くとアクセスを拒否された（HTTP 403）ため、
# ディナーショーの一覧だけにし、公演ページも記録して数日に1回だけ読み直す（相手のサイトに負担をかけない）
PIA_PAGES = [("event/dinnershow/", "ディナーショー")]
PIA_MAX_NEW = 30       # 1回の取得で新しく開く公演ページの上限（残りは次回）
PIA_RECHECK = 5        # 一度読んだ公演ページは、この日数たったら読み直す
def _pia_parse(u, title, cat, L):
    """公演ページの行から、東京都の会場の公演（販売ごとの日付・会場）を取り出す"""
    N = lambda x: unicodedata.normalize("NFKC", x or "").strip()
    L = [N(x) for x in L]
    D = r"(20\d\d)/(\d{1,2})/(\d{1,2})\(.+?\)"
    out, seen = [], set()
    tl = " ".join(l for l in L if re.search(r"(受付|食事|ディナー|ショー|開演|開場)[^\d/]{0,4}?[=:\s]\s*\d{1,2}:\d{2}", l))
    tm = lambda pat: re.search(pat + r"[^\d/]{0,4}?[=:\s]\s*(\d{1,2}):(\d{2})", tl)
    rc, ml, sh, op = tm(r"受付"), tm(r"(?:食事|ディナー)"), tm(r"(?:ショー|開演)"), tm(r"開場")
    def mk(d, e, v, t):
        x = ev(d, t, v, "", "", "", cat, "チケットぴあ", "https://t.pia.jp/" , e)
        if sh: x["s"] = hhmm(sh[1], sh[2]); x["sl"] = "ショー" if "ショー" in sh[0] else "開演"
        elif ml: x["s"] = hhmm(ml[1], ml[2]); x["sl"] = "食事"
        o = rc or op
        if o: x["o"] = hhmm(o[1], o[2]); x["ol"] = "受付" if o is rc else "開場"
        x["w"] = u
        return x
    for i in range(3, len(L)):
        if L[i] != "東京都" or L[i - 1] != "(" : continue
        v = L[i - 2]; k = i - 3
        m2 = re.fullmatch(D, L[k]) if k >= 0 else None
        if not m2: continue
        m1 = m2
        if k >= 2 and L[k - 1] in ("～", "~") and re.fullmatch(D, L[k - 2]): m1 = re.fullmatch(D, L[k - 2]); k -= 2
        t = title
        if k >= 1 and " / " in L[k - 1].replace("／", "/"):
            sub = re.split(r"\s*[/／]\s*", L[k - 1], 1)[1].strip()
            if sub: t = sub
        d, e = iso(*m1.groups()), iso(*m2.groups())
        key = (d, e, v)
        if key in seen: continue
        seen.add(key); out.append(mk(d, e, v, t))
    if not out:   # 販売の欄がないとき：公演期間と会場の欄
        def after(key):
            for q, l in enumerate(L[:-1]):
                if l == key: return L[q + 1]
            return ""
        per, ven = after("公演期間"), after("会場")
        if ven.endswith("(東京都)"):
            ds = re.findall(r"(20\d\d)/(\d{1,2})/(\d{1,2})", per)
            if ds:
                if "～" in per or "~" in per: out.append(mk(iso(*ds[0]), iso(*ds[-1]), ven[:-5].strip(), title))
                else:
                    for y, m, dd in ds: out.append(mk(iso(y, m, dd), None, ven[:-5].strip(), title))
    return out
def pia_all(cache):
    N = lambda x: unicodedata.normalize("NFKC", x or "").strip()
    items = {}
    for path, cat in PIA_PAGES:
        s = get("https://t.pia.jp/" + path, tries=1)
        if not s: log("  pia: 一覧を読めませんでした（前回分を使います）"); return []
        for u, t in re.findall(r'<a href="([^"]+event\.do\?event(?:Bundle)?Cd=[^"]+)">\s*<figure>.*?<h2>(.*?)</h2>', s, re.S):
            u = u.replace("http://", "https://"); t = N(html.unescape(re.sub(r"<[^>]+>", "", t)))
            if re.search(r"動画配信|ライブ配信|LIVE STREAM|映画|上映", t): continue
            if u not in items or (not items[u][1] and cat): items[u] = (t, cat or (items.get(u, ("", ""))[1]))
        if not LOCAL: time.sleep(1.0)
    today = TODAY.isoformat(); new = 0; out = []
    for u, (t, cat) in items.items():
        c = cache.get(u)
        fresh = c and c.get("at", "") >= (TODAY - dt.timedelta(days=PIA_RECHECK)).isoformat()
        if not fresh and new < PIA_MAX_NEW:
            if not LOCAL: time.sleep(1.2)
            html_ = get(u, tries=1)
            if not html_: break        # 断られたら、それ以上は読みに行かない
            if html_:
                cat2 = "ディナーショー" if re.search(r"ディナー", t) else (cat or "イベント")
                c = {"at": today, "ev": _pia_parse(u, t, cat2, lines(html_))}; cache[u] = c; new += 1
        if c: out += c.get("ev", [])
    # 使われなくなった公演ページの記録は消す
    for u in [u for u in cache if u not in items and cache[u].get("at", "") < (TODAY - dt.timedelta(days=30)).isoformat()]: del cache[u]
    log("  pia pages", len(items), "new", new)
    until = (TODAY + dt.timedelta(days=200)).isoformat()
    seen, res = set(), []
    for e in out:
        if e["e"] < KEEP_FROM.isoformat() or e["d"] > until: continue
        key = (e["d"], e["e"], e["t"], e["v"])
        if key in seen: continue
        seen.add(key); res.append(e)
    return res
def pia_dinner(): return [e for e in pia_all({}) if e["c"] == "ディナーショー"]
def dinner(): return eplus_list("event/dinner-show/tokyo", "ディナーショー", 8, 400, "?page={}")
def stage(): return eplus_list("play/kanto/tokyo", "舞台", 45, 60)
def sports(): return eplus_list("sports/kanto/tokyo", "スポーツ", 15, 120)

# ======================================================================
#  スポーツの試合（各リーグ・団体の公式日程から、東京都内の会場の試合だけ）
# ======================================================================
import unicodedata
def nk(x): return unicodedata.normalize("NFKC", x or "").strip()
def cells(row):
    return [nk(re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c)))) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]

# ---------- Jリーグ（J.League Data Site） ----------
J_STADIUM = [("国立", "国立競技場（MUFGスタジアム）", "新宿区霞ヶ丘町"), ("味スタ", "味の素スタジアム", "調布市西町"),
             ("西が丘", "味の素フィールド西が丘", "北区西が丘"), ("駒沢", "駒沢オリンピック公園陸上競技場", "世田谷区駒沢公園"),
             ("Gスタ", "町田GIONスタジアム", "町田市野津田町"), ("町田", "町田GIONスタジアム", "町田市野津田町"),
             ("AGF", "AGFフィールド", "調布市西町"), ("夢の島", "夢の島競技場", "江東区夢の島"), ("江戸川", "江戸川区陸上競技場", "江戸川区清新町")]
def jleague():
    out = []
    for y in (TODAY.year - (1 if TODAY.month < 7 else 0), TODAY.year + (0 if TODAY.month < 7 else 1)):
        page = get(f"https://data.j-league.or.jp/SFMS01/search?competition_years={y}"
                   "&competition_frame_ids=1&competition_frame_ids=2&competition_frame_ids=3&competition_frame_ids=11&competition_frame_ids=40&tv_relay_station_name=")
        for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
            c = cells(row)
            if len(c) < 9: continue
            m = re.match(r"(\d{2})/(\d{2})/(\d{2})", c[3])
            if not m: continue
            d = iso(2000 + int(m[1]), m[2], m[3])
            if d < KEEP_FROM.isoformat(): continue
            st = next((x for x in J_STADIUM if x[0] in c[8]), None)
            if not st: continue
            ko = re.match(r"(\d{1,2}):(\d{2})", c[4])
            e = ev(d, f"{c[1]} {c[5]} vs {c[7]}", st[1], st[2], hhmm(ko[1], ko[2]) if ko else "", "", "サッカー", "Jリーグ公式",
                   "https://data.j-league.or.jp/SFMS01/")
            e["sl"] = "キックオフ"
            out.append(e)
        if not LOCAL: time.sleep(1.5)
    return out

# ---------- プロ野球（NPB公式の日程詳細） ----------
NPB_TOKYO = {"東京ドーム": ("東京ドーム", "文京区後楽"), "神宮": ("明治神宮野球場", "新宿区霞ヶ丘町")}
NPB_HOME = {"巨人": "東京ドーム", "ヤクルト": "神宮"}
def npb():
    out = []
    for y in (TODAY.year, TODAY.year + 1):
        for mo in range(3, 12):
            if dt.date(y, mo, 28) < KEEP_FROM: continue
            page = get(f"https://npb.jp/games/{y}/schedule_{mo:02d}_detail.html", tries=1)
            if not page: continue
            for md, row in re.findall(r'<tr id="date(\d{4})"[^>]*>(.*?)</tr>', page, re.S):
                t1 = re.search(r'class="team1">(.*?)</div>', row, re.S); t2 = re.search(r'class="team2">(.*?)</div>', row, re.S)
                if not (t1 and t2): continue
                h, a = nk(re.sub(r"<[^>]+>", "", t1[1])), nk(re.sub(r"<[^>]+>", "", t2[1]))
                pl = re.search(r'class="place">(.*?)</div>', row, re.S); tm = re.search(r'class="time">(.*?)</div>', row, re.S)
                place = re.sub(r"\s+", "", nk(re.sub(r"<[^>]+>", "", pl[1]))) if pl else ""
                when = nk(re.sub(r"<[^>]+>", "", tm[1])) if tm else ""
                tent = False
                if not place and h in NPB_HOME: place, tent = NPB_HOME[h], True   # 球場がまだ発表されていない
                if place not in NPB_TOKYO: continue
                d = iso(y, md[:2], md[2:])
                if d < KEEP_FROM.isoformat(): continue
                v, area = NPB_TOKYO[place]
                mt = re.match(r"(\d{1,2}):(\d{2})", when)
                e = ev(d, f"プロ野球 {h} vs {a}" + ("（球場・時刻は未発表。本拠地の予定）" if tent else ""), v, area,
                       hhmm(mt[1], mt[2]) if mt else "", "", "野球", "NPB公式", f"https://npb.jp/games/{y}/schedule_{mo:02d}_detail.html")
                e["sl"] = "試合開始"
                out.append(e)
            if not LOCAL: time.sleep(1.0)
    return out

# ---------- ラグビー リーグワン（公式の日程） ----------
def league_one():
    out = []
    L = lines(get("https://league-one.jp/schedule/"))
    yr = TODAY.year
    for i, l in enumerate(L):
        m = re.match(r"\((\d{4})\.\d{2}\.\d{2}", l)
        if m: yr = int(m[1]); continue
        if not l.endswith("(東京都)") or i + 7 >= len(L): continue
        md = re.fullmatch(r"(\d{1,2})\.(\d{1,2})", L[i + 1]); tm = re.fullmatch(r"(\d{1,2}):(\d{2})", L[i + 3])
        if not md: continue
        y = yr + (1 if int(md[1]) < 6 and TODAY.month > 8 and yr == TODAY.year and int(md[1]) < TODAY.month - 6 else 0)
        d = iso(y, md[1], md[2])
        if d < KEEP_FROM.isoformat(): continue
        venue = l[:-len("(東京都)")].strip()
        home, away = L[i + 4], L[i + 6]
        area = {"秩父宮ラグビー場": "港区北青山", "味の素スタジアム": "調布市西町", "江戸川区陸上競技場": "江戸川区清新町",
                "駒沢オリンピック公園陸上競技場": "世田谷区駒沢公園", "スピアーズえどりくフィールド": "江戸川区清新町"}.get(venue, "")
        e = ev(d, f"ラグビー リーグワン {home} vs {away}", venue, area, hhmm(tm[1], tm[2]) if tm else "", "", "ラグビー", "リーグワン公式",
               "https://league-one.jp/schedule/")
        e["sl"] = "キックオフ"
        out.append(e)
    return out

# ---------- バスケットボール Bリーグ（公式の日程。B.PREMIER・B.ONE・B.NEXT） ----------
B_VENUE = {"トヨタA": ("TOYOTA ARENA TOKYO", "江東区青海"), "代々木第一": ("国立代々木競技場 第一体育館", "渋谷区神南"),
           "代々木第二": ("国立代々木競技場 第二体育館", "渋谷区神南"), "青学記念館": ("青山学院記念館", "渋谷区渋谷"),
           "大田区総合": ("大田区総合体育館", "大田区東蒲田"), "エスフォルタ": ("エスフォルタアリーナ八王子", "八王子市狭間町"),
           "立川立飛": ("アリーナ立川立飛", "立川市泉町"), "武蔵野": ("武蔵野の森総合スポーツプラザ", "調布市西町"),
           "有明アリーナ": ("有明アリーナ", "江東区有明"), "東京体育館": ("東京体育館", "渋谷区千駄ケ谷"),
           "代々木2": ("国立代々木競技場 第二体育館", "渋谷区神南"), "代々木1": ("国立代々木競技場 第一体育館", "渋谷区神南"),
           "エスアリ": ("エスフォルタアリーナ八王子", "八王子市狭間町"), "大田総合": ("大田区総合体育館", "大田区東蒲田"),
           "戸越": ("品川区立戸越体育館", "品川区豊町"), "中央区": ("中央区総合スポーツセンター", "中央区日本橋浜町"),
           "世田谷区": ("世田谷区立総合運動場体育館", "世田谷区大蔵")}
def bleague():
    out, seen = [], set()
    base = "https://www.bleague.jp/schedule/"
    season = TODAY.year if TODAY.month >= 7 else TODAY.year - 1
    mons = [(TODAY.month + i - 1) % 12 + 1 for i in range(2)]
    for tab, event in ((1, 2), (2, 7), (3, 15)):
        for mo in mons:
            if mo in (6, 7, 8): continue
            L = lines(get(f"{base}?tab={tab}&year={season}&event={event}&club=&mon={mo:02d}"))
            days = sorted({int(L[i + 1]) for i in range(len(L) - 1) if L[i] == f"{mo}/" and re.fullmatch(r"\d{1,2}", L[i + 1])})
            for dd in days:
                idx = ""
                for _ in range(5):
                    q = f"{base}?data_format=json&year={season}&mon={mo:02d}&day={dd:02d}&event={event}&club=&tab={tab}&ha=&fb=" + (f"&index={idx}" if idx else "")
                    try: js = json.loads(get(q, tries=2) or "{}")
                    except Exception: js = {}
                    for t in js.get("topics", []) or []:
                        T = [x for x in lines(t)]
                        k = next((j for j, x in enumerate(T) if " | " in x), None)
                        if k is None or k < 2: continue
                        pref, ven = [nk(x) for x in T[k].split(" | ", 1)]
                        ven, area = B_VENUE.get(ven, (ven, ""))
                        if pref != "東京都": continue
                        tm = re.fullmatch(r"(\d{1,2}):(\d{2})", T[k + 1]) if k + 1 < len(T) else None
                        y = season + (1 if mo < 7 else 0)
                        d = iso(y, mo, dd)
                        key = (d, T[k - 2], T[k - 1])
                        if key in seen or d < KEEP_FROM.isoformat(): continue
                        seen.add(key)
                        lg = {1: "B.PREMIER", 2: "B.ONE", 3: "B.NEXT"}[tab]
                        e = ev(d, f"バスケ {lg} {T[k - 2]} vs {T[k - 1]}", ven, area, hhmm(tm[1], tm[2]) if tm else "", "", "バスケ", "Bリーグ公式",
                               f"{base}?tab={tab}&year={season}&event={event}&mon={mo:02d}")
                        e["sl"] = "試合開始"
                        out.append(e)
                    idx = js.get("index") or ""
                    if not idx: break
                if not LOCAL: time.sleep(0.6)
    return out

# ---------- 大相撲（日本相撲協会の本場所の年間日程。東京の場所＝両国国技館） ----------
def sumo():
    out = []
    L = lines(get("https://www.sumo.or.jp/Admission/schedule/"))
    yr = None
    for i, l in enumerate(L):
        m = re.match(r"令和(\d+)年\s*本場所日程", l)
        if m: yr = 2018 + int(m[1]); continue
        if yr and l in ("一月場所", "五月場所", "九月場所"):
            # 並び：会場・前売り開始日・番付発表・初日・千秋楽（日付の前に「令和N年」）
            ds, ey = [], yr
            for x in L[i + 1:i + 12]:
                mm = re.match(r"令和(\d+)年", x)
                if mm: ey = 2018 + int(mm[1]); continue
                mm = re.match(r"(\d{1,2})/(\d{1,2})", x)
                if mm: ds.append(dt.date(ey, int(mm[1]), int(mm[2])))
                if len(ds) == 4: break
            if len(ds) < 4: continue
            d0, d1 = ds[2], ds[3]
            day = d0; n = 1
            while day <= d1:
                if day >= KEEP_FROM:
                    lab = "初日" if n == 1 else "千秋楽" if day == d1 else f"{n}日目"
                    e = ev(day.isoformat(), f"大相撲{l}（{lab}）", "両国国技館", "墨田区横網", "", "18:00", "大相撲", "日本相撲協会公式",
                           "https://www.sumo.or.jp/Admission/schedule/")
                    e["xl"] = "打ち出し（目安）"
                    out.append(e)
                day += dt.timedelta(days=1); n += 1
    return out

# ---------- バレーボール SVリーグ・SV.LEAGUE GROWTH（公式の日程結果ページ。都内の会場の試合だけ） ----------
SV_TOKYO = [("有明コロシアム", "有明コロシアム", "江東区有明"), ("有明アリーナ", "有明アリーナ", "江東区有明"),
            ("代々木競技場第一", "国立代々木競技場 第一体育館", "渋谷区神南"), ("代々木競技場第二", "国立代々木競技場 第二体育館", "渋谷区神南"),
            ("東京体育館", "東京体育館", "渋谷区千駄ケ谷"), ("大田区総合体育館", "大田区総合体育館", "大田区東蒲田"), ("EBARA WAVE", "EBARA WAVE アリーナおおた（大田区総合体育館）", "大田区東蒲田"),
            ("墨田区総合体育館", "墨田区総合体育館", "墨田区錦糸"), ("武蔵野の森", "武蔵野の森総合スポーツプラザ", "調布市西町"),
            ("TOYOTA ARENA TOKYO", "TOYOTA ARENA TOKYO", "江東区青海"), ("トヨタアリーナ東京", "TOYOTA ARENA TOKYO", "江東区青海"),
            ("立川立飛", "アリーナ立川立飛", "立川市泉町"), ("エスフォルタアリーナ八王子", "エスフォルタアリーナ八王子", "八王子市狭間町"),
            ("青山学院記念館", "青山学院記念館", "渋谷区渋谷"), ("駒沢", "駒沢オリンピック公園総合運動場体育館", "世田谷区駒沢公園"),
            ("日本武道館", "日本武道館", "千代田区北の丸公園"), ("東京武道館", "東京武道館", "足立区綾瀬"),
            ("両国国技館", "両国国技館", "墨田区横網"), ("町田市立総合体育館", "町田市立総合体育館", "町田市南成瀬"),
            ("府中市総合体育館", "府中市総合体育館", "府中市新町"), ("品川区総合体育館", "品川区総合体育館", "品川区北品川")]
SV_VENUES = set()
def svleague():
    out, seen = [], set()
    base = "https://www.svleague.jp/match/"
    season = TODAY.year if TODAY.month >= 7 else TODAY.year - 1
    for path, lg in (("sv/men", "SV男子"), ("sv/women", "SV女子"), ("svg/men", "GROWTH男子"), ("svg/women", "GROWTH女子")):
        for y, mo in months_ahead(3):
            if mo in (6, 7, 8, 9): continue
            q = f"{base}{path}/?s={season}&y={y}&m={mo}"
            days = sorted({int(x) for x in re.findall(r'id="div_day_(\d+)"', get(q, tries=2))})
            for dd in days:
                d = iso(y, mo, dd)
                if d < KEEP_FROM.isoformat(): continue
                h = get(f"{q}&d={dd}&mode=ajax", tries=2)
                for blk in re.split(r"<dt>", h)[1:]:
                    vm = re.search(r'<p class="reset">\s*<a[^>]*>(.*?)</a>', blk, re.S)
                    ven = nk(html.unescape(re.sub(r"<[^>]+>", "", vm[1]))) if vm else ""
                    SV_VENUES.add(ven)
                    hit = next((x for x in SV_TOKYO if x[0] in ven), None)
                    if not hit: continue
                    teams = [nk(html.unescape(t)) for t in re.findall(r'emblem\.png"*>\s*<b>(.*?)</b>', blk)]
                    if len(teams) < 2: continue
                    tm = re.search(r'GAME START\s*<em>\s*(\d{1,2}):(\d{2})', blk)
                    sec = re.sub(r"\s+", " ", nk(re.sub(r"<[^>]+>|\s+", " ", (re.search(r"<b>(.*?)</b>", blk, re.S) or [None, ""])[1])))
                    mid = re.search(r"/match/detail/(\d+)/", blk)
                    key = (d, lg, teams[0], teams[1])
                    if key in seen: continue
                    seen.add(key)
                    e = ev(d, f"バレー {lg} {teams[0]} vs {teams[1]}", hit[1], hit[2], hhmm(tm[1], tm[2]) if tm else "", "", "バレー",
                           "SVリーグ公式", f"https://www.svleague.jp/match/detail/{mid[1]}/" if mid else q)
                    e["sl"] = "試合開始"
                    if sec: e["t"] += f"（{sec}）"
                    out.append(e)
                if not LOCAL: time.sleep(0.4)
    log("svleague venues", sorted(SV_VENUES))
    return out


# ======================================================================
#  東京の主要ホテルの公式サイト（ディナーショー・宴会場のショーやコンサート）
#  ※ プリンスホテル（東京プリンス・パークタワー・新高輪）は自動の読み取りを拒否する仕組みがあるため使わない
#    （プリンスのディナーショーはチケットぴあで販売されるので、ぴあの分で入る）
#  ※ オークラ東京はディナーショーをぴあ・イープラスで販売しているので、そちらで入る
# ======================================================================
H_LABEL_D = re.compile(r"^■?(開催日時|イベント日時|開催日程|開催日|期日・時間|期日|日時|日程)■?$")
H_LABEL_V = re.compile(r"^■?(会場|開催場所|場所)■?$")
H_KEY = re.compile(r"ディナーショー|ディナー\s*[&＆]\s*(コンサート|ライブ|ショー)|Dinner\s*Show|ショー|コンサート|Concert|ライブ|Live|寄席|落語|トークショー|パーティ|Party|レビュー", re.I)
H_SKIP = re.compile(r"イルミネーション|装花|おせち|ケーキ|セール|バザール|フェア|ロビーコンサート|ロビー|ウエディング|宿泊プラン|賞味会|そばの会|縁日")

def h_dates(t):
    """「2026年12月24日（木）・25日（金）」「2026/12/22～25」「1月1日(金・祝)、2日(土)」などを日付のリストに"""
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"\([^)]*\)", "", t); t = re.sub(r"\d{1,2}:\d{2}(\s*[~～〜\-]\s*(\d{1,2}:\d{2})?)?", " ", t)
    out, y, m, last, rng = [], None, None, None, False
    def add(d):
        nonlocal last, rng
        if rng and last and last < d and (d - last).days <= 14:
            x = last + dt.timedelta(days=1)
            while x <= d: out.append(x); x += dt.timedelta(days=1)
        elif d not in out: out.append(d)
        last = d; rng = False
    for k in re.finditer(r"(\d{4})[年/.](\d{1,2})[月/.](\d{1,2})日?|(\d{1,2})[月/](\d{1,2})日?|([~～〜\-])|([・、,]|\s)|(\d{1,2})日?", t):
        try:
            if k[1]: y, m = int(k[1]), int(k[2]); add(dt.date(y, m, int(k[3])))
            elif k[4]:
                m = int(k[4]); yy = y or (TODAY.year + (1 if m < TODAY.month - 2 else 0)); y = yy; add(dt.date(yy, m, int(k[5])))
            elif k[6]: rng = True
            elif k[8] and y and m and last: add(dt.date(y, m, int(k[8])))
        except ValueError: pass
    return [d.isoformat() for d in out]

def h_title(page):
    m = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]*)"', page) or re.search(r'<meta[^>]+content="([^"]*)"[^>]+property="og:title"', page) \
        or re.search(r"<title>(.*?)</title>", page, re.S)
    t = html.unescape(m[1]).strip() if m else ""
    t = re.split(r"\s+\|\s+|｜|【第一ホテル東京】", t)[0].strip()
    q = re.search(r"「(.+)」", t)
    return re.sub(r"\s+", " ", q[1] if q else t).strip()

def h_times(win):
    w = unicodedata.normalize("NFKC", " ".join(win))
    s = re.search(r"(ショー|コンサート|イベントスタート|寄席|開演|ステージ|ライブ)\s*[/:]?\s*(\d{1,2}):(\d{2})", w)
    f = re.search(r"(ディナー|お食事|食事|ランチ)\s*[/:]?\s*(\d{1,2}):(\d{2})", w)
    o = re.search(r"(受付・開場|受付|開場)\s*[/:]?\s*(\d{1,2}):(\d{2})", w)
    return s, f, o

def h_detail(u, hotel, area, title=None):
    """ホテルのイベント詳細ページから、日付・会場・時刻を読む。出演者ごとに日付が分かれていれば1件ずつ"""
    page = get(u)
    if not page: return []
    L = lines(page); T = title or h_title(page)
    idx = [i for i, l in enumerate(L) if H_LABEL_D.match(l) and not (i + 1 < len(L) and H_LABEL_D.match(L[i + 1]))]
    out = []
    for n, i in enumerate(idx):
        nxt = idx[n + 1] if n + 1 < len(idx) else min(len(L), i + 40)
        ds = h_dates(" ".join(L[i + 1:i + 3]))
        if not ds: continue
        win = L[i + 1:nxt]
        room = ""
        for j in range(i + 1, nxt):
            if H_LABEL_V.match(L[j]):
                for x in L[j + 1:j + 5]:
                    if re.search(r"[階間]|ルーム|ホール|宴会場|チャペル|天空|ロビー|Room", x) and not re.match(r"^(受付|開場|料金)", x) and len(x) <= 40:
                        room = x; break
                break
        t = T
        # 1ページに出演者が何組かいるとき（ニューオータニのクリスマスディナー&コンサートなど）は、期日の前の行が出演者
        if len(idx) > 1 and i > 0 and len(L[i - 1]) <= 20 and not H_LABEL_D.match(L[i - 1]) and not re.search(r"情報|概要|日時|開催|イベント|公演|詳細", L[i - 1]): t = f"{L[i - 1]} {T}"
        s, f, o = h_times(win)
        for d in ds:
            e = ev(d, t, f"{hotel} {room}".strip()[:60], area, hhmm(s[2], s[3]) if s else (hhmm(f[2], f[3]) if f else ""), "",
                   "ディナーショー" if re.search(r"ディナー|Dinner|お食事|ビュッフェ|ランチ", t + " ".join(win[:12]), re.I) else "ホテルのイベント",
                   hotel + "（公式）", u)
            e["v"] = re.sub(r"\s+", " ", re.sub(r"[<＜][^>＞]*[>＞]|(?<=\s)(食事・ショー|食事|ショー)\s", " ", e["v"])).strip()
            if s: e["sl"] = s[1]
            elif f: e["sl"] = f[1]
            if o: e["o"] = hhmm(o[2], o[3]); e["ol"] = o[1].replace("受付・開場", "開場")
            e["w"] = u
            out.append(e)
        if len(idx) == 1 or (n == 0 and len(ds) > 1 and len(idx) > 1 and len(L[i - 1]) > 20): break
    # 同じ日に同じ題名が重なったら1つに
    seen, res = set(), []
    for e in out:
        k = (e["d"], e["t"])
        if k not in seen: seen.add(k); res.append(e)
    return res

def h_links(index, pat, base):
    page = get(index)
    if not page: return []
    L, H = lines_l(page, base)
    got = {}
    for l, h in zip(L, H):
        if h and re.search(pat, h) and h.rstrip("/") != index.rstrip("/"):
            got.setdefault(h, []).append(l)
    return [(h, " ".join(v)) for h, v in got.items()]

def hotel_site(index, pat, base, hotel, area):
    out = []
    for h, text in h_links(index, pat, base):
        if H_SKIP.search(text) or not H_KEY.search(text + " " + h.replace("_", " ").replace("-", " ").replace("dinnershow", "Dinner Show").replace("dinner show", "Dinner Show")): continue
        try: out += h_detail(h, hotel, area)
        except Exception as e: log("  hotel detail failed", h, e)
        if not LOCAL: time.sleep(1.5)
    return out

HOTELS = [
    ("https://www.newotani.co.jp/tokyo/event/", r"/tokyo/event/[^/]+/?$", "https://www.newotani.co.jp/", "ホテルニューオータニ（東京）", "千代田区紀尾井町"),
    ("https://www.imperialhotel.co.jp/tokyo/event", r"/tokyo/event/[^/?#]+$", "https://www.imperialhotel.co.jp/", "帝国ホテル 東京", "千代田区内幸町"),
    ("https://www.keioplaza.co.jp/event/", r"keioplaza\.co\.jp/event/[^/]+/?$", "https://www.keioplaza.co.jp/", "京王プラザホテル", "新宿区西新宿"),
    ("https://hotel-chinzanso-tokyo.jp/event/", r"/event/plan/[^/]+/?$", "https://hotel-chinzanso-tokyo.jp/", "ホテル椿山荘東京", "文京区関口"),
    ("https://www.tokyodome-hotels.co.jp/event/", r"tokyodome-hotels\.co\.jp/event/[^/]+/?$", "https://www.tokyodome-hotels.co.jp/", "東京ドームホテル", "文京区後楽"),
    ("https://www.hankyu-hotel.com/hotel/dh/dhtokyo/events", r"/hotel/dh/dhtokyo/events/[^/?#]+$", "https://www.hankyu-hotel.com/", "第一ホテル東京", "港区新橋"),
]
def hotels():
    out = []
    for index, pat, base, hotel, area in HOTELS:
        try:
            r = hotel_site(index, pat, base, hotel, area); log("  hotel", hotel, len(r)); out += r
        except Exception as e: log("  hotel failed", hotel, e)
    try:
        r = kaikan(); log("  hotel 東京會舘", len(r)); out += r
    except Exception as e: log("  hotel failed 東京會舘", e)
    # 2週間より長い催し（飾り付け・フェアなど）は外す
    return [e for e in out if e["d"] >= KEEP_FROM.isoformat()]

def kaikan():
    """東京會舘（丸の内）の公式ニュース（イベント）：ディナーショー・ディナーライブ。
    詳細ページは「月 日」「時 間」「会 場」の表。時間は「12：00～ 13：30 （お食事）」「13：30～ （ショー）」の形で、【Ａ】【Ｂ】の公演ごとに1件"""
    base = "https://www.kaikan.co.jp/"
    page = get(base + "news/event/")
    if not page: return []
    L, H = lines_l(page, base)
    links = list(dict.fromkeys(h for h in H if h and re.search(r"kaikan\.co\.jp/news/\d{8}_\d+\.html$", h)))
    out = []
    for u in links[:20]:
        try:
            pg = get(u)
            if not pg: continue
            m = re.search(r"<title>(.*?)</title>", pg, re.S)
            T = re.sub(r"\s+", " ", re.split(r"[|｜]", nk(html.unescape(m[1])))[0] if m else "").strip()
            T = re.sub(r"^\d{4}\.[\d.\-]+\s*", "", T).strip()
            if not re.search(r"Dinner|ディナー|ランチショー|Live|ライブ|コンサート|Concert|ショー|Show", T, re.I) or re.search(r"観劇|バイキング|フェア|クリスマス20", T): continue
            P = [nk(x) for x in lines(pg)]
            lab = lambda w: next((i for i, x in enumerate(P) if re.fullmatch(w, x)), None)
            i_d, i_t, i_v = lab(r"月\s*日"), lab(r"時\s*間"), lab(r"会\s*場")
            if i_d is None or i_t is None: continue
            ds = h_dates(re.sub(r"全\s*\d+\s*(公演|回)|\d+\s*(公演|回)", " ", P[i_d + 1]))
            if not ds: continue
            room = ""
            if i_v is not None:
                w = [x for x in P[i_v + 1:i_v + 4] if not re.fullmatch(r"料\s*金", x)]
                w = w[:w.index(next((x for x in w if re.fullmatch(r"料\s*金", x)), w[-1])) + 1] if w else []
                hall = next((x.strip("()（）") for x in w if "東京會舘" in x), "東京會舘 丸の内本舘")
                rm = next((x for x in w if "東京會舘" not in x and len(x) <= 20), "")
                room = f"{hall} {rm}".strip()
            j = lab(r"出\s*演")
            if len(re.sub(r"(?i)dinner|show|live|ディナー|ショー|ライブ|\s", "", T)) < 2 and j is not None: T = f"{T}（{P[j + 1]}）"
            ses, cur, food = [], "", ""
            for x in P[i_t + 1:(i_v if i_v and i_v > i_t else i_t + 12)]:
                g = re.match(r"^【(.)】", x)
                if g: cur = g[1]; food = ""
                f = re.search(r"(\d{1,2}):(\d{2})\s*~[^()]*\((お食事|食事|ランチ|ディナー)\)", x)
                if f: food = hhmm(f[1], f[2])
                s = re.search(r"(\d{1,2}):(\d{2})\s*~[^()]*\((ショー|ライブ|コンサート|Live|Show)\)", x, re.I)
                if s: ses.append((cur, hhmm(s[1], s[2]), s[3], food))
            if not ses: ses = [("", "", "", food)]
            cat = "ディナーショー" if re.search(r"Dinner|ディナー|お食事|ランチ", T + " ".join(P[i_t:i_t + 6]), re.I) else "ホテルのイベント"
            for d in ds:
                for cur, st, sl, fo in ses:
                    t = T + (f"（{cur}公演）" if len(ses) > 1 and cur else "")
                    e = ev(d, t, room or "東京會舘", "千代田区丸の内", st, "", cat, "東京會舘（公式）", u)
                    if st: e["sl"] = sl
                    if fo: e["o"] = fo; e["ol"] = "食事"
                    e["w"] = u
                    out.append(e)
        except Exception as ex: log("  kaikan detail failed", u, ex)
        if not LOCAL: time.sleep(1.5)
    return out


# ======================================================================
#  芸能人ディナーショー情報（hotelevent.info）：全国のホテルのディナーショーのまとめ。東京都内の分だけ使う
#  サイトマップの更新日で、変わったページだけ読み直す（1回に読む新しいページは120まで。1.5秒ずつ空ける）
# ======================================================================
TOKYO_WARDS = "千代田区 中央区 港区 新宿区 文京区 台東区 墨田区 江東区 品川区 目黒区 大田区 世田谷区 渋谷区 中野区 杉並区 豊島区 北区 荒川区 板橋区 練馬区 足立区 葛飾区 江戸川区".split()
def _hev_parse(u, page):
    L = lines(page); T = h_title(page)
    T = re.split(r"｜|\|", T)[0].strip()
    tags = " ".join(L[L.index("タグ") + 1:L.index("タグ") + 40]) if "タグ" in L else ""
    def block(lab):
        if lab not in L: return []
        i = L.index(lab); out = []
        for x in L[i + 1:i + 12]:
            if x in ("日程", "時間", "会場", "入場料", "料金", "主催者", "関連リンク", "出演者", "チケット") or x.startswith("※"): break
            out.append(x)
        return out
    venue = " ".join(block("会場"))[:60]
    tokyo = "東京都" in venue or any(w in tags.split(",") or (" " + w) in (" " + tags) for w in TOKYO_WARDS) \
        or re.search(r"東京(?!ベイ)|新宿|渋谷|六本木|銀座|赤坂|品川|高輪|台場|池袋|丸の内|日比谷|紀尾井町|椿山荘|帝国ホテル|ニューオータニ（東京）|京王プラザ|グランド ハイアット 東京", venue)
    if not tokyo or re.search(r"幕張|舞浜|千葉|横浜|浦安|大阪|名古屋|京都|神戸|宝塚|兵庫|尼崎|福岡|広島|呉|札幌|仙台|新潟|宇都宮|つくば|四日市", venue + " " + T): return []
    J = lambda t: re.sub(r"(\d{1,2})時(?!\d)", r"\1:00", re.sub(r"(\d{1,2})時(\d{1,2})分", r"\1:\2", unicodedata.normalize("NFKC", t)))
    times = [J(x) for x in block("時間")]
    rel = block("関連リンク"); off = next((x for x in rel if x.startswith("http")), "")
    out = []
    for line in block("日程"):
        ds = h_dates(line)
        if not ds: continue
        who = re.sub(r"^.*[)）]\s*", "", unicodedata.normalize("NFKC", line)).strip()
        who = "" if re.search(r"\d", who) or len(who) > 20 else who
        t = f"{who} {T}" if who and who not in T else T
        tl = next((x for x in times if who and who in x), " ".join(times))
        sm, fm, om = h_times([tl])
        if not sm: sm = re.search(r"(開演|開始)\s*(\d{1,2}):(\d{2})", tl)
        for d in ds:
            e = ev(d, t, venue, "", hhmm(sm[2], sm[3]) if sm else (hhmm(fm[2], fm[3]) if fm else ""), "", "ディナーショー",
                   "芸能人ディナーショー情報（hotelevent.info）", u)
            if sm: e["sl"] = sm[1]
            elif fm: e["sl"] = fm[1]
            if om: e["o"] = hhmm(om[2], om[3]); e["ol"] = om[1]
            e["w"] = off or u
            out.append(e)
    return out
def hotelevent(cache):
    sm = get("https://www.hotelevent.info/post-sitemap.xml")
    if not sm: log("  hotelevent: サイトマップを読めませんでした（前回分を使います）"); return []
    urls = re.findall(r"<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", sm)
    new, out = 0, []
    for u, lm in urls:
        if not re.search(r"20(2[6-9])", u) and not re.search(r"christmas|xmas|newyear", u): continue
        c = cache.get(u)
        if not c or c.get("lm") != lm:
            if new >= 120: continue
            page = get(u, tries=1); new += 1
            if not LOCAL: time.sleep(1.5)
            if not page: continue
            try: c = {"lm": lm, "ev": _hev_parse(u, page)}
            except Exception as e: log("  hotelevent parse failed", u, e); c = {"lm": lm, "ev": []}
            cache[u] = c
        out += c.get("ev", [])
    for u in [u for u in cache if u not in dict(urls)]: del cache[u]
    log("  hotelevent pages", len(urls), "new", new)
    return [e for e in out if e["d"] >= KEEP_FROM.isoformat()]


# ======================================================================
#  東京の大きな会場（アリーナ・競技場・球場・アイスリンク）：イープラスの会場ページ（会場ごとの公演一覧）
#  ※ イープラスで売る公演だけなので、公式日程（東京ドーム・有明アリーナ・各リーグなど）と合わせて使う
# ======================================================================
EPLUS_VENUES = [
    ("1020080", "日本武道館", "千代田区北の丸公園"),
    ("1500180", "国立代々木競技場 第一体育館", "渋谷区神南"),
    ("1500181", "国立代々木競技場 第二体育館", "渋谷区神南"),
    ("1510120", "東京体育館", "渋谷区千駄ヶ谷"),
    ("1300020", "両国国技館", "墨田区横網"),
    ("1350010", "有明コロシアム", "江東区有明"),
    ("1602690", "国立競技場（MUFGスタジアム）", "新宿区霞ヶ丘町"),
    ("1820030", "味の素スタジアム", "調布市西町"),
    ("1200020", "東京武道館", "足立区綾瀬"),
    ("1350080", "東京辰巳アイスアリーナ", "江東区辰巳"),
    ("1351460", "SGC HALL ARIAKE", "江東区有明"),
    ("1350850", "豊洲PIT", "江東区豊洲"),
    ("1504290", "LINE CUBE SHIBUYA（渋谷公会堂）", "渋谷区宇田川町"),
    ("1500080", "NHKホール", "渋谷区神南"),
    ("1061030", "EX THEATER ROPPONGI", "港区西麻布"),
    ("1530010", "恵比寿ザ・ガーデンホール", "目黒区三田"),
    ("1440080", "大田区総合体育館（EBARA WAVE アリーナおおた）", "大田区東蒲田"),
    ("1900320", "TACHIKAWA STAGE GARDEN（立川ステージガーデン）", "立川市緑町"),
    ("1070080", "サントリーホール 大ホール", "港区赤坂"),
    ("1630020", "東京オペラシティ コンサートホール", "新宿区西新宿"),
    ("1070330", "Billboard Live TOKYO（東京ミッドタウン）", "港区赤坂"),
    ("1500450", "LIQUIDROOM", "渋谷区東"),
    ("1500326", "Spotify O-EAST", "渋谷区道玄坂"),
    ("1540050", "昭和女子大学 人見記念講堂", "世田谷区太子堂"),
    ("1000890", "ヒューリックホール東京（有楽町マリオン）", "千代田区有楽町"),
    ("1640090", "なかのZERO 大ホール", "中野区中野"),
    ("1920150", "J:COMホール八王子", "八王子市子安町"),
    ("1830021", "府中の森芸術劇場 どりーむホール", "府中市浅間町"),
    ("1120060", "文京シビックホール 大ホール", "文京区春日"),
    ("1500170", "渋谷CLUB QUATTRO", "渋谷区宇田川町"),
    ("1440020", "大田区民ホール アプリコ 大ホール", "大田区蒲田"),    ("1510060", "新国立劇場 オペラパレス", "渋谷区本町"),
]
def eplus_venue(vid, venue, area):
    out = []
    for p in range(1, 4):
        u = f"https://eplus.jp/sf/venue/{vid}/events" + (f"/p{p}" if p > 1 else "")
        L, H = lines_l(get(u, tries=2), "https://eplus.jp/")
        n0 = len(out); i = 0
        while i < len(L) - 3:
            if not re.fullmatch(r"(20\d\d)/", L[i]) or not re.fullmatch(r"(\d{1,2})/(\d{1,2})\(.+?\)", L[i + 1]):
                i += 1; continue
            ds = []; k = i
            while k < len(L) - 1 and re.fullmatch(r"(20\d\d)/", L[k]) and re.fullmatch(r"(\d{1,2})/(\d{1,2})\(.+?\)", L[k + 1]):
                md = re.match(r"(\d{1,2})/(\d{1,2})", L[k + 1]); ds.append(iso(L[k][:4], md[1], md[2])); k += 2
            if k < len(L) and L[k] in ("先着", "抽選", "受付前", "受付中"): k += 1
            if k >= len(L): break
            title = L[k]; tl = L[k + 1] if k + 1 < len(L) else ""
            if re.fullmatch(r"(20\d\d)/", title): i = k; continue
            title = re.sub(r"^(先着|抽選)", "", title).strip()
            a = re.search(r"(開演|開始|試合開始|キックオフ|kick off|お食事)\s*[：:]\s*(\d{1,2}):(\d{2})", tl, re.I)
            o = re.search(r"(開場|開門|受付)\s*[：:]\s*(\d{1,2}):(\d{2})", tl)
            w = next((H[q] for q in range(i, k + 1) if H[q] and "/sf/detail/" in H[q]), "")
            # 1枚の通し券で何日もあるもの（期間中有効）は、始まりと終わりの日で1件
            if len(ds) == 2 and "期間中" in tl: ds = [d for d in ds[:1]]; e_end = iso(L[i + 2][:4], *re.match(r"(\d{1,2})/(\d{1,2})", L[i + 3]).groups())
            else: e_end = None
            for d in ds:
                if re.search(r"ワークショップ|撮影会|特典会|ホスピタリティ", title): continue
                e = ev(d, title, venue, area, hhmm(a[2], a[3]) if a else "", "",
                       "スポーツ" if re.search(r"試合|vs|VS|選手権|大会|リーグ|プロレス|ボクシング|K-1|格闘|サッカー|テニス|フィギュア|スケート|ホッケー", title + tl) else "",
                       "イープラス（会場ページ）", u.split("/p")[0] if "/p" in u[-4:] else u, e_end)
                if a and a[1] not in ("開演",): e["sl"] = "試合開始" if a[1].lower() in ("kick off", "キックオフ") else a[1]
                if o: e["o"] = hhmm(o[2], o[3]); e["ol"] = o[1]
                if w: e["w"] = w
                out.append(e)
            i = k + 1
        if len(out) == n0: break
        if not LOCAL: time.sleep(1.5)
    return out
def venues():
    out = []
    for vid, venue, area in EPLUS_VENUES:
        try:
            r = eplus_venue(vid, venue, area); log("  venue", venue, len(r)); out += r
        except Exception as e: log("  venue failed", venue, e)
        if not LOCAL: time.sleep(5)      # イープラスに負担をかけない（混むと503を返す）
    seen, res = set(), []
    for e in out:
        k = (e["d"], e["t"], e["s"], e["v"])
        if k not in seen and e["e"] >= KEEP_FROM.isoformat(): seen.add(k); res.append(e)
    # 2日通し券など時刻のない行は、同じ日・同じ公演の時刻つきの行があれば外す
    timed = {(e["d"], e["t"], e["v"]) for e in res if e["s"]}
    return [e for e in res if e["s"] or (e["d"], e["t"], e["v"]) not in timed]

# ======================================================================
#  TOYOTA ARENA TOKYO（公式）：月ごとのイベント一覧（?year=2027&month=1）。設営日・非公開の日は使わない
# ======================================================================
TAT = "TOYOTA ARENA TOKYO"
def tat_time(l):
    """1行から（開場の一覧, 開演の一覧）。「開場 16:30 開演 18:00」「16:30開場 ／ 17:30開演」「open 17:30 / start 19:00」「開場／開演 18:00 ／ 19:30」「TIPOFF：17:05」"""
    w = nk(l); T = r"(\d{1,2}:\d{2})"
    if m := re.search(r"開場\s*/\s*開演\s*:?\s*" + T + r"\s*/\s*" + T, w): o, s = [m[1]], [m[2]]
    elif re.search(r"^\s*" + T + r"\s*(開場|開演)", w): o, s = re.findall(T + r"\s*開場", w), re.findall(T + r"\s*開演", w)
    else:
        o = re.findall(r"(?:開場|open)\s*:?\s*" + T, w, re.I)
        s = re.findall(r"(?:開演|start|試合開始|TIP\s*OFF)\s*:?\s*" + T, w, re.I)
    return [hhmm(*x.split(":")) for x in o], [hhmm(*x.split(":")) for x in s]
def toyota_arena():
    base = "https://www.toyota-arena-tokyo.jp/events/"; out, seen = [], set()
    for y, m in months_ahead(5):
        L, H = lines_l(get(f"{base}?year={y}&month={m}", tries=2), base)
        idx = [i for i, l in enumerate(L) if re.fullmatch(r"20\d\d\.\d{1,2}\.\d{1,2}\(.\)", l)]
        for n, i in enumerate(idx):
            h = H[i]
            if "/events/" not in h: continue                       # 設営日・貸切などはリンクがない
            blk = [L[q] for q in range(i + 1, idx[n + 1] if n + 1 < len(idx) else len(L)) if H[q] == h]
            blk = [x for x in blk if x not in ("MAIN ARENA", "SUB ARENA", "PARK")]
            blk = [re.sub(r"[\u2e80-\u2fdf]", lambda m: nk(m[0]) or m[0], x) for x in blk]   # 部首の文字（⽥⿓⼤）をふつうの漢字に
            if not blk or re.search(r"設営日|撤去日|PRIVATE", blk[0]): continue
            t = blk[0]; d = iso(*re.match(r"(\d+)\.(\d+)\.(\d+)", L[i]).groups())
            if (d, t) in seen: continue
            seen.add((d, t))
            if "アーティスト：" in blk[:3]:
                k = blk.index("アーティスト："); a = blk[k + 1] if k + 1 < len(blk) else ""
                if a and len(a) <= 40 and nk(a).lower() not in nk(t).lower() and not re.search(r"\d:\d\d", a): t = f"{a} {t}"
            o, s = [], []; tl = ""
            for x in blk[1:]:
                o1, s1 = tat_time(x)
                if o1 or s1: o, s, tl = o1, s1, x; break
            c = "バスケ" if "B.LEAGUE" in t else "バレー" if re.search(r"V\.?LEAGUE", t) else "スポーツ" if re.search(r"BOXING|ボクシング|選手権|プロレス|バスケ|格闘|相撲", t) else ""
            e = ev(d, t, TAT, "江東区青海", s[0] if s else "", "開演 " + "・".join(s) if len(s) > 1 else "", c, "TOYOTA ARENA TOKYO", base)
            if s and re.search(r"TIP\s*OFF|試合開始", nk(tl), re.I): e["sl"] = "試合開始"
            if o: e["o"] = o[0]; e["ol"] = "開場"
            e["w"] = h; out.append(e)
        if not LOCAL: time.sleep(1.5)
    return out
def in_tat(e): return "toyotaarenatokyo" in re.sub(r"\s", "", nk(e.get("v", "")).lower())

# ======================================================================
#  レッツエンジョイ東京（ぐるなび）：ディナーのイベント一覧から、東京都内のディナーショー・ショー・コンサートだけ
# ======================================================================
# レッツエンジョイ東京の一覧：(分類のパス, 何ページ読むか, ショー・ライブの名前だけに絞るか, 分類名)
#   cat0106（グルメ・ホテルなど）はディナーショーなどだけを拾う。cat0314（音楽・ライブ・コンサート）は全部
ENJOY_LISTS = [("pref13/cat0106", 1, True, ""), ("pref13/cat0314", 8, False, "コンサート")]
def enjoytokyo():
    out = []
    for path, pages, only_show, cat in ENJOY_LISTS:
      for p in range(1, pages + 1):
        u = f"https://www.enjoytokyo.jp/event/list/{path}/" + (f"{p}/" if p > 1 else "")
        page = get(u, tries=2)
        if not page: break
        L, H = lines_l(page, "https://www.enjoytokyo.jp/")
        n0 = len(out)
        for i, (l, h) in enumerate(zip(L, H)):
            if not re.fullmatch(r"https://www\.enjoytokyo\.jp/event/\d+/", h or "") or (i > 0 and H[i - 1] == h): continue
            if i < 2 or L[i - 2] != "東京都": continue
            title = l; ward = L[i - 1] if L[i - 1].endswith(("区", "市", "町", "村")) else ""
            if only_show and not re.search(r"ディナーショー|ショー|コンサート|ライブ|LIVE|Live|寄席|落語|ディナー\s*[&＆]|ステージ|レビュー", title): continue
            if only_show and re.search(r"ブッフェ|ビュッフェ|アフタヌーン|ランチ\b|ケーキ|フェア", title) and not re.search(r"ショー|コンサート|ライブ", title): continue
            dlines = []; j = i + 1
            while j < len(L) and H[j] == h: dlines.append(L[j]); j += 1
            spot = L[j + 1] if j + 1 < len(L) and "/spot/" in (H[j + 1] or "") else (L[j] if j < len(L) and "/spot/" in (H[j] or "") else "")
            for dl in dlines:
                ds = h_dates(dl)
                if len(ds) > 14: continue
                who = re.search(r"[『「](.+?)[』」]", dl)
                t = f"{who[1]} {title}" if who and who[1] not in title else title
                for d in ds:
                    e = ev(d, t, spot or title, ward, "", "", "ディナーショー" if re.search(r"ディナー", title) else cat,
                           "レッツエンジョイ東京", h)
                    e["w"] = h; out.append(e)
        if len(out) == n0 and p > 1: break
        if not LOCAL: time.sleep(3)
    seen, res = set(), []
    for e in out:
        k = (e["d"], e["t"])
        if k not in seen and e["d"] >= KEEP_FROM.isoformat(): seen.add(k); res.append(e)
    return res

# ---------- バス比較なび「全国のディナーショー スケジュール」（情報提供：イープラス）。東京都の会場だけ ----------
#   robots.txt に Crawl-delay: 10 とあるので、1ページごとに10秒あける。会場が東京都かは会場のアクセスページの住所で見る（覚えておく）
BUS_BASE = "https://www.bushikaku.net"
def bushikaku(cache):
    out, venues = [], {}
    for p in range(1, 6):
        u = f"{BUS_BASE}/expedition/event/shows/209/" + (f"page-{p}/" if p > 1 else "")
        s = get(u, tries=2)
        if not s: break
        blks = re.split(r'<div class="expedition-concert__infobox">', s)[1:]
        if not blks: break
        for b in blks:
            m = re.search(r'__name__link" href="([^"]+)">(.*?)</a>', b, re.S)
            dd = re.search(r'__date__with-calendar[^"]*">(.*?)</p>', b, re.S)
            vm = re.search(r'会場：\s*</dt>\s*<dd[^>]*>(.*?)</dd>', b, re.S)
            if not (m and dd and vm): continue
            va = re.search(r'href="(/expedition/venue/access/(\d+)/)"', vm[1])
            v = nk(html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<span.*", "", vm[1], flags=re.S)))).strip()
            ds = h_dates(html.unescape(re.sub(r"<[^>]+>", " ", dd[1])))
            if not ds or len(ds) > 14: continue
            t = nk(html.unescape(re.sub(r"<[^>]+>", "", m[2])))
            if va: venues.setdefault(va[2], va[1])
            for d in ds:
                e = ev(d.isoformat() if hasattr(d, "isoformat") else d, t, v, "", "", "", "ディナーショー", "バス比較なび（情報提供：イープラス）", urljoin(BUS_BASE, m[1]))
                e["_vid"] = va[2] if va else ""; out.append(e)
        if f"page-{p + 1}/" not in s: break
        if not LOCAL: time.sleep(10)
    # 会場の住所（都道府県）。まだ分からない会場だけ読む
    for vid, path in venues.items():
        if ("v:" + vid) in cache: continue
        if not LOCAL: time.sleep(10)
        L = lines(get(urljoin(BUS_BASE, path), tries=2))
        pref = next((mm[1] for l in L for mm in [re.search(r"(東京都|北海道|(?:京都|大阪)府|.{2,3}県)", l)] if mm and re.search(r"住所|〒|[区市町村]", l)), "")
        if pref == "東京都":
            w = next((mm[1] for l in L for mm in [re.search(r"東京都\s*(\S+?[区市町村])", l)] if mm), "")
            pref = "東京都|" + w
        if L: cache["v:" + vid] = pref
    res, seen = [], set()
    for e in out:
        pref, _, ward = cache.get("v:" + e.pop("_vid", ""), "").partition("|")
        if pref != "東京都" or e["d"] < KEEP_FROM.isoformat(): continue
        e["a"] = ward
        k = (e["d"], e["t"], e["v"])
        if k not in seen: seen.add(k); res.append(e)
    return res

# ---- 同じ公演かどうか（題名の名前の部分が3文字以上重なるか）
H_COMMON = re.compile(r"クリスマス|christmas|xmas|ディナー|dinner|ショー|show|コンサート|concert|ライブ|live|イヤーエンド|ニューイヤー|year|end|new|presents|special|スペシャル|ランチ|ホテル|hotel|東京|tokyo|20\d\d|公演|追加|開催|記念|周年", re.I)
# ---------- 劇場・演舞場・ホールの公式サイト（各サイトを直接読む） ----------
TH_RNG = re.compile(r"(20\d\d)\s*[年/.]\s*(\d{1,2})\s*[月/.]\s*(\d{1,2})\s*日?\s*(?:\([^)]{0,8}\))?\s*(?:[~〜\-–]\s*(?:(20\d\d)\s*[年/.]\s*)?(?:(\d{1,2})\s*[月/.]\s*)?(\d{1,2})\s*日?)?")
TH_LBL = re.compile(r"(会場|日程|日時|公演日程|公演期間|公演詳細|詳細|詳細(はこちら|を見る)|チケット.*|.*発売.*|.*先行.*|公演中|上演中|ミュージカル|演劇|バレエ|オペラ|コンサート|音楽劇|ダンス|歌舞伎|伝統芸能|その他|公演演目|.*公演情報.*|\d{4}年\d{1,2}月公演.*|NEW|New|new|終了|販売中|好評発売中.*|予約受付中|当日券.*|【休演】.*|外部サイトへ移動します。|サイト|.{0,3})")
TH_SKIP = re.compile(r"発売|先行|販売|受付|払い?戻|募集|申込|申し込|締切|お知らせ|公開しました|^※")
TH_NG_T = re.compile(r"募集|ワークショップ|受講|講座|オーディション|レクチャー|見学")
def th_rng(l):
    """1行から（開始日, 終了日）。年が書いてある日付だけを使う"""
    m = TH_RNG.search(nk(l))
    if not m: return None
    y, mo, d = int(m[1]), int(m[2]), int(m[3])
    try:
        a = dt.date(y, mo, d)
        if m[6]:
            y2 = int(m[4] or y); mo2 = int(m[5] or mo); b = dt.date(y2, mo2, int(m[6]))
            if b < a: b = dt.date(y2 + 1, mo2, int(m[6]))
        else: b = a
    except ValueError: return None
    return a, b
def th_many(l):
    """「2026年4月22日(水)、6月24日(水)・25日…」のような飛び飛びの日付を全部"""
    s = nk(l); out = []; y = mo = None
    for m in re.finditer(r"(?:(20\d\d)\s*年\s*)?(?:(\d{1,2})\s*月\s*)?(\d{1,2})\s*日", s):
        if m[1]: y = int(m[1])
        if m[2]: mo = int(m[2])
        if y and mo:
            try: out.append(dt.date(y, mo, int(m[3])))
            except ValueError: pass
    return out
def th_time(s):
    s = nk(s)
    m = re.search(r"(午前|午後)\s*(\d{1,2})\s*時\s*(?:(\d{1,2})\s*分|半)?", s)
    if m:
        h = int(m[2]) + (12 if m[1] == "午後" and int(m[2]) < 12 else 0); mi = int(m[3] or (30 if "半" in m[0] else 0)); return hhmm(h, mi)
    m = re.search(r"(\d{1,2}):(\d{2})", s)
    return hhmm(*m.groups()) if m and int(m[1]) < 24 else ""
def th_title_ok(t):
    t = t.strip()
    return 2 <= len(t) <= 90 and not TH_LBL.fullmatch(t) and not th_rng(t) and not TH_SKIP.search(t) and not re.fullmatch(r"[\d\s年月日()~〜\-–・、,./:（）]+", t)
def th_list(url, venue, area, src, after=False, back=4, cat="舞台", place=None, many=False):
    """一覧ページの「題名／日付」の並びを読む。after=True は日付の後ろに題名がある形"""
    L = lines(get(url)); out = []
    for k, l in enumerate(L):
        if TH_SKIP.search(l) or len(l) > 120: continue
        r = th_rng(l)
        if not r: continue
        rest = TH_RNG.sub("", nk(l)); rest = re.sub(r"^(日程|日時|公演期間|会期)\s*[:：]?", "", rest).strip()
        if len(rest) > 25 and not many: continue          # 日付が主役の行だけ
        rng = [h for h in ([k + j for j in range(1, back + 1)] if after else [k - j for j in range(1, back + 1)]) if 0 <= h < len(L)]
        t = next((L[h] for h in rng if th_title_ok(L[h]) and nk(L[h]) not in nk(venue)), "")
        if not t or TH_NG_T.search(t): continue
        win = " ".join(x for x in (L[k + 1:k + 5] if not after else L[k + 2:k + 6]) if not TH_SKIP.search(x) and not th_rng(x))
        times = [th_time(x) for x in re.findall(r"(?:午前|午後)\s*\d{1,2}\s*時\s*(?:\d{1,2}\s*分|半)?|\d{1,2}:\d{2}\s*開演|開演\s*\d{1,2}:\d{2}", nk(win))]
        times = sorted({x for x in times if x})
        v = venue
        if place:
            pv = next((L[h] for h in range(k + 1, min(k + 4, len(L))) if re.search(place, L[h])), "")
            if pv: v = f"{venue} {pv}" if venue not in pv else pv
        ds = th_many(l) if many and not re.search(r"[~〜\-–]", nk(l)) else None
        spans = [(d, d) for d in ds] if ds and len(ds) > 1 else [r]
        for a, b in spans:
            if (b - a).days > 70: continue                    # 1年通しのシリーズなどは外す
            e = ev(a.isoformat(), t, v, area, times[0] if times else "", "開演 " + "・".join(times) if len(times) > 1 else "", cat, src, url, e=b.isoformat())
            out.append(e)
    seen, res = set(), []
    for e in out:
        if e["e"] < (TODAY - dt.timedelta(days=1)).isoformat() or e["d"] > (TODAY + dt.timedelta(days=200)).isoformat(): continue
        key = (e["d"], e["e"], re.sub(r"^[~〜～]|[~〜～]$", "", nk(e["t"])))
        if key not in seen: seen.add(key); res.append(e)
    return res
def bunka_kaikan():
    """東京文化会館：「2026年」「12月19日」「sat」「題名」の並び"""
    u = "https://www.t-bunka.jp/stage/"; L = lines(get(u)); out = []
    for k in range(len(L) - 3):
        if re.fullmatch(r"(20\d\d)\s*年", L[k]) and (m := re.fullmatch(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日", L[k + 1])):
            t = L[k + 3] if re.fullmatch(r"[a-zA-Z]{3}\.?", L[k + 2]) else L[k + 2]
            if not th_title_ok(t) or TH_NG_T.search(t): continue
            d = iso(L[k][:4], m[1], m[2])
            if d >= TODAY.isoformat(): out.append(ev(d, t, "東京文化会館", "台東区上野公園", "", "", "コンサート", "東京文化会館", u))
    return out
def meijiza():
    """明治座：トップの公演スライド（日付＋詳細ページ）。題名は詳細ページの<title>"""
    base = "https://www.meijiza.co.jp/"; s = get(base); out = []; seen = set()
    for m in re.finditer(r'<a href="(https://www\.meijiza\.co\.jp/info/20\d\d/[\w]+/)"[^>]*>.*?<span class="main-slider-caption">([^<]+)</span>', s, re.S):
        u, cap = m[1], html.unescape(m[2]).strip()
        if u in seen: continue
        seen.add(u); r = th_rng(cap)
        if not r or (r[1] - r[0]).days > 70 or r[1] < TODAY or r[0] > TODAY + dt.timedelta(days=200): continue
        p = get(u); tt = re.search(r"<title>(.*?)</title>", p, re.S)
        t = re.sub(r"\s*[-|｜]\s*明治座.*$", "", html.unescape(tt[1]).strip()) if tt else ""
        if not t: continue
        PL = lines(p); times = sorted({th_time(x) for x in PL if re.search(r"開演|^\d{1,2}:\d{2}\s*[~〜]?$|(午前|午後)\d", x) and th_time(x) and len(x) < 40})[:3]
        out.append(ev(r[0].isoformat(), t, "明治座", "中央区日本橋浜町", times[0] if times else "", "開演 " + "・".join(times) if len(times) > 1 else "", "舞台", "明治座", u, e=r[1].isoformat()))
        if re.search(r"【[^】]*" + re.escape(t[:8]) + r"[^】]*】[^<\n]{0,20}公演中止", html.unescape(s)): out[-1]["note"] = "公演中止（明治座のお知らせ）"
        if not LOCAL: time.sleep(1.5)
    return out
THEATERS = [  # (url, 会場名, 区と町名, 出典名, 読み方の指定)
    ("https://www.kabuki-bito.jp/theaters/kabukiza/", "歌舞伎座", "中央区銀座", "歌舞伎座（歌舞伎美人）", {}),
    ("https://www.shochiku.co.jp/play/theater/enbujyo/", "新橋演舞場", "中央区銀座", "新橋演舞場（松竹）", {}),
    ("https://www.nissaytheatre.or.jp/schedule/", "日生劇場", "千代田区有楽町", "日生劇場", {"after": True, "back": 2}),
    ("https://www.geigeki.jp/performance/", "東京芸術劇場", "豊島区西池袋", "東京芸術劇場", {"many": True, "place": r"ホール|シアター|劇場"}),
    ("https://www.sunshine-theatre.co.jp/", "サンシャイン劇場", "豊島区東池袋", "サンシャイン劇場", {}),
    ("https://www.setagaya-pt.jp/stage/", "世田谷パブリックシアター／シアタートラム", "世田谷区太子堂", "世田谷パブリックシアター", {}),
]
def th_vm(a, b):
    """会場名が同じか（「東京芸術劇場 シアターウエスト」と「東京芸術劇場シアターウエスト」、「Kanadevia Hall（旧…）」と「Kanadevia Hall」など）"""
    nz = lambda v: re.sub(r"[\s　・･()（）\[\]]", "", unicodedata.normalize("NFKC", v or "").lower())
    B = nz(b)
    return bool(B) and any(len(p) >= 3 and (p[:5] in B or B[:5] in p) for p in nz(a).split("／"))
def th_dup(e, x):
    """イープラスの e が、劇場公式の x と同じ公演か（同じ会場・期間内・名前が近い）"""
    return x["d"] <= e["d"] <= x["e"] and th_vm(x.get("v", ""), e.get("v", "")) and same_show(e["t"], x["t"])
def theaters():
    out = []
    for u, v, a, src, opt in THEATERS:
        try:
            r = th_list(u, v, a, src, **opt); log("  theater", v, len(r)); out += r
        except Exception as e: log("  theater NG", v, e)
        if not LOCAL: time.sleep(1.5)
    for fn in (bunka_kaikan, meijiza):
        try:
            r = fn(); log("  theater", fn.__name__, len(r)); out += r
        except Exception as e: log("  theater NG", fn.__name__, e)
    # 1日ずつ並んだ同じ公演（連日）は、つながっていれば1件にまとめる
    out.sort(key=lambda e: (e["v"], e["t"], e["s"], e["d"])); res = []
    for e in out:
        p = res[-1] if res else None
        if p and p["v"] == e["v"] and p["t"] == e["t"] and p["s"] == e["s"] and p["d"] == p["e"] != e["d"] == e["e"] and dt.date.fromisoformat(e["d"]) - dt.date.fromisoformat(p.get("_e", p["e"])) == dt.timedelta(days=1):
            p["_e"] = e["d"]; continue
        res.append(e)
    for e in res:
        if e.get("_e"): e["e"] = e.pop("_e")
    return res

def tkey(t): return re.sub(r"[^0-9a-z\u3040-\u30ff\u4e00-\u9fff]", "", H_COMMON.sub("", unicodedata.normalize("NFKC", t or "").lower()))
def same_show(a, b):
    a, b = tkey(a), tkey(b)
    if len(a) < 3 or len(b) < 3: return False
    return any(a[i:i + 3] in b for i in range(len(a) - 2))

# ---- ローチケのディナーショー：ローチケは自動取得を受け付けない（GitHubからは接続を切られる）ので、
#      人がページを見て書き写した data/ltike-dinner.json を使う。公演が2日なら1日ずつに分ける
#      プリンスホテル・ぴあなど自動で読めないところの公演は data/manual-dinner.json（公演ごとに情報元つき）
def ltike():
    out = []
    for fn, src0 in (("ltike-dinner.json", "ローチケ"), ("manual-dinner.json", "")):
        p = os.path.join(os.path.dirname(OUT), fn)
        if not os.path.exists(p): continue
        j = json.load(open(p, encoding="utf-8"))
        for x in j.get("events", []):
            d0 = dt.date.fromisoformat(x["d"]); d1 = dt.date.fromisoformat(x.get("e") or x["d"])
            while d0 <= d1:
                e = {"d": d0.isoformat(), "e": d0.isoformat(), "t": x["t"], "v": x.get("v", ""), "a": x.get("a", ""), "s": x.get("s", ""), "x": "",
                     "c": "ディナーショー", "src": x.get("src") or src0, "u": x.get("u") or j.get("source", "https://l-tike.com/"), "w": x.get("w", x.get("u", ""))}
                for k in ("sl", "o", "ol"):
                    if x.get(k): e[k] = x[k]
                out.append(e); d0 += dt.timedelta(days=1)
    return out

# ---- 重複の整理：同じ日・同じ場所・同じ開始時刻で、タイトルが同じ（片方がもう片方を含む）ものは同じ情報なので1件だけ残す ----
#      手入力や情報元さがしで足した分にも効くよう、読み込んだあと・書き出す前に必ず通す
def _dk_title(t):
    t = re.sub(r"<br\s*/?>", " ", unicodedata.normalize("NFKC", t or ""), flags=re.I).lower()
    t = re.sub(r"20\d\d", "", t)                      # 「2026」など年だけの違いは同じとみなす
    return re.sub(r"[^0-9a-z\u3040-\u30fa\u30fc-\u30ff\u4e00-\u9fff]", "", t)   # 「・」も外す
def _dk_venue(v): return re.sub(r"[^0-9a-z\u3040-\u30fa\u30fc-\u30ff\u4e00-\u9fff]", "", unicodedata.normalize("NFKC", v or "").lower())
def _dk_dice(a, b):
    A = {}; B = {}
    for i in range(len(a) - 1): A[a[i:i + 2]] = A.get(a[i:i + 2], 0) + 1
    for i in range(len(b) - 1): B[b[i:i + 2]] = B.get(b[i:i + 2], 0) + 1
    n = sum(A.values()) + sum(B.values())
    return 2 * sum(min(c, B.get(k, 0)) for k, c in A.items()) / n if n else 0
# 展示場・大きな複合会場・屋形船は、同じ時刻に別の催しが並ぶので、似ているだけではまとめない
_DK_MULTI = re.compile(r"ビッグサイト|幕張|フォーラム|屋形船|ホテル|マーケット")
def _dk_same(a, b, multi=False):
    if a == b: return bool(a)
    s, l = (a, b) if len(a) <= len(b) else (b, a)
    if len(s) >= 3 and s in l: return True
    return not multi and _dk_dice(a, b) >= 0.7
def _dk_score(e):
    st = e.get("st", "")
    return (2 if st in ("中止", "延期") else 0 if st == "掲載なし" else 1, sum(1 for v in e.values() if v not in ("", None, [], {})), len(e.get("t", "")))
def dedup_events(events):
    groups, out = {}, []
    for e in events:
        key = (e.get("d"), e.get("s", ""), _dk_venue(e.get("v")))
        L = groups.setdefault(key, [])
        tk = _dk_title(e.get("t"))
        multi = bool(_DK_MULTI.search(e.get("v", "") or "")) or e.get("k") in ("bigsight", "forum", "yakata", "walker")
        hit = next((g for g in L if _dk_same(g[0], tk, multi)), None)
        if hit is None: L.append([tk, len(out)]); out.append(e); continue
        keep = out[hit[1]]
        if _dk_score(e) > _dk_score(keep):            # 情報の多い方（中止・延期の印があればそちら）を残す
            for k, v in keep.items():
                if v not in ("", None) and not e.get(k) and k not in ("st", "od"): e[k] = v
            out[hit[1]] = e; hit[0] = tk if len(tk) > len(hit[0]) else hit[0]
        else:
            for k, v in e.items():
                if v not in ("", None) and not keep.get(k) and k not in ("st", "od"): keep[k] = v
    return out, len(events) - len(out)

def main():
    prev = {}
    if os.path.exists(OUT):
        try: prev = json.load(open(OUT, encoding="utf-8"))
        except Exception: prev = {}
    cache = prev.get("cache", {})
    wcache, ccache, pcache = cache.get("walker", {}), cache.get("cruise", {}), cache.get("pia", {})
    hcache = cache.get("hev", {})
    bcache = cache.get("bus", {})
    src = {}
    for name, fn in [("bigsight", bigsight), ("dome", lambda: dome_like("dome/event/schedule.html", "東京ドーム", "文京区後楽", "東京ドーム")),
                     ("hall", lambda: dome_like("hall/event", "後楽園ホール", "文京区後楽", "後楽園ホール")),
                     ("ariake", ariake), ("garden", garden), ("forum", forum),
                     ("zepp", zepp), ("bluenote", bluenote), ("bnplace", bluenote_place), ("budokan", budokan), ("keio", keio_arena), ("cotton", cottonclub), ("triphony", triphony), ("oikeiba", oi_keiba), ("takarazuka", takarazuka), ("boat_race", boatrace), ("tachikawa_keirin", tachikawa_keirin), ("keiokaku", keiokaku), ("yoyogi", yoyogi), ("ajista", ajista), ("operacity", operacity), ("jingu", jingu), ("shiki", shiki), ("dinner", dinner), ("pia", lambda: pia_all(pcache)), ("ltike", ltike), ("hotel", hotels), ("hev", lambda: hotelevent(hcache)), ("bus", lambda: bushikaku(bcache)), ("venue", venues), ("tat", toyota_arena), ("enjoy", enjoytokyo), ("theater", theaters), ("tdchall", lambda: dome_like("tdc-hall/event", "Kanadevia Hall（旧TOKYO DOME CITY HALL）", "文京区後楽", "Kanadevia Hall")), ("stage", stage), ("sports", sports),
                     ("jleague", jleague), ("npb", npb), ("rugby", league_one), ("bleague", bleague), ("svleague", svleague), ("sumo", sumo),
                     ("walker", lambda: walker(wcache)), ("cruise", lambda: cruise(ccache)),
                     ("port", port_calls), ("keisen", keisen), ("yakata", yakata), ("boat", boats)]:
        try:
            r = fn(); src[name] = r; log(name, len(r), r[:2])
        except Exception as e:
            import traceback; traceback.print_exc(); log(name, "FAILED", e)
    # 取得できなかった情報源は前回分を残す
    old = {}
    for e in prev.get("events", []): old.setdefault(e.get("k"), []).append(e)
    events = []
    # ぴあの公演が、ほかの情報源（イープラス・会場の公式サイトなど）と同じ日・同じ会場なら、ほかの方を残す
    vk = lambda v: re.sub(r"^(the|ザ・?|ホテル)", "", re.sub(r"[\s　・･]", "", unicodedata.normalize("NFKC", v or "")).lower().replace("hotel", "ホテル").replace("okura", "オークラ").replace("tokyo", "東京"))[:5]
    old_k = lambda pv, n: [e for e in pv.get("events", []) if e.get("k") == n]
    # ホテルの公式サイトにある公演は、イープラス・ぴあ・ローチケの同じ公演（同じ日・名前が重なる）を外して、公式の方を残す
    if src.get("hotel"):
        hd = {}
        for e in src["hotel"]: hd.setdefault(e["d"], []).append(e["t"])
        for n in ("dinner", "pia", "ltike"):
            if src.get(n): src[n] = [e for e in src[n] if not any(same_show(e["t"], t) for t in hd.get(e["d"], []))]
    # TOYOTA ARENA TOKYO：Bリーグ・SVリーグ公式にある日は、そちらの試合を残す。イープラスなどは会場公式と同じ日なら外す
    if src.get("tat"):
        lg = {e["d"] for n in ("bleague", "svleague") for e in (src.get(n) or old.get(n, [])) if in_tat(e)}
        src["tat"] = [e for e in src["tat"] if not (e["d"] in lg and e["c"] in ("バスケ", "バレー"))]
        td = {e["d"] for e in src["tat"]}
        for n in ("stage", "sports", "venue", "enjoy", "pia"):
            if src.get(n): src[n] = [e for e in src[n] if not (in_tat(e) and e["d"] in td)]
    off = {}
    for n in ("budokan", "keio", "triphony", "takarazuka", "yoyogi", "operacity"):
        for e in src.get(n) or []: off.setdefault(e["d"], []).append(e)
    if off:
        for n in ("stage", "sports", "enjoy", "walker", "pia", "jleague", "bleague", "svleague"):
            if src.get(n): src[n] = [e for e in src[n] if not any((vk(x["v"]) == vk(e.get("v", "")) or ("武道館" in x["v"] and "武道館" in e.get("v", "")) or ("京王アリーナ" in x["v"] and re.search(r"京王アリーナ|武蔵野の森", e.get("v", ""))) or ("代々木" in x["v"] and x["v"][-5:] in e.get("v", ""))) and (same_show(e["t"], x["t"]) or (e.get("s") and e["s"] == x.get("s"))) for x in off.get(e["d"], []))]
    # イープラスの会場ページ・レッツエンジョイ東京は、ほかの情報源に同じ日・同じ名前（または同じ会場の同じ時刻）の公演があれば外す
    for n in ("venue", "enjoy"):
        if not src.get(n): continue
        oth = {}
        for m, r in src.items():
            if m in ("venue", "enjoy") and m == n or not r: continue
            for e in r: oth.setdefault(e["d"], []).append(e)
        # 会場ページは会場が確かなので、名前の重なりは同じ会場のときだけ見る（TOUR・JAPAN などの語だけで別の会場の公演と取り違えないため）
        near = (lambda e, x: vk(x.get("v", "")) == vk(e["v"]) or th_vm(x.get("v", ""), e["v"]) or ("国技館" in x.get("v", "") and "国技館" in e["v"])) if n == "venue" else (lambda e, x: True)
        src[n] = [e for e in src[n] if not any((same_show(e["t"], x["t"]) and near(e, x)) or (e.get("s") and x.get("s") == e["s"] and vk(x.get("v", "")) == vk(e.get("v", ""))) for x in oth.get(e["d"], []))]
    # イープラスの舞台一覧は、劇場の公式サイトで取れた公演（同じ名前・その期間内）と重なれば外す
    if src.get("theater") and src.get("stage"):
        th = src["theater"]
        src["stage"] = [e for e in src["stage"] if not any(th_dup(e, x) for x in th)]
    if src.get("tdchall"):
        for n in ("stage", "sports", "venue", "enjoy"):
            if src.get(n): src[n] = [e for e in src[n] if not any(th_dup(e, x) for x in src["tdchall"])]
    # まとめサイト（hotelevent・バス比較なび）の公演は、ほかの情報源（ホテル公式・イープラス・ぴあ・手入力）に同じ日・同じ名前の公演があれば外す
    for mn, others in (("hev", ("hotel", "dinner", "pia", "ltike")), ("bus", ("hotel", "dinner", "pia", "ltike", "hev", "enjoy", "venue"))):
        if not src.get(mn): continue
        oth = {}
        for n in others:
            for e in (src.get(n) or old_k(prev, n)): oth.setdefault(e["d"], []).append(e["t"])
        src[mn] = [e for e in src[mn] if not any(same_show(e["t"], t) for t in oth.get(e["d"], []))]
    if src.get("pia") or src.get("ltike"):
        vk = lambda v: re.sub(r"^(the|ザ・?|ホテル)", "", re.sub(r"[\s　・･]", "", unicodedata.normalize("NFKC", v or "")).lower().replace("hotel", "ホテル").replace("okura", "オークラ").replace("tokyo", "東京"))[:5]
        have = {(e["d"], vk(e["v"])) for n, r in src.items() if n not in ("pia", "ltike", "hotel") and r for e in r}
        src["pia"] = [e for e in (src.get("pia") or []) if (e["d"], vk(e["v"])) not in have]
        # ローチケ（手入力）は、イープラス・ぴあなどに同じ日・同じ会場の公演がないものだけ足す
        # 東京ドーム（野球・コンサート）と東京ドームホテルを取り違えないよう、ディナーショー同士で、会場名を長めに比べる
        vk2 = lambda v: re.sub(r"^(the|ザ・?|ホテル)", "", re.sub(r"[\s　・･]", "", unicodedata.normalize("NFKC", v or "")).lower().replace("hotel", "ホテル").replace("okura", "オークラ").replace("tokyo", "東京"))[:6]
        isdn = lambda n, e: n in ("dinner", "pia") or "ディナー" in (e.get("c", "") + e.get("t", ""))
        dn = {(e["d"], vk2(e["v"])) for n, r in src.items() if n != "ltike" and r for e in r if isdn(n, e)}
        # 今回ぴあ・イープラスが読めなかったときのため、前回の分とも比べる
        dn |= {(e["d"], vk2(e.get("v", ""))) for e in prev.get("events", []) if e.get("k") != "ltike" and isdn(e.get("k"), e)}
        src["ltike"] = [e for e in (src.get("ltike") or []) if (e["d"], vk2(e["v"])) not in dn]
    # 港湾局の入港予定が取れたときは、客船ターミナルのお知らせ（同じ寄港の一部）は使わない
    if src.get("port"): src["cruise"] = []; old["cruise"] = []
    ORDER = ["bigsight", "dome", "hall", "ariake", "garden", "forum", "zepp", "dinner", "pia", "ltike", "hotel", "hev", "bus", "venue", "tat", "enjoy", "theater", "tdchall", "stage", "sports", "jleague", "npb", "rugby", "bleague", "svleague", "sumo", "walker", "cruise", "port", "keisen", "yakata", "boat"]
    # 一覧にない情報源（会場の公式サイトなど、あとから足したもの）も必ず出力に入れる
    ORDER += list(dict.fromkeys(n for n in list(src) + list(old) if n and n not in ORDER))   # 同じ名前を2回入れない
    for name in ORDER:
        r = src.get(name)
        if name == "ltike": r = r or []          # 手入力の一覧：前回分は使わない（重なりを外した結果が正）
        elif not r: r = old.get(name, [])
        elif name in ("walker", "cruise", "dinner", "pia", "hotel", "hev", "bus", "venue", "enjoy", "theater", "tdchall", "stage", "sports", "bleague", "svleague"):
            # 取得が不安定な情報源は、今回見つからなかった前回分も残す
            key = lambda e: (e.get("d"), e.get("t"), e.get("s"), e.get("v"))
            have = {key(e) for e in r}
            # 今回の取得範囲より先の日付（前回分）は残す。範囲内は今回の結果を正とする
            last = max((e["d"] for e in r), default="")
            r = r + [e for e in old.get(name, []) if key(e) not in have and (name in ("walker", "cruise") or e.get("d", "") > last)]
        for e in r: e["k"] = name; events.append(e)
    # ---- 中止・延期・日程変更：消さずに印を付けて残す ----
    STOP = re.compile(r"中止|延期|開催見合わせ|公演見合わせ|取りやめ|取り止め")
    for e in events:
        m = STOP.search(e.get("t", "") + " " + e.get("note", ""))
        if m: e["st"] = "延期" if "延期" in m[0] else "中止"
    today = TODAY.isoformat()
    nk = lambda e: (e.get("k"), e["d"], e["t"], e.get("s", ""), e.get("v", ""))
    tv = lambda e: (e.get("k"), re.sub(r"\s", "", e["t"]), re.sub(r"\s", "", e.get("v", "")))
    have = {nk(e) for e in events}
    by_tv = {}
    for e in events: by_tv.setdefault(tv(e), []).append(e)
    prev_tv = {}
    for o in prev.get("events", []): prev_tv.setdefault(tv(o), []).append(o)
    for o in prev.get("events", []):
        if o.get("e", o["d"]) < today or nk(o) in have: continue
        k = o.get("k")
        if k == "ltike": continue                   # 手入力の一覧は「掲載なし」にしない
        # ぴあの公演が、ほかの情報源と重なるので外しただけのときは「掲載なし」にしない
        if k == "pia" and any(x["d"] == o["d"] and vk(x.get("v", "")) == vk(o.get("v", "")) for x in events if x.get("k") != "pia"): continue
        # ホテルの公式サイトと重なるので外しただけのときも「掲載なし」にしない
        if k in ("dinner", "pia", "ltike") and any(x["d"] == o["d"] and same_show(x["t"], o["t"]) for x in events if x.get("k") == "hotel"): continue
        if k in ("venue", "enjoy") and any(x["d"] == o["d"] and same_show(x["t"], o["t"]) for x in events if x.get("k") != k): continue
        if k == "stage" and any(x.get("k") in ("theater", "tdchall") and th_dup(o, x) for x in events): continue
        if k in ("stage", "sports", "venue", "enjoy", "pia") and in_tat(o) and any(x["d"] == o["d"] for x in events if x.get("k") == "tat"): continue
        if k == "tat" and any(x["d"] == o["d"] and in_tat(x) for x in events if x.get("k") in ("bleague", "svleague")): continue
        if k in ("hev", "bus") and any(x["d"] == o["d"] and same_show(x["t"], o["t"]) for x in events if x.get("k") != k): continue
        if not src.get(k): continue                 # 今回その情報源が読めなかったときは、上で前回分をそのまま使っている
        same = by_tv.get(tv(o), [])
        olds = {x["d"] for x in prev_tv.get(tv(o), [])}
        moved = [x for x in same if x["d"] not in olds]
        if moved:                                   # 同じ名前・同じ会場で、前回なかった日付に変わった＝日程変更
            for x in moved:
                if not x.get("st"): x["st"] = "日程変更"; x["od"] = o.get("od") or o["d"]
            continue
        if o.get("st") in ("中止", "延期"): keep = dict(o)
        else: keep = dict(o); keep["st"] = "掲載なし"   # 情報元から消えた（中止かどうかは未確認）
        events.append(keep); have.add(nk(keep))
    # 前回付けた印は引き継ぐ
    pst = {nk(o): o for o in prev.get("events", []) if o.get("st")}
    for e in events:
        o = pst.get(nk(e))
        if o and not e.get("st") and o["st"] in ("中止", "延期", "日程変更"): e["st"] = o["st"]; e["od"] = o.get("od", "")
        if not e.get("od"): e.pop("od", None)
    # 東宝の「今月の上演時間」から終演の目安
    try: log("  toho endtimes", apply_endtimes(events, toho_endtimes()))
    except Exception as ex: log("  toho endtimes NG", ex)
    # 過去は1週間前まで（終了日で判定）
    events = [e for e in events if e["e"] >= KEEP_FROM.isoformat() and e["t"]]
    events, ndup = dedup_events(events); log("  dedup", ndup)
    events.sort(key=lambda e: (e["d"], e["s"] or "99", e["t"]))
    data = {"updated": dt.datetime.now(JST).isoformat(timespec="minutes"), "keepFrom": KEEP_FROM.isoformat(),
            "count": len(events), "events": events, "cache": {"walker": wcache, "cruise": ccache, "pia": pcache, "hev": hcache, "bus": bcache}}
    os.makedirs("data", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    # 日報との照合用に、過去のイベントも残す（約400日分）
    AR = "data/tokyo-events-archive.json"
    arc = {}
    if os.path.exists(AR):
        try: arc = {tuple(x["key"]): x["ev"] for x in json.load(open(AR, encoding="utf-8")).get("items", [])}
        except Exception: arc = {}
    for e in events:
        arc[(e.get("k"), e["d"], e["t"], e.get("s", ""), e.get("v", ""))] = {k: v for k, v in e.items() if k not in ("h",)}
    cut = (TODAY - dt.timedelta(days=400)).isoformat()
    items = [{"key": list(k), "ev": v} for k, v in sorted(arc.items(), key=lambda kv: (kv[1]["d"], kv[1]["t"])) if v["e"] >= cut]
    with open(AR, "w", encoding="utf-8") as f:
        json.dump({"updated": data["updated"], "count": len(items), "items": items}, f, ensure_ascii=False, separators=(",", ":"))
    log("total", len(events), {k: len(v) for k, v in src.items()})

if __name__ == "__main__" and sys.argv[1:2] == ["--dedup"]:
    # すでにある data/tokyo-events.json の重複だけを整理する（手入力・情報元さがしのあとに使う）
    j = json.load(open(OUT, encoding="utf-8")); j["events"], n = dedup_events(j["events"]); j["count"] = len(j["events"])
    with open(OUT, "w", encoding="utf-8") as f: json.dump(j, f, ensure_ascii=False, separators=(",", ":"))
    print("dedup", n); sys.exit(0)
if __name__ == "__main__":
    if os.environ.get("ONLY"):   # 動作確認用：指定した情報源だけを取得して表示する
        res = {}
        for n in os.environ["ONLY"].split(","):
            fn = {"bigsight": bigsight, "dome": lambda: dome_like("dome/event/schedule.html", "東京ドーム", "文京区後楽", "東京ドーム"),
                  "hall": lambda: dome_like("hall/event", "後楽園ホール", "文京区後楽", "後楽園ホール"), "ariake": ariake, "garden": garden, "forum": forum,
                  "zepp": zepp, "bluenote": bluenote, "bnplace": bluenote_place, "budokan": budokan, "keio": keio_arena, "cotton": cottonclub, "triphony": triphony, "oikeiba": oi_keiba, "takarazuka": takarazuka, "boat_race": boatrace, "tachikawa_keirin": tachikawa_keirin, "keiokaku": keiokaku, "yoyogi": yoyogi, "ajista": ajista, "operacity": operacity, "jingu": jingu, "shiki": shiki, "toho_tt": lambda: [{"d": "x", "t": json.dumps(r, ensure_ascii=False)} for r in toho_endtimes()], "hotel": hotels, "kaikan": kaikan, "bus": lambda: bushikaku({}), "enjoy": enjoytokyo, "venue": venues, "tat": toyota_arena, "dinner": dinner, "pia": lambda: pia_all({}), "walker": lambda: walker({}), "jleague": jleague, "npb": npb, "rugby": league_one, "bleague": bleague, "svleague": svleague, "sumo": sumo, "port": port_calls, "keisen": keisen, "yakata": yakata, "boat": boats, "cruise": lambda: cruise({})}[n]
            try: res[n] = fn()
            except Exception as e:
                import traceback; traceback.print_exc(); res[n] = str(e)
            log(n, len(res[n]) if isinstance(res[n], list) else res[n])
        if SV_VENUES: res["_sv_venues"] = sorted(SV_VENUES)
        os.makedirs("probe", exist_ok=True)
        json.dump(res, open("probe/only.json", "w"), ensure_ascii=False, indent=1)
    else:
        main()

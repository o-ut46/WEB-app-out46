"""一時的な調査用：クルーズ関係サイトのHTMLを保存する"""
import os, re, time, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1", "Accept-Language": "ja"}
URLS = ["https://www.tptc.co.jp/terminal/guide", "https://www.tptc.co.jp/terminal/guide/arrival",
 "https://www.yakatabune-tsurishin.com/schedule/index/202612", "https://www.yakatabune-tsurishin.com/schedule/index/202701",
 "https://www.suijobus.co.jp/event_cru/2021-sumida-river-winter-illuminations-2/",
 "https://www.tokyo-park.or.jp/water/waterbus/event/waterbus_event_18.html",
 "https://www.urbanlaunch.net/wp-content/uploads/2026/11/schedule_daily_view.html"]
os.makedirs("probe", exist_ok=True)
def get(u, data=None, extra=None):
    h = dict(UA); h.update(extra or {})
    try:
        with urllib.request.urlopen(urllib.request.Request(u, data=data, headers=h), timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except Exception as e:
        return str(e), ""
idx = []
for u in URLS:
    st, h = get(u); fn = re.sub(r"[^A-Za-z0-9]+", "_", u)[:140] + ".html"
    open(os.path.join("probe", fn), "w").write(h); idx.append(f"{st}\t{len(h)}\t{u}"); time.sleep(1)
# 晴海屋の乗合カレンダー（WordPressのXO Event Calendar）
for ym in ["2026-12", "2027-01"]:
    y, m = ym.split("-")
    for body in [{"action": "xo_event_calendar_month", "id": "xo-event-calendar-1", "month": f"{y}-{int(m)}", "event": "true", "categories": "", "holidays": "", "prev": "-1", "next": "-1", "start_of_week": "0", "months": "1", "navigation": "true", "title_format": "", "is_locale": "true", "columns": "1", "base_month": ""}]:
        st, h = get("https://www.harumiya.co.jp/wp/wp-admin/admin-ajax.php", urllib.parse.urlencode(body).encode(), {"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", "X-Requested-With": "XMLHttpRequest", "Referer": "https://www.harumiya.co.jp/yakatafune/passenger/schedule/"})
        open(f"probe/harumiya_{ym}.html", "w").write(h); idx.append(f"{st}\t{len(h)}\tharumiya ajax {ym}")
open("probe/_index.txt", "w").write("\n".join(idx)); print("\n".join(idx))

# 一時的：船宿が公開しているGoogleカレンダー（乗合船スケジュール）の中身を確認する
import os, time, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1", "Accept-Language": "ja"}
C = {"amisei": "calendar@amisei.com", "nakakin1": "11qsfne7rfprehg14rnaft8svk@group.calendar.google.com",
     "nakakin2": "3j1ap0il9cguulme6b17mgmu8c@group.calendar.google.com", "nakakin3": "17gu1323ctpb99bi81ldt1hu5o@group.calendar.google.com"}
U = {k: "https://calendar.google.com/calendar/ical/" + urllib.parse.quote(v) + "/public/basic.ics" for k, v in C.items()}
U["gcal_robots"] = "https://calendar.google.com/robots.txt"; U["amisei_calhtml"] = "https://amisei.com/calendar.html"
os.makedirs("probe", exist_ok=True)
for k, u in U.items():
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40) as r:
            open(f"probe/{k}.txt", "wb").write(r.read()); print(k, "ok")
    except Exception as e: print(k, e); open(f"probe/{k}.err", "w").write(str(e))
    time.sleep(1)

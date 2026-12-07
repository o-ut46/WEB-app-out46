# 一時的：候補ページの生HTMLを保存する
import os, time, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1", "Accept-Language": "ja"}
U = {"miuraya": "https://www.funayado-miuraya.co.jp/noriai/noriai.php", "tanakaya": "https://www.tanakaya.net/reserve/noriai.html",
     "amisei": "https://amisei.com/schedule/", "nakakin": "https://nakakin.com/passenger/", "mizuha": "http://www.funaasobi-mizuha.jp/calendar/",
     "zeal": "https://www.zeal.ne.jp/activity/", "miuraya_robots": "https://www.funayado-miuraya.co.jp/robots.txt", "nakakin_robots": "https://nakakin.com/robots.txt",
     "amisei_robots": "https://amisei.com/robots.txt", "tanakaya_robots": "https://www.tanakaya.net/robots.txt"}
os.makedirs("probe", exist_ok=True)
for k, u in U.items():
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40) as r:
            open(f"probe/{k}.html", "wb").write(r.read()); print(k, "ok")
    except Exception as e: print(k, e)
    time.sleep(1)

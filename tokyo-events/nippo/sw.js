/* かいタクマップ Service Worker (PWA)
   - 本体（index.html）と天気・イベントのデータは「ネットワーク優先」：つながっていれば毎回新しいものを使い、圏外のときだけ保存しておいたものを使う
     （本体を更新しても、ここの日付を書き換えなくても新しい版が出る）
   - アイコンなど変わらないものは「キャッシュ優先」 */
const CACHE = "out-nippo-v20261213p";
const STATIC = "kaitaku-static";   // 版をまたいで残す（地図・過去の天気）
const SHELL = ["./", "index.html", "map.html", "cal-data.js", "ev-data.js"];
self.addEventListener("install", e => {
  // 1つ取れなくても全体を失敗させない
  e.waitUntil(caches.open(CACHE).then(c => Promise.all(SHELL.map(u => c.add(u).catch(() => {})))).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  // ダウンロードした詳しい地図（kaitaku-tiles）は消さない
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE && k !== "kaitaku-tiles" && k !== STATIC).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
const put = (req, res) => { if (res && res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); } return res; };
self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  // 詳しい地図：保存した地理院タイルがあればそれを返す（通信なしでも見られる）。なければふつうに取りに行く
  if (url.hostname === "cyberjapandata.gsi.go.jp") {
    e.respondWith(caches.open("kaitaku-tiles").then(c => c.match(req.url)).then(hit => hit || fetch(req)));
    return;
  }
  // 詳しい地図の部品（Leaflet）は一度取ったら端末に置いておく
  if (url.hostname === "unpkg.com" && url.pathname.startsWith("/leaflet@")) {
    e.respondWith(caches.open("kaitaku-tiles").then(c => c.match(req.url).then(hit => hit || fetch(req).then(res => { if (res && (res.ok || res.type === "opaque")) c.put(req.url, res.clone()); return res; }))));
    return;
  }
  if (url.origin !== self.location.origin) return;            // CDN等は対象外
  if (!url.pathname.includes("/tokyo-events/nippo/") && !/\/data\/(nippo-calendar|tokyo-events)\.json$/.test(url.pathname)) return; // ほかのアプリは触らない
  if (/\.(png|webmanifest)$/.test(url.pathname)) return;     // アイコンとmanifestは端末に直接取らせる（ホーム画面のアイコン用）
  // 変わらない大きなデータ（全国の地図 jp-NN.js・過去の年の天気 wx-YYYY.js ?v=…）は一度取ったら端末から出す（版が変わればURLが変わる）
  if (/\/(jp-[0-9a-z]+|wx-\d{4})\.js$/.test(url.pathname) && url.search) {
    e.respondWith(caches.open(STATIC).then(c => c.match(req.url).then(hit => hit || fetch(req).then(res => { if (res && res.ok) c.put(req.url, res.clone()); return res; }))));
    return;
  }
  // 本体（index.html）の代わりを出してよいのは、本体を開くときだけ。地図（map.html）などの中に本体が入らないように
  const isApp = url.pathname.endsWith("/") || /\/index\.html$/.test(url.pathname);
  const fresh = req.mode === "navigate" || /\.(html|js|json)$/.test(url.pathname) || url.pathname.endsWith("/");
  if (fresh) {
    // 本体やその日のデータはネットワーク優先。ただし電波が弱くて3秒待っても来なければ、端末に置いてある分ですぐ表示する
    e.respondWith(new Promise(resolve => {
      let done = false;
      const fromCache = () => caches.match(req, {ignoreSearch: true}).then(h => h || (req.mode === "navigate" && isApp ? caches.match("index.html") : null));
      const t = setTimeout(() => fromCache().then(h => { if (h && !done) { done = true; resolve(h); } }), 3000);
      fetch(req).then(res => { put(req, res); if (!done) { done = true; clearTimeout(t); resolve(res); } })
        .catch(() => fromCache().then(h => { if (!done) { done = true; clearTimeout(t); resolve(h || Response.error()); } }));
    }));
    return;
  }
  e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(res => put(req, res))));
});
// 速報の通知を押したら、開いているアプリを前に出す（なければ開く）
self.addEventListener("notificationclick", e => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(cs => {
    for (const c of cs) if (c.url.includes("/tokyo-events/nippo/") && "focus" in c) return c.focus();
    return self.clients.openWindow("./");
  }));
});

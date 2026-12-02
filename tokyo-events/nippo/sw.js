/* かいたくマップ Service Worker (PWA)
   - 本体（index.html）と天気・イベントのデータは「ネットワーク優先」：つながっていれば毎回新しいものを使い、圏外のときだけ保存しておいたものを使う
     （本体を更新しても、ここの日付を書き換えなくても新しい版が出る）
   - アイコンなど変わらないものは「キャッシュ優先」 */
const CACHE = "out-nippo-v20261202q";
const SHELL = ["./", "index.html", "manifest.webmanifest", "cal-data.js", "ev-data.js"];
self.addEventListener("install", e => {
  // 1つ取れなくても全体を失敗させない
  e.waitUntil(caches.open(CACHE).then(c => Promise.all(SHELL.map(u => c.add(u).catch(() => {})))).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
const put = (req, res) => { if (res && res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); } return res; };
self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;            // CDN等は対象外
  if (!url.pathname.includes("/tokyo-events/nippo/") && !/\/data\/(nippo-calendar|tokyo-events)\.json$/.test(url.pathname)) return; // ほかのアプリは触らない
  if (/\.(png|webmanifest)$/.test(url.pathname)) return;     // アイコンとmanifestは端末に直接取らせる（ホーム画面のアイコン用）
  const fresh = req.mode === "navigate" || /\.(html|js|json)$/.test(url.pathname) || url.pathname.endsWith("/");
  if (fresh) {
    e.respondWith(fetch(req).then(res => put(req, res)).catch(() => caches.match(req, {ignoreSearch: true}).then(h => h || (req.mode === "navigate" ? caches.match("index.html") : Response.error()))));
    return;
  }
  e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(res => put(req, res))));
});

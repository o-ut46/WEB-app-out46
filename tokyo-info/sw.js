/* かいタク役立ち情報 Service Worker：速報を携帯の通知に出すためだけのもの（キャッシュはしない） */
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("notificationclick", e => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(cs => {
    for (const c of cs) if (c.url.includes("/tokyo-info/") && "focus" in c) return c.focus();
    return self.clients.openWindow("./");
  }));
});

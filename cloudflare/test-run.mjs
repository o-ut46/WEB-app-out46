// 中継のプログラムを、Cloudflareに置く前にGitHub上で本物のサイト相手に試す
import fs from "node:fs";
const store = new Map();
globalThis.caches = { default: { match: async k => store.get(k.url), put: async (k, r) => { store.set(k.url, r); } } };
const w = (await import(new URL("./worker.js", import.meta.url))).default;
const ctx = { waitUntil: p => p };
fs.mkdirSync("probe", { recursive: true });
for (const k of ["", "hnd", "train"]) {
  const t0 = Date.now();
  const r = await w.fetch(new Request(`https://x.example/${k}`), {}, ctx);
  const body = await r.text();
  fs.writeFileSync(`probe/cf-${k || "root"}.json`, body);
  console.log(k || "root", r.status, r.headers.get("access-control-allow-origin"), body.length, (Date.now() - t0) + "ms");
}

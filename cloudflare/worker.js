// かいタクマップの中継（Cloudflare Workers）
// アプリが開いたとき・「↻ 更新」を押したときに、その場で
//   /hnd   … 羽田空港の到着便（羽田空港旅客ターミナル公式サイトのフライト情報）
//   /train … 関東の電車の運行情報（Yahoo!路線情報／情報提供：レスキューナウ）
//   /mcp   … 上の2つを、Claudeの「コネクタ」として返す入口（マッキー版から使う）
//   /loc   … GitHub版のGPSの現在地を、合言葉（共有コード）ごとに預かる（KVの「LOC」が必要。6時間で消える）
//   /sync  … 日報と設定（同期コード）を共有コードごとに預かり、GitHub版とマッキー版で自動で受け渡す（KVの「LOC」）
//   /info  … 「かいタク役立ち情報」に、招待コード（1コード1台）を確かめてから、イベント・羽田・電車を返す（KVの「LOC」）
//   /admin … 招待コードの発行・停止・端末のやり直し（かいタクマップGitHub版の設定から、管理キーを持つ人だけ）
// を取りに行き、アプリ用の形にして返す。同じ内容は60秒間使い回す（相手のサイトに負担をかけないため）。
const VERSION = "2026-12-13g";
const UA = "Mozilla/5.0 (kaitaku-map relay; personal use)";
const CACHE_SEC = 60;
const ROUTES_URL = "https://raw.githubusercontent.com/o-ut46/WEB-app-out46/main/data/hnd-routes.json";

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type, Accept, Authorization, Mcp-Session-Id, Mcp-Protocol-Version",
      "Access-Control-Expose-Headers": "Mcp-Session-Id" };
    if (request.method === "OPTIONS") return new Response(null, { headers: cors });
    const kind = url.pathname.replace(/\/+$/, "").split("/").pop();
    if (kind === "mcp") return mcp(request, ctx, cors, env);
    if (kind === "loc") return locPost(request, env, cors);
    if (kind === "sync") return syncHttp(request, env, cors, url);
    if (kind === "info") return infoHttp(request, env, ctx, cors);
    if (kind === "admin") return adminHttp(request, env, cors);
    if (!["hnd", "train"].includes(kind))
      return json({ ok: true, app: "kaitaku-map relay", version: VERSION, paths: ["/hnd", "/train", "/mcp", "/loc", "/sync", "/info", "/admin"], loc: !!(env && env.LOC) }, cors, 0);
    try {
      const { res } = await getData(kind, url.searchParams.get("fresh") === "1", ctx);
      const r = new Response(res.body, res); Object.entries(cors).forEach(([k, v]) => r.headers.set(k, v)); return r;
    } catch (e) {
      return json({ error: String(e && e.message || e) }, cors, 0, 502);
    }
  },
};

// 取ってきた内容を60秒使い回す（相手のサイトに負担をかけないため）
async function getData(kind, fresh, ctx) {
  const cache = caches.default;
  const key = new Request(`https://relay.local/${kind}`);
  if (!fresh) { const hit = await cache.match(key); if (hit) return { res: hit, data: null }; }
  const data = kind === "hnd" ? await haneda() : await trains();
  const res = json(data, {}, CACHE_SEC);
  ctx.waitUntil(cache.put(key, res.clone()));
  return { res, data };
}
async function getJson(kind, ctx) {
  const { res, data } = await getData(kind, false, ctx);
  return data || await res.clone().json();
}

// ---------- コネクタ（MCP）の入口：/mcp ----------
// Claude に「コネクタ」として登録すると、マッキー版（Claudeのページ）から羽田・電車の最新を直接取れる。
// 読むだけの道具だけを出す。ログインは不要。現在地は、共有コードを知っている人だけが読める。
const TOOLS = [
  { name: "haneda_arrivals", title: "羽田空港の到着便",
    description: "羽田空港旅客ターミナル公式サイトのフライト情報から、羽田空港の国内線・国際線の到着便（予定・見込み・到着済み・遅れ・欠航、乗客数の目安）を返す。",
    inputSchema: { type: "object", properties: {}, additionalProperties: false },
    annotations: { readOnlyHint: true, openWorldHint: true } },
  { name: "train_status", title: "関東の電車の運行情報",
    description: "Yahoo!路線情報（情報提供：レスキューナウ）から、関東の電車の運行情報（遅延・運転見合わせなど）を返す。",
    inputSchema: { type: "object", properties: {}, additionalProperties: false },
    annotations: { readOnlyHint: true, openWorldHint: true } },
  { name: "my_location", title: "GitHub版の現在地",
    description: "かいタクマップのGitHub版が送った、最新のGPSの現在地（緯度・経度・精度・向き・時刻）を、共有コードで返す。",
    inputSchema: { type: "object", properties: { code: { type: "string", description: "共有コード（16文字以上）" } }, required: ["code"], additionalProperties: false },
    annotations: { readOnlyHint: true, openWorldHint: false } },
  { name: "sync_get", title: "預けた日報を読む",
    description: "かいタクマップの日報と設定（同期コード）を、共有コードで読む。since（前回読んだ時刻）より新しいものがなければ、新しいものはないと返す。",
    inputSchema: { type: "object", properties: { code: { type: "string" }, since: { type: "string" } }, required: ["code"], additionalProperties: false },
    annotations: { readOnlyHint: true, openWorldHint: false } },
  { name: "sync_put", title: "日報を預ける",
    description: "かいタクマップの日報と設定（同期コード）を、共有コードで預ける（前のものと置き換え）。",
    inputSchema: { type: "object", properties: { code: { type: "string" }, payload: { type: "string" }, at: { type: "string" }, from: { type: "string" } }, required: ["code", "payload", "at"], additionalProperties: false },
    annotations: { readOnlyHint: false, destructiveHint: false, idempotentHint: true, openWorldHint: false } },
];
// 日報と設定（同期コードの文字）を、共有コードごとに預かる。いちばん新しいもの1つだけを置く
const SYNC_MAX = 20 * 1024 * 1024;
async function syncPut(env, b) {
  if (!env || !env.LOC) throw new Error("KVの「LOC」がつながっていません（Cloudflareの設定）");
  if (!codeOk(b.code)) throw new Error("共有コードが正しくありません");
  if (typeof b.payload !== "string" || !b.payload.startsWith("KTMSYNC")) throw new Error("同期コードの形が違います");
  if (b.payload.length > SYNC_MAX) throw new Error("大きすぎます");
  const at = typeof b.at === "string" ? b.at.slice(0, 40) : new Date().toISOString();
  const cur = await env.LOC.get("syncat:" + b.code);
  if (cur && cur > at) return { ok: true, skipped: true, at: cur };       // もっと新しいものがあるときは置き換えない
  await env.LOC.put("sync:" + b.code, JSON.stringify({ at, from: String(b.from || "").slice(0, 20), payload: b.payload }));
  await env.LOC.put("syncat:" + b.code, at);
  return { ok: true, at };
}
async function syncGet(env, code, since) {
  if (!env || !env.LOC) throw new Error("KVの「LOC」がつながっていません（Cloudflareの設定）");
  if (!codeOk(code)) throw new Error("共有コードが正しくありません");
  const at = await env.LOC.get("syncat:" + code);
  if (!at) return { found: false };
  if (since && at <= since) return { found: true, fresh: false, at };
  const v = JSON.parse(await env.LOC.get("sync:" + code) || "null");
  if (!v) return { found: false };
  return { found: true, fresh: true, ...v };
}
async function syncHttp(request, env, cors, url) {
  try {
    if (request.method === "POST") { const b = await request.json(); return json(await syncPut(env, b), cors, 0); }
    return json(await syncGet(env, url.searchParams.get("code"), url.searchParams.get("since") || ""), cors, 0);
  } catch (e) { return json({ error: String(e && e.message || e) }, cors, 0, 400); }
}
// ---------- かいタク役立ち情報：招待コード（1コード1台） ----------
// KV「inv:<コード>」に {name, dev, ua, made, bound, last, stop} を置く。最初に使った端末の番号（dev）を覚え、ほかの端末では返さない
const INV_ABC = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";   // 0/O・1/I など、見間違えやすい文字は使わない
const invNorm = c => String(c || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
const invOk = c => /^[A-Z0-9]{10}$/.test(c);
const devOk = d => typeof d === "string" && /^[A-Za-z0-9_-]{16,64}$/.test(d);
const invShow = c => c.slice(0, 5) + "-" + c.slice(5);
function invMake() { const b = crypto.getRandomValues(new Uint8Array(10)); return [...b].map(x => INV_ABC[x % 32]).join(""); }
function uaKind(ua) { ua = ua || ""; return /iPad/.test(ua) ? "iPad" : /iPhone/.test(ua) ? "iPhone" : /Android/.test(ua) ? "Android" : /Macintosh/.test(ua) ? "Mac/iPad" : /Windows/.test(ua) ? "Windows" : "その他"; }
async function infoHttp(request, env, ctx, cors) {
  const no = (error, msg, st) => json({ error, msg }, cors, 0, st || 403);
  if (!env || !env.LOC) return no("setup", "中継の準備ができていません", 501);
  if (request.method !== "POST") return no("method", "POSTで送ってください", 405);
  let b; try { b = await request.json(); } catch (e) { return no("form", "形式が違います", 400); }
  const code = invNorm(b.code);
  if (!invOk(code) || !devOk(b.dev)) return no("code", "招待コードが正しくありません");
  const rec = JSON.parse(await env.LOC.get("inv:" + code) || "null");
  if (!rec) return no("code", "招待コードが正しくありません");
  if (rec.stop) return no("stop", "この招待コードは止められています");
  const now = Date.now();
  if (!rec.dev) { rec.dev = b.dev; rec.bound = now; rec.ua = uaKind(request.headers.get("User-Agent")); rec.last = now; await env.LOC.put("inv:" + code, JSON.stringify(rec)); }
  else if (rec.dev !== b.dev) return no("device", "この招待コードは、ほかの端末で使われています");
  else if (!rec.last || now - rec.last > 3600e3) { rec.last = now; ctx.waitUntil(env.LOC.put("inv:" + code, JSON.stringify(rec))); }
  const k = b.k;
  try {
    if (k === "hnd" || k === "train") { const { res } = await getData(k, !!b.fresh, ctx); return json({ ok: true, name: rec.name || "", data: await res.clone().json() }, cors, 0); }
    if (k === "ev") return json({ ok: true, name: rec.name || "", data: await eventsData(ctx) }, cors, 0);
    return json({ ok: true, name: rec.name || "" }, cors, 0);
  } catch (e) { return json({ error: "upstream", msg: String(e && e.message || e) }, cors, 0, 502); }
}
// イベントは、かいタクマップと同じ data/tokyo-events.json（毎日自動で更新）。昨日より前に終わったものは外して軽くする。10分使い回す
const EV_URL = "https://raw.githubusercontent.com/o-ut46/WEB-app-out46/main/data/tokyo-events.json";
async function eventsData(ctx) {
  const cache = caches.default, key = new Request("https://relay.local/ev");
  const hit = await cache.match(key); if (hit) return await hit.json();
  const r = await fetch(EV_URL, { headers: { "User-Agent": UA } }); if (!r.ok) throw new Error("イベント " + r.status);
  const d = await r.json();
  const y = new Date(Date.now() + 9 * 3600e3 - 864e5).toISOString().slice(0, 10);
  const out = { updated: d.updated, events: (d.events || []).filter(e => (e.e || e.d) >= y) };
  ctx.waitUntil(cache.put(key, json(out, {}, 600)));
  return out;
}
async function sha(t) { const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(t)); return [...new Uint8Array(h)].map(x => x.toString(16).padStart(2, "0")).join(""); }
async function adminHttp(request, env, cors) {
  const no = (msg, st) => json({ error: msg }, cors, 0, st || 403);
  if (!env || !env.LOC) return no("KVの「LOC」がつながっていません（Cloudflareの設定）", 501);
  if (request.method !== "POST") return no("POSTで送ってください", 405);
  let b; try { b = await request.json(); } catch (e) { return no("形式が違います", 400); }
  if (!codeOk(b.key)) return no("管理キーが正しくありません");
  // KVは「無い」という答えを最大60秒ほど覚えているので、登録したての管理キーを「無い」と言わないよう、
  // 管理キーごとに別の名前（admin:<ハッシュ>）で置き、登録前には読まない
  const h = await sha("kaitaku-admin:" + b.key);
  const mine = async () => !!(await env.LOC.get("admin:" + h)) || (await env.LOC.get("admin")) === h;
  if (b.op === "claim") {
    if (await mine()) return json({ ok: true }, cors, 0);
    const old = await env.LOC.get("admin"), L = await env.LOC.list({ prefix: "admin:" });
    if (old || L.keys.length) {
      // まだ招待コードが1つもないときだけ、別の端末などで作った管理キーと入れ替えられる（守るものがまだ無いため）
      const inv = await env.LOC.list({ prefix: "inv:", limit: 1 });
      if (inv.keys.length) return no("すでに別の管理キーが登録されています");
      if (old) await env.LOC.delete("admin");
      for (const k of L.keys) await env.LOC.delete(k.name);
    }
    await env.LOC.put("admin:" + h, String(Date.now()));
    return json({ ok: true }, cors, 0);
  }
  if (!(await mine())) return no("管理キーが違うか、まだ登録されていません（「管理を始める」を押してください）");
  // 一覧もKVの都合で数十秒遅れることがあるので、いま変えたものは変えた内容で上書きして返す
  const all = async (fix) => { const L = await env.LOC.list({ prefix: "inv:" }); const m = new Map();
    for (const k of L.keys) { const v = JSON.parse(await env.LOC.get(k.name) || "null"); if (v) m.set(k.name.slice(4), v); }
    if (fix) { if (fix.gone) m.delete(fix.code); else m.set(fix.code, fix.rec); }
    return [...m].map(([c, v]) => ({ code: invShow(c), name: v.name || "", made: v.made || 0, bound: v.bound || 0, last: v.last || 0, ua: v.ua || "", used: !!v.dev, stop: !!v.stop }))
      .sort((a, b) => b.made - a.made); };
  const code = invNorm(b.code), key = "inv:" + code;
  const get = async () => { if (!invOk(code)) return null; return JSON.parse(await env.LOC.get(key) || "null"); };
  if (b.op === "list") return json({ ok: true, list: await all() }, cors, 0);
  if (b.op === "add") {
    let c = invMake(); for (let i = 0; i < 5 && await env.LOC.get("inv:" + c); i++) c = invMake();
    const rec = { name: String(b.name || "").slice(0, 30), made: Date.now() };
    await env.LOC.put("inv:" + c, JSON.stringify(rec));
    return json({ ok: true, code: invShow(c), list: await all({ code: c, rec }) }, cors, 0);
  }
  const rec = await get(); if (!rec) return no("その招待コードはありません", 404);
  if (b.op === "stop" || b.op === "resume") rec.stop = b.op === "stop";
  else if (b.op === "reset") { delete rec.dev; delete rec.bound; delete rec.ua; }
  else if (b.op === "rename") rec.name = String(b.name || "").slice(0, 30);
  else if (b.op === "del") { await env.LOC.delete(key); return json({ ok: true, list: await all({ code, gone: true }) }, cors, 0); }
  else return no("やり方が違います", 400);
  await env.LOC.put(key, JSON.stringify(rec));
  return json({ ok: true, list: await all({ code, rec }) }, cors, 0);
}
// GitHub版の現在地を預かる。共有コードは16〜64文字の英数字。位置は6時間で自動的に消える
const LOC_TTL = 6 * 3600;
const codeOk = c => typeof c === "string" && /^[A-Za-z0-9_-]{16,64}$/.test(c);
async function locPost(request, env, cors) {
  if (!env || !env.LOC) return json({ error: "KVの「LOC」がつながっていません（Cloudflareの設定）" }, cors, 0, 501);
  if (request.method !== "POST") return json({ error: "POSTで送ってください" }, cors, 0, 405);
  let b; try { b = await request.json(); } catch (e) { return json({ error: "形式が違います" }, cors, 0, 400); }
  const la = +b.lat, lo = +b.lng;
  if (!codeOk(b.code) || !(la > 20 && la < 50 && lo > 120 && lo < 155)) return json({ error: "共有コードか位置が正しくありません" }, cors, 0, 400);
  const v = { lat: Math.round(la * 1e5) / 1e5, lng: Math.round(lo * 1e5) / 1e5, acc: Math.round(+b.acc || 0), head: b.head == null ? null : Math.round(+b.head), at: Date.now() };
  await env.LOC.put("loc:" + b.code, JSON.stringify(v), { expirationTtl: LOC_TTL });
  return json({ ok: true }, cors, 0);
}
async function locGet(env, code) {
  if (!env || !env.LOC) throw new Error("KVの「LOC」がつながっていません（Cloudflareの設定）");
  if (!codeOk(code)) throw new Error("共有コードが正しくありません");
  const v = await env.LOC.get("loc:" + code);
  if (!v) return { found: false };
  const o = JSON.parse(v); return { found: true, ...o, ageSec: Math.round((Date.now() - o.at) / 1000) };
}
async function mcp(request, ctx, cors, env) {
  if (request.method !== "POST") return new Response("Method Not Allowed", { status: 405, headers: { ...cors, Allow: "POST, OPTIONS" } });
  let msg; try { msg = await request.json(); } catch (e) { return rpcOut({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "Parse error" } }, cors); }
  const one = async m => {
    if (!m || typeof m !== "object") return { jsonrpc: "2.0", id: null, error: { code: -32600, message: "Invalid Request" } };
    if (m.id === undefined || m.id === null) return null;   // 通知には返事をしない
    const ok = result => ({ jsonrpc: "2.0", id: m.id, result });
    switch (m.method) {
      case "initialize":
        return ok({ protocolVersion: (m.params && m.params.protocolVersion) || "2025-06-18",
          capabilities: { tools: { listChanged: false } },
          serverInfo: { name: "kaitaku-relay", title: "かいタクマップ中継", version: VERSION },
          instructions: "羽田空港の到着便と関東の電車の運行情報、かいタクマップGitHub版が送った現在地を返し、かいタクマップの日報を共有コードごとに預かって受け渡すコネクタです（共有コードが必要）。" });
      case "ping": return ok({});
      case "tools/list": return ok({ tools: TOOLS });
      case "tools/call": {
        const name = m.params && m.params.name, kind = name === "haneda_arrivals" ? "hnd" : name === "train_status" ? "train" : null;
        if (name === "sync_get" || name === "sync_put") {
          const a = m.params.arguments || {};
          try { const data = name === "sync_get" ? await syncGet(env, a.code, a.since || "") : await syncPut(env, a);
            return ok({ content: [{ type: "text", text: JSON.stringify(data) }], structuredContent: data, isError: false }); }
          catch (e) { return ok({ content: [{ type: "text", text: String(e && e.message || e) }], isError: true }); }
        }
        if (name === "my_location") {
          try { const data = await locGet(env, m.params.arguments && m.params.arguments.code);
            return ok({ content: [{ type: "text", text: JSON.stringify(data) }], structuredContent: data, isError: false }); }
          catch (e) { return ok({ content: [{ type: "text", text: String(e && e.message || e) }], isError: true }); }
        }
        if (!kind) return { jsonrpc: "2.0", id: m.id, error: { code: -32602, message: `Unknown tool: ${name}` } };
        try { const data = await getJson(kind, ctx);
          return ok({ content: [{ type: "text", text: JSON.stringify(data) }], structuredContent: data, isError: false }); }
        catch (e) { return ok({ content: [{ type: "text", text: "取得に失敗しました：" + String(e && e.message || e) }], isError: true }); }
      }
      default: return { jsonrpc: "2.0", id: m.id, error: { code: -32601, message: `Method not found: ${m.method}` } };
    }
  };
  if (Array.isArray(msg)) { const out = (await Promise.all(msg.map(one))).filter(Boolean); return out.length ? rpcOut(out, cors) : new Response(null, { status: 202, headers: cors }); }
  const out = await one(msg);
  return out ? rpcOut(out, cors) : new Response(null, { status: 202, headers: cors });
}
function rpcOut(obj, cors) {
  return new Response(JSON.stringify(obj), { headers: { ...cors, "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" } });
}

function json(obj, headers, maxAge, status = 200) {
  return new Response(JSON.stringify(obj), { status, headers: { ...headers, "Content-Type": "application/json; charset=utf-8", "Cache-Control": `public, max-age=${maxAge}` } });
}
async function getText(u) {
  const r = await fetch(u, { headers: { "User-Agent": UA, "Accept-Language": "ja" } });
  if (!r.ok) throw new Error(`${u} ${r.status}`);
  return await r.text();
}
// 日本時間の「いま」（YYYY-MM-DDTHH:MM と各部分）
function jstNow(offsetMin = 0) {
  const d = new Date(Date.now() + (9 * 60 + offsetMin) * 60000);
  const p = n => String(n).padStart(2, "0");
  return { s: `${d.getUTCFullYear()}-${p(d.getUTCMonth() + 1)}-${p(d.getUTCDate())}T${p(d.getUTCHours())}:${p(d.getUTCMinutes())}`, y: d.getUTCFullYear(), m: d.getUTCMonth() + 1 };
}

/* ---------- 羽田空港の到着便 ---------- */
const SRC = { D: "https://tokyo-haneda.com/app_resource/flight/data/dms/hdacfarv.json",
              I: "https://tokyo-haneda.com/app_resource/flight/data/int/hdacfarv.json" };
const INT_LF = 0.826;   // 国際線の座席利用率（国交省 航空輸送統計速報 令和8年8月分 82.6%）
const INT_LF_NOTE = "国交省 航空輸送統計速報（令和8年8月分）国際線の座席利用率82.6%";
const SEATS = { "388": 500, "380": 500, "74H": 360, "748": 360, "744": 380, "77W": 300, "77N": 300, "77I": 300, "773": 300,
  "772": 280, "777": 290, "779": 340, "359": 290, "351": 300, "350": 290, "333": 290, "332": 250, "339": 280,
  "330": 270, "788": 220, "789": 250, "78J": 290, "78X": 290, "763": 220, "76W": 220, "76E": 220, "767": 220,
  "321": 190, "32Q": 190, "21N": 195, "A321": 190, "A320": 170, "A20N": 175, "A21N": 195, "32B": 190, "320": 170, "32N": 175, "32A": 170, "32E": 175, "319": 140,
  "738": 165, "73H": 165, "7M8": 170, "7M9": 180, "73G": 140, "739": 180, "E90": 95, "E95": 110, "E75": 80, "E70": 76 };
function seatsFor(ac) {
  ac = (ac || "").toUpperCase(); if (!ac) return null;
  if (ac in SEATS) return SEATS[ac];
  const P = [["78", 240], ["77", 300], ["35", 290], ["33", 280], ["32", 175], ["73", 165], ["7M", 165], ["76", 220]];
  for (const [k, v] of P) if (ac.startsWith(k)) return v;
  return null;
}
function ts(s) {
  s = (s || "").trim(); let m;
  if ((m = s.match(/^(\d{4})\/(\d{2})\/(\d{2}) (\d{2}):(\d{2})/))) return `${m[1]}-${m[2]}-${m[3]}T${m[4]}:${m[5]}`;
  if ((m = s.match(/^(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})$/))) return `${m[1]}-${m[2]}-${m[3]}T${m[4]}:${m[5]}`;
  return null;
}
const z2h = s => (s || "").replace(/[０-９]/g, c => String.fromCharCode(c.charCodeAt(0) - 0xFEE0)).replace(/ /g, "").trim();
async function haneda() {
  const now = jstNow(), keepFrom = jstNow(-180).s;
  const [routesTxt, dTxt, iTxt] = await Promise.all([
    getText(ROUTES_URL).catch(() => "{}"), getText(SRC.D).catch(() => null), getText(SRC.I).catch(() => null)]);
  const routes = (JSON.parse(routesTxt || "{}").routes) || {};
  const flights = [], upd = {};
  for (const [kind, txt] of [["D", dTxt], ["I", iTxt]]) {
    if (!txt) continue;
    const d = JSON.parse(txt); upd[kind] = d.last_upd || "";
    const seen = new Map();
    for (const f of d.flight_info || []) {
      const als = (f["航空会社"] || []).map(a => [(a["ＡＬコード"] || "").trim(), (a["便名"] || "").replace(/^0+/, "") || "0", z2h(a["ＡＬ和名称"])]);
      const sch = ts(f["定刻"]), chg = ts(f["変更時刻"]);
      if (!sch) continue;
      const rem = (f["備考和名称"] || "").trim(), cancel = rem.includes("欠航");
      let eta, ata;
      if (kind === "D") { eta = ts(f["ETA"]); ata = ts(f["ATA"]); }
      else {
        const at = (f["AT"] || "").trim(), et = (f["ET"] || "").trim(), base = (chg || sch).slice(0, 10);
        ata = /^\d{4}$/.test(at) ? `${base}T${at.slice(0, 2)}:${at.slice(2)}` : null;
        eta = /^\d{4}$/.test(et) ? `${base}T${et.slice(0, 2)}:${et.slice(2)}` : null;
      }
      const arrived = !!ata || (rem.includes("到着") && !rem.includes("予定")) || rem.includes("手荷物");
      const est = ata || chg || eta || sch;
      if (est < keepFrom) continue;
      const spot = (f["スポット番号"] || "").trim();
      const key = [f["出発地空港コード"], sch, f["ターミナル区分"], spot || est].join("|");
      const rec = { k: kind, al: als, o: (f["出発地空港和名称"] || "").trim(), oc: (f["出発地空港コード"] || "").trim(),
        v: (f["経由地空港和名称"] || "").trim(), s: sch, e: est, a: ata, t: (f["ターミナル区分"] || "").trim(),
        w: (f["ウイング区分"] || "").trim(), x: z2h(f["出口"]), b: z2h(f["バゲージベルト名称"] || f["バゲージベルト番号"]),
        sp: spot, rm: rem, r: (f["遅延理由"] || "").trim(), c: cancel ? 1 : 0, ar: arrived ? 1 : 0 };
      if (kind === "I") rec.ac = (f["機種コード"] || "").trim();
      if (seen.has(key)) {   // 国内線の共同運航（同じ便が会社ごとに別の行で載る）をまとめる
        const p = seen.get(key);
        for (const a of als) if (!p.al.some(x => x[0] === a[0] && x[1] === a[1])) p.al.push(a);
        continue;
      }
      seen.set(key, rec); flights.push(rec);
    }
  }
  if (!flights.length) throw new Error("羽田空港のフライト情報を読めませんでした");
  for (const r of flights) {   // 乗客数の目安
    const mon = String(+r.s.slice(5, 7));
    if (r.k === "D") { const rt = routes[r.oc === "SPK" ? "CTS" : r.oc]; if (rt && rt.m && rt.m[mon]) { r.p = rt.m[mon]; r.pb = "R"; } }
    else { const st = seatsFor(r.ac); if (st) { r.p = Math.round(st * INT_LF); r.pb = "S"; } }
  }
  flights.sort((a, b) => a.e < b.e ? -1 : a.e > b.e ? 1 : 0);
  return { updated: now.s, src_upd: upd, intLF: INT_LF_NOTE, via: "cf",
    routeSrc: "国土交通省「航空輸送統計年報」令和7年 第3表（羽田発着の路線ごと・同じ月の1便あたり旅客数、往復平均）", flights };
}

/* ---------- 関東の電車の運行情報 ---------- */
const YBASE = "https://transit.yahoo.co.jp", AREA = YBASE + "/diainfo/area/4";
const ENT = { amp: "&", lt: "<", gt: ">", quot: '"', "#39": "'", nbsp: " " };
function text(s) {
  s = (s || "").replace(/<br\s*\/?>/gi, "\n").replace(/<[^>]+>/g, "");
  return s.replace(/&(#\d+|#x[0-9a-f]+|\w+);/gi, (m, e) => e[0] === "#" ? String.fromCodePoint(e[1] === "x" || e[1] === "X" ? parseInt(e.slice(2), 16) : +e.slice(1)) : (ENT[e] ?? m)).trim();
}
async function trains() {
  const now = jstNow(), page = await getText(AREA);
  const mu = text(page).match(/(\d+)月(\d+)日\s*(\d+)時(\d+)分更新/);
  const p2 = n => String(n).padStart(2, "0");
  const src_upd = mu ? `${now.y}-${p2(+mu[1])}-${p2(+mu[2])}T${p2(+mu[3])}:${p2(+mu[4])}` : "";
  const company = {}; let cur = "";
  for (const t of page.matchAll(/<h3[^>]*>([\s\S]*?)<\/h3>|href="(?:https:\/\/transit\.yahoo\.co\.jp)?\/diainfo\/(\d+\/\d+)"/g)) {
    if (t[1] !== undefined) cur = text(t[1]);
    else if (cur && !(t[2] in company)) company[t[2]] = cur;
  }
  let a = page.indexOf("mdStatusTroubleLine");
  if (a < 0) a = page.indexOf("のある路線");
  if (a < 0) throw new Error("運行情報の一覧が見つかりません（ページの形が変わった可能性）");
  const sec = page.slice(a, page.indexOf("</table>", a));
  const items = [];
  for (const row of sec.matchAll(/<tr[^>]*>([\s\S]*?)<\/tr>/g)) {
    const lk = row[1].match(/href="(?:https:\/\/transit\.yahoo\.co\.jp)?\/diainfo\/(\d+\/\d+)"[^>]*>([\s\S]*?)<\/a>/);
    if (!lk) continue;
    const tds = [...row[1].matchAll(/<td[^>]*>([\s\S]*?)<\/td>/g)].map(x => text(x[1]));
    items.push({ id: lk[1], line: text(lk[2]), status: tds[1] || "", short: tds[2] || "", company: company[lk[1]] || "", url: `${YBASE}/diainfo/${lk[1]}` });
  }
  const detail = async it => {
    let d; try { d = await getText(it.url); } catch (e) { return; }
    const dts = d.match(/<dt[^>]*>([\s\S]*?)<\/dt>\s*<dd[^>]*>([\s\S]*?)<\/dd>/);
    if (dts) { const st = text(dts[1]), body = text(dts[2]); if (st) it.status = st; if (body) it.text = body; }
    const p = (it.text || d).match(/（(\d+)月(\d+)日\s*(\d+)時(\d+)分掲載）/);
    if (p) { const y = now.y - (+p[1] > now.m ? 1 : 0); it.posted = `${y}-${p2(+p[1])}-${p2(+p[2])}T${p2(+p[3])}:${p2(+p[4])}`; }
  };
  // まとめ（focus）：京急線・成田エクスプレス・新幹線は平常でもいつも出す。新幹線は運行情報トップからも探す
  const pages = [page]; try { pages.push(await getText(YBASE + "/diainfo")); } catch (e) {}
  const seen = new Map();
  for (const pg of pages) for (const lk of pg.matchAll(/href="(?:https:\/\/transit\.yahoo\.co\.jp)?\/diainfo\/(\d+\/\d+)"[^>]*>([\s\S]*?)<\/a>/g)) {
    const id = lk[1], name = text(lk[2]), comp = company[id] || "";
    const g = name.includes("新幹線") ? "新幹線" : (name.includes("成田エクスプレス") || name.startsWith("成田線[千葉") || (name.includes("総武") && name.includes("快速")) || name === "横須賀線") ? "成田エクスプレス" : (/京急|京浜急行/.test(comp) || name.includes("京急")) ? "京急線" : "";
    if (g && name && name.length < 30 && !seen.has(id)) seen.set(id, { group: g, id, line: name, company: comp, status: "", url: `${YBASE}/diainfo/${id}` });
  }
  const GO = { "京急線": 0, "成田エクスプレス": 1, "新幹線": 2 };
  const focus = [...seen.values()].slice(0, 22).sort((x, y) => (GO[x.group] - GO[y.group]) || (+x.id.split("/")[0] - +y.id.split("/")[0]));
  // 各路線の詳しい内容（掲載時刻つき）。サブリクエストの上限（50）があるので、まとめの分を引いた数まで
  await Promise.all([...items.slice(0, Math.max(5, 46 - focus.length)), ...focus].map(detail));
  items.sort((x, y) => (y.posted || "").localeCompare(x.posted || ""));
  return { updated: now.s, src_upd, via: "cf", source: "Yahoo!路線情報 運行情報（関東）／情報提供：レスキューナウ", items, focus };
}

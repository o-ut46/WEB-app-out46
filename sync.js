/* o-UT 端末間共有（株式解析・投資台帳 共通）
   データは GitHub リポジトリの「sync」ブランチの vault.json に、合言葉で暗号化して置く（AES-GCM）。
   GitHub の鍵（トークン）と合言葉は各端末にだけ保存し、外へは送らない。
   区分（株式解析／投資台帳）ごとに更新日時を持ち、新しいほうを採用する。 */
(function () {
  'use strict';
  if (window.OUTSync) return;
  const OWNER = 'o-ut46', REPO = 'WEB-app-out46', BRANCH = 'sync', FILE = 'vault.json';
  const TOKEN_KEY = 'stockscope2-ghtoken', PASS_KEY = 'out46-sync-pass', STATE_KEY = 'out46-sync-state';
  // 区分：保存先のキー、更新日時のキー。株式解析の表示設定（配色・文字の大きさ）は端末ごとに残す
  const SECTIONS = {
    stock: { label: '株式解析', keys: ['stockscope2'], at: 'stockscope2-at', local: ['theme', 'font'] },
    ledger: { label: '投資台帳', keys: ['out-invest-ledger-v2'], at: 'out-invest-ledger-v2-saved-at', local: [] }
  };
  const ls = {
    get: k => { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set: (k, v) => { try { localStorage.setItem(k, v); return true; } catch (e) { return false; } },
    del: k => { try { localStorage.removeItem(k); } catch (e) {} }
  };
  const token = () => (ls.get(TOKEN_KEY) || '').trim();
  const pass = () => ls.get(PASS_KEY) || '';
  const configured = () => !!(token() && pass());
  const state = () => { try { return JSON.parse(ls.get(STATE_KEY) || '{}'); } catch (e) { return {}; } };
  const setState = patch => { const s = { ...state(), ...patch }; ls.set(STATE_KEY, JSON.stringify(s)); notify(); return s; };
  const atOf = sec => Number(ls.get(SECTIONS[sec].at)) || 0;

  /* ---------- 中身のまとめ・反映 ---------- */
  function pack(sec) {
    const c = SECTIONS[sec], out = {};
    for (const k of c.keys) {
      let v = ls.get(k);
      if (v == null) continue;
      if (c.local.length) { try { const o = JSON.parse(v); for (const f of c.local) delete o[f]; v = JSON.stringify(o); } catch (e) {} }
      out[k] = v;
    }
    return out;
  }
  const hasData = sec => Object.keys(pack(sec)).length > 0;
  function apply(sec, remote) {
    const c = SECTIONS[sec];
    for (const k of c.keys) {
      const v = remote.data?.[k];
      if (typeof v !== 'string') continue;
      const cur = ls.get(k);
      if (cur != null) ls.set(k + '-before-sync', cur);   // 念のため、上書き前の中身を1つ残す
      let next = v;
      if (c.local.length && cur) { try { const o = JSON.parse(v), old = JSON.parse(cur); for (const f of c.local) if (f in old) o[f] = old[f]; next = JSON.stringify(o); } catch (e) {} }
      ls.set(k, next);
    }
    ls.set(c.at, String(remote.at));
  }

  /* ---------- 暗号化 ---------- */
  const enc = new TextEncoder(), dec = new TextDecoder();
  const toB64 = buf => { const b = new Uint8Array(buf); let s = ''; for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000)); return btoa(s); };
  const fromB64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  const keyCache = new Map();
  async function deriveKey(pw, salt) {
    const id = pw + '|' + toB64(salt);
    if (keyCache.has(id)) return keyCache.get(id);
    const base = await crypto.subtle.importKey('raw', enc.encode(pw), 'PBKDF2', false, ['deriveKey']);
    const k = await crypto.subtle.deriveKey({ name: 'PBKDF2', salt, iterations: 200000, hash: 'SHA-256' }, base, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
    keyCache.set(id, k);
    return k;
  }
  async function seal(obj, salt) {
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const k = await deriveKey(pass(), salt);
    const ct = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, k, enc.encode(JSON.stringify(obj)));
    return { app: 'o-ut-sync', v: 1, updatedAt: new Date().toISOString(), salt: toB64(salt), iv: toB64(iv), ct: toB64(ct) };
  }
  async function open(vault) {
    const k = await deriveKey(pass(), fromB64(vault.salt));
    try { return JSON.parse(dec.decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: fromB64(vault.iv) }, k, fromB64(vault.ct)))); }
    catch (e) { const err = new Error('合言葉が違います（ほかの端末で決めた合言葉を入れてください）'); err.code = 'pass'; throw err; }
  }

  /* ---------- GitHub ---------- */
  async function gh(path, opt = {}) {
    const res = await fetch('https://api.github.com/repos/' + OWNER + '/' + REPO + path, {
      ...opt, cache: 'no-store',
      headers: { Authorization: 'Bearer ' + token(), Accept: opt.accept || 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28', ...(opt.body ? { 'Content-Type': 'application/json' } : {}) }
    });
    if (res.status === 404 && opt.allow404) return null;
    if (!res.ok) {
      const j = await res.json().catch(() => ({}));
      const e = new Error(res.status === 401 ? 'GitHubの鍵が無効か期限切れです' : res.status === 403 ? 'GitHubの鍵に書き込みの許可がありません（Contents を Read and write に）' : res.status === 409 || res.status === 422 && /sha/i.test(j.message || '') ? 'ほかの端末と同時に保存しました' : (j.message || 'HTTP ' + res.status));
      e.status = res.status; e.conflict = res.status === 409 || (res.status === 422 && /sha|does not match/i.test(j.message || ''));
      throw e;
    }
    return opt.accept === 'application/vnd.github.raw' ? res.text() : res.status === 204 ? {} : res.json();
  }
  async function ensureBranch() {
    if (await gh('/git/ref/heads/' + BRANCH, { allow404: true })) return;
    const main = await gh('/git/ref/heads/main');
    await gh('/git/refs', { method: 'POST', body: JSON.stringify({ ref: 'refs/heads/' + BRANCH, sha: main.object.sha }) });
  }
  async function readVault() {
    const meta = await gh('/contents/' + FILE + '?ref=' + BRANCH, { allow404: true });
    if (!meta) return { sha: null, vault: null };
    let text = meta.content && meta.encoding === 'base64' ? dec.decode(fromB64(meta.content.replace(/\s/g, ''))) : null;
    if (text == null) text = await gh('/contents/' + FILE + '?ref=' + BRANCH, { accept: 'application/vnd.github.raw' });
    return { sha: meta.sha, vault: JSON.parse(text) };
  }
  async function writeVault(obj, sha, salt) {
    const body = JSON.stringify(await seal(obj, salt));
    const put = () => gh('/contents/' + FILE, { method: 'PUT', body: JSON.stringify({ message: '端末間共有データを更新 [skip ci]', content: btoa(body), branch: BRANCH, ...(sha ? { sha } : {}) }) });
    try { return await put(); }
    catch (e) { if (e.status === 404 || (e.status === 422 && !sha)) { await ensureBranch(); return put(); } throw e; }
  }

  /* ---------- 同期 ---------- */
  let busy = false, again = false, onApplied = () => {}, listeners = [];
  function notify() { for (const f of listeners) try { f(status()); } catch (e) {} }
  async function syncNow() {
    if (!configured() || !navigator.onLine) return { applied: [] };
    if (busy) { again = true; return { applied: [] }; }
    busy = true;
    const applied = [];
    try {
      for (let tryNo = 0; tryNo < 3; tryNo++) {
        const { sha, vault } = await readVault();
        const remote = vault ? await open(vault) : { sections: {} };
        const rs = remote.sections || {}, merged = {};
        const first = !state().last;   // この端末で初めて共有するときは、すでに共有されているデータを優先（上書き前の中身は残す）
        let push = !vault;
        for (const sec of Object.keys(SECTIONS)) {
          const r = rs[sec], L = atOf(sec), R = r?.at || 0;
          if (r && (R > L || (first && R !== L))) {
            apply(sec, r); applied.push(sec); merged[sec] = r;
          } else if (hasData(sec) && (!r || L > R)) {
            const data = pack(sec);
            if (r && JSON.stringify(data) === JSON.stringify(r.data)) { merged[sec] = r; continue; }   // 中身が同じなら送らない
            const at = L || Date.now();
            if (!L) ls.set(SECTIONS[sec].at, String(at));
            merged[sec] = { at, data }; push = true;
          } else if (r) merged[sec] = r;
        }
        if (!push) break;
        try { await writeVault({ sections: merged }, sha, vault ? fromB64(vault.salt) : crypto.getRandomValues(new Uint8Array(16))); break; }
        catch (e) { if (!e.conflict || tryNo === 2) throw e; }   // 同時に保存されたら読み直してやり直す
      }
      setState({ last: Date.now(), error: '' });
    } catch (e) {
      setState({ error: e.message || String(e), errorAt: Date.now() });
    } finally {
      busy = false;
    }
    if (applied.length) try { onApplied(applied); } catch (e) {}
    if (again) { again = false; setTimeout(syncNow, 300); }
    return { applied };
  }
  let timer;
  const changed = () => { if (!auto || !configured()) return; clearTimeout(timer); timer = setTimeout(syncNow, 2500); };
  function status() {
    const s = state();
    if (!token()) return { on: false, text: '未設定（GitHubの鍵がありません）' };
    if (!pass()) return { on: false, text: '未設定（合言葉がありません）' };
    if (s.error && (!s.last || s.errorAt > s.last)) return { on: true, error: true, text: '共有できませんでした：' + s.error };
    return { on: true, text: s.last ? '共有中・最終確認 ' + new Date(s.last).toLocaleString('ja-JP', { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' }) : '共有中' };
  }

  /* ---------- 設定画面（両アプリ共通） ---------- */
  function openSettings() {
    let d = document.getElementById('outSyncDlg');
    if (!d) {
      const css = document.createElement('style');
      css.textContent = '#outSyncDlg{color-scheme:light dark;border:0;border-radius:16px;padding:0;max-width:min(30rem,calc(100vw - 24px));width:100%;background:Canvas;color:CanvasText;box-shadow:0 12px 40px rgba(0,0,0,.3)}' +
        '#outSyncDlg::backdrop{background:rgba(0,0,0,.4)}#outSyncDlg form{display:grid;gap:10px;padding:18px 18px 16px;font-size:15px;line-height:1.55}' +
        '#outSyncDlg h2{margin:0;font-size:18px}#outSyncDlg p,#outSyncDlg ol{margin:0}#outSyncDlg ol{padding-left:1.3em;font-size:13.5px}#outSyncDlg small{opacity:.75;font-size:12.5px}' +
        '#outSyncDlg label{font-weight:600;font-size:14px}#outSyncDlg input{font:inherit;padding:9px 10px;border-radius:10px;border:1px solid color-mix(in srgb,CanvasText 30%,transparent);background:Canvas;color:CanvasText;width:100%;box-sizing:border-box}' +
        '#outSyncDlg .st{padding:8px 10px;border-radius:10px;background:color-mix(in srgb,CanvasText 7%,transparent);font-size:14px}#outSyncDlg .st.err{color:#c0392b}' +
        '#outSyncDlg .row{display:flex;flex-wrap:wrap;gap:8px;justify-content:flex-end}#outSyncDlg button{font:inherit;font-size:14px;padding:9px 14px;border-radius:10px;border:1px solid color-mix(in srgb,CanvasText 25%,transparent);background:transparent;color:inherit;cursor:pointer}' +
        '#outSyncDlg button.pri{background:#5b4bb7;border-color:#5b4bb7;color:#fff}#outSyncDlg button.del{color:#c0392b}#outSyncDlg details{font-size:13.5px}#outSyncDlg summary{cursor:pointer}';
      document.head.append(css);
      d = document.createElement('dialog'); d.id = 'outSyncDlg'; d.setAttribute('aria-labelledby', 'outSyncTitle');
      document.body.append(d);
    }
    const st = status(), hasTk = !!token();
    d.innerHTML = '<form method="dialog"><h2 id="outSyncTitle">端末どうしで共有</h2>' +
      '<p>株式解析と投資台帳のデータを、iPhone・iPad・Mac で共有します。それぞれ<b>最後に更新したもの</b>が全端末に反映されます。</p>' +
      '<div class="st' + (st.error ? ' err' : '') + '" id="outSyncSt"></div>' +
      '<label for="outSyncTk">GitHubの鍵（トークン）</label>' +
      '<input id="outSyncTk" type="password" autocomplete="off" placeholder="' + (hasTk ? '設定済み（変えるときだけ入力）' : 'github_pat_…') + '">' +
      '<details' + (hasTk ? '' : ' open') + '><summary>鍵の作り方</summary><ol><li>github.com/settings/personal-access-tokens/new を開く</li><li>Repository access で Only select repositories →「' + REPO + '」</li><li>Permissions の Contents を「Read and write」</li><li>Generate token を押し、github_pat_ で始まる文字を貼り付け</li></ol><small>株式解析の「GitHub連携」と同じ鍵です。どちらかで入れれば両方で使えます。</small></details>' +
      '<label for="outSyncPw">合言葉</label><input id="outSyncPw" type="password" autocomplete="new-password" placeholder="' + (pass() ? '設定済み（変えるときだけ入力）' : '8文字以上がおすすめ') + '">' +
      '<small>全部の端末で同じ合言葉を入れます。データはこの合言葉で暗号化してから置くので、合言葉がないと誰も読めません。忘れないように控えてください。</small>' +
      '<div class="row">' + (configured() ? '<button type="button" class="del" id="outSyncOff">この端末の共有をやめる</button>' : '') +
      '<button value="close">閉じる</button><button type="button" class="pri" id="outSyncGo">' + (configured() ? '今すぐ同期' : '保存して共有を始める') + '</button></div></form>';
    const show = () => { const s = status(), el = d.querySelector('#outSyncSt'); el.textContent = s.text; el.classList.toggle('err', !!s.error); };
    show();
    d.querySelector('#outSyncGo').onclick = async () => {
      const tk = d.querySelector('#outSyncTk').value.trim(), pw = d.querySelector('#outSyncPw').value;
      if (tk) ls.set(TOKEN_KEY, tk);
      if (pw) ls.set(PASS_KEY, pw);
      if (!configured()) { const el = d.querySelector('#outSyncSt'); el.textContent = !token() ? 'GitHubの鍵を入れてください' : '合言葉を入れてください'; el.classList.add('err'); return; }
      const b = d.querySelector('#outSyncGo'); b.disabled = true; b.textContent = '同期しています…';
      d.querySelector('#outSyncSt').textContent = '同期しています…';
      const r = await syncNow();
      b.disabled = false; b.textContent = '今すぐ同期';
      d.querySelector('#outSyncTk').value = ''; d.querySelector('#outSyncPw').value = '';
      show();
      if (status().error && /合言葉/.test(status().text) && pw) {   // 違う合言葉は残さない
        const msg = status().text; ls.del(PASS_KEY);
        const el = d.querySelector('#outSyncSt'); el.textContent = msg; el.classList.add('err'); return;
      }
      if (!status().error) d.querySelector('#outSyncSt').textContent = status().text + (r.applied.length ? '（' + r.applied.map(s => SECTIONS[s].label).join('・') + 'をほかの端末の新しいデータにしました）' : '');
    };
    const off = d.querySelector('#outSyncOff');
    if (off) off.onclick = () => { ls.del(PASS_KEY); ls.del(STATE_KEY); notify(); d.close(); };
    if (!d.open) d.showModal();
  }

  /* ---------- 起動 ---------- */
  let auto = true, started = false;
  function init(opt = {}) {
    if (opt.onApplied) onApplied = opt.onApplied;
    if (opt.onStatus) listeners.push(opt.onStatus);
    auto = opt.auto !== false;
    if (started || !auto) return;
    started = true;
    let lastPull = 0;
    const pull = () => { if (document.visibilityState === 'visible' && Date.now() - lastPull > 15000) { lastPull = Date.now(); syncNow(); } };
    setTimeout(pull, 400);
    document.addEventListener('visibilitychange', pull);
    addEventListener('focus', pull);
    addEventListener('online', () => { lastPull = 0; pull(); });
    setInterval(pull, 60000);
    // 同じ端末のほかの画面（台帳の埋め込みなど）で保存されたら送る
    const watched = new Set(Object.values(SECTIONS).flatMap(c => [...c.keys, c.at]));
    addEventListener('storage', e => { if (watched.has(e.key)) changed(); });
  }
  // 区分の更新日時を今にして、少し後に送る
  function touch(sec) { if (SECTIONS[sec]) ls.set(SECTIONS[sec].at, String(Date.now())); changed(); }
  window.OUTSync = { init, touch, changed, syncNow, openSettings, status, configured };
})();

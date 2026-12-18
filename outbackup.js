/* O-UT まとめて保存（Scale & Chord・ギターと音楽理論・HX辞典・Logic Pro 手引き・覚書 など、
   このサイトのアプリの保存データを1つのファイルに書き出し／読み込みする）
   ・保存するのは、この端末（このブラウザ）に入っている各アプリの設定と記録（コードの押さえ方の編集も含む）
   ・GitHubの鍵、合言葉、APIキーなどの秘密の値は含めない */
(function () {
  'use strict';
  if (window.OUTBackup) return;
  var SECRET = /token|pass|secret|apikey|openaikey|api[-_.]?key/i;
  function keys() { var a = []; try { for (var i = 0; i < localStorage.length; i++) { var k = localStorage.key(i); if (k && !SECRET.test(k)) a.push(k); } } catch (e) {} return a.sort(); }
  function stamp() { var d = new Date(), z = function (n) { return ('0' + n).slice(-2); }; return d.getFullYear() + '-' + z(d.getMonth() + 1) + '-' + z(d.getDate()) + '_' + z(d.getHours()) + z(d.getMinutes()); }
  function save() {
    var data = {}; keys().forEach(function (k) { try { data[k] = localStorage.getItem(k); } catch (e) {} });
    var n = Object.keys(data).length; if (!n) { alert('保存するデータがまだありません'); return; }
    var json = JSON.stringify({ app: 'O-UT', kind: 'all-apps', v: 1, at: new Date().toISOString(), count: n, data: data });
    var name = 'O-UTまとめて保存_' + stamp() + '.json', blob = new Blob([json], { type: 'application/json' });
    try { var f = new File([blob], name, { type: 'application/json' }); if (navigator.canShare && navigator.canShare({ files: [f] }) && /iP(hone|ad|od)|Macintosh/.test(navigator.userAgent) && 'ontouchend' in document) { navigator.share({ files: [f], title: name }).catch(function () {}); return; } } catch (e) {}
    var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 60000);
  }
  function load() {
    var inp = document.createElement('input'); inp.type = 'file'; inp.accept = 'application/json,.json';
    inp.onchange = function () {
      var f = inp.files && inp.files[0]; if (!f) return;
      f.text().then(function (t) {
        var j = JSON.parse(t); if (!j || j.app !== 'O-UT' || j.kind !== 'all-apps' || !j.data) throw new Error('kind');
        var ks = Object.keys(j.data).filter(function (k) { return !SECRET.test(k); });
        if (!confirm('「' + f.name + '」（' + (j.at ? new Date(j.at).toLocaleString('ja-JP') : '') + '・' + ks.length + '件）を読み込みます。\nこの端末の同じ項目は、ファイルの内容で上書きされます。よろしいですか？')) return;
        var ok = 0; ks.forEach(function (k) { try { localStorage.setItem(k, String(j.data[k])); ok++; } catch (e) {} });
        alert(ok + '件を読み込みました。画面を読み込み直します。'); location.reload();
      }).catch(function () { alert('まとめて保存したファイル（O-UTまとめて保存_….json）を選んでください'); });
    };
    inp.click();
  }
  window.OUTBackup = { save: save, load: load, keys: keys };
  /* アプリ切り替えの画面に「まとめて保存／読み込む」を付ける */
  function addToSwitcher(box) {
    if (!box || box.querySelector('.outbk')) return;
    var d = document.createElement('div'); d.className = 'outbk';
    d.innerHTML = '<p>💾 アプリのデータをまとめて保存（コードの押さえ方の編集も含む）</p><div><button type="button" data-k="s">💾 まとめて保存</button><button type="button" data-k="l">📂 まとめて読み込む</button></div>';
    d.addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; e.preventDefault(); e.stopPropagation(); if (b.dataset.k === 's') save(); else load(); });
    box.appendChild(d);
  }
  var css = '.outbk{margin:12px 2px 2px;padding:10px;border-top:1px dashed rgba(128,128,128,.5)}.outbk p{margin:0 0 8px;font-size:13px;opacity:.85}.outbk div{display:flex;gap:8px}.outbk button{flex:1;min-height:44px;border-radius:10px;border:1px solid rgba(128,128,128,.5);background:rgba(255,255,255,.9);color:#2a1d17;font-weight:800;cursor:pointer}';
  function init() {
    var st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
    var b = document.querySelector('.oapps-box'); if (b) addToSwitcher(b);
    try { new MutationObserver(function () { var x = document.querySelector('.oapps-box'); if (x) addToSwitcher(x); }).observe(document.body, { childList: true, subtree: true }); } catch (e) {}
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();

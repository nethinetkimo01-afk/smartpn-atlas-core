/* atlas_dialog.js — 全站共用的【頁面內】對話框元件（中樞 2026-08-05 裁定：21 處 prompt 全換）
 *
 * ★為什麼非換不可（實得根因，不是偏好）：
 *   全站的每一條使用者輸入路徑都走 `window.prompt()`。而 Chrome 在同一頁重複跳原生
 *   對話框時會出現「防止此頁面產生其他對話方塊」的勾選框——**一旦被勾，此後所有
 *   prompt() 直接回 null 且不顯示任何東西**。呼叫端拿到 null 就 `return`，
 *   於是「新增鞋型／新增 Model／掛 ART／分派／送審」**同時全部變成死鈕，畫面上毫無跡象**。
 *   Jim 2026-08-04 實測「點新增鞋型沒出現對話框」就是這個。
 *
 * ★為什麼自動化測試一直是綠的：Playwright 的 `page.on('dialog')` **一律會收到並回應**，
 *   永遠碰不到使用者那個勾選框。**這個失效模式在原本的測試架構下結構上測不出來。**
 *   ∴ 本元件的驗收斷言必須是「**#atlas-dlg 出現在 DOM 且可見**」，
 *   **不得只靠 page.on('dialog')**（那正是測不出來的原因）。
 *
 * API（全部回 Promise，呼叫端要 await）：
 *   AtlasDialog.prompt({title, label, value, placeholder, hint, validate, allowEmpty}) -> string | null
 *     ★allowEmpty：預設 false（空值擋在框內）。**只給真的「選填」的欄位用**
 *       —— 例如鎖定版備註，它原本就是 `prompt(...) || ''`，擋空會把選填改成必填。
 *       ★注意「空字串」與「按取消」是兩件事：allowEmpty 時空值回 ''（照做，值為空），
 *         取消一律回 null（不留痕）。呼叫端必須用 `=== null` 判取消，不可用 `!v`。
 *   AtlasDialog.confirm({title, message, okText, danger})                  -> boolean
 *   AtlasDialog.alert({title, message})                                    -> undefined
 *
 * ★取消不留痕：回 null / false，**不觸發任何副作用、不寫任何狀態**。
 * ★測試鉤子（穩定 id，勿改）：
 *   #atlas-dlg / #atlas-dlg-title / #atlas-dlg-msg / #atlas-dlg-input
 *   #atlas-dlg-hint / #atlas-dlg-err / #atlas-dlg-ok / #atlas-dlg-cancel
 */
(function () {
  'use strict';
  if (window.AtlasDialog) return;             // 只裝一次（多頁共用同一支）

  var CSS = [
    '#atlas-dlg-mask{position:fixed;inset:0;background:rgba(0,0,0,.35);z-index:99999;',
    'display:flex;align-items:center;justify-content:center}',
    '#atlas-dlg{background:#fff;border-radius:10px;min-width:380px;max-width:min(560px,92vw);',
    'box-shadow:0 12px 40px rgba(0,0,0,.25);font-family:inherit;overflow:hidden}',
    '#atlas-dlg-title{padding:14px 18px;font-weight:700;font-size:15px;color:#1C1C1E;',
    'border-bottom:1px solid #E5E5EA}',
    '#atlas-dlg-body{padding:16px 18px}',
    '#atlas-dlg-msg{font-size:14px;color:#1C1C1E;white-space:pre-wrap;line-height:1.6}',
    '#atlas-dlg-label{display:block;font-size:13px;color:#3A3A3C;margin-bottom:6px}',
    '#atlas-dlg-input{width:100%;box-sizing:border-box;padding:9px 11px;font-size:14px;',
    'border:1px solid #C7C7CC;border-radius:6px;outline:none}',
    '#atlas-dlg-input:focus{border-color:#007AFF;box-shadow:0 0 0 3px rgba(0,122,255,.15)}',
    '#atlas-dlg-hint{margin-top:8px;font-size:12px;color:#8E8E93;line-height:1.5}',
    '#atlas-dlg-err{margin-top:8px;font-size:13px;color:#B71C1C;font-weight:600;display:none}',
    '#atlas-dlg-foot{padding:12px 18px;display:flex;gap:10px;justify-content:flex-end;',
    'background:#F9F9FB;border-top:1px solid #E5E5EA}',
    '#atlas-dlg-foot button{padding:8px 18px;font-size:14px;border-radius:6px;cursor:pointer;',
    'border:1px solid #C7C7CC;background:#fff;color:#1C1C1E}',
    '#atlas-dlg-ok{background:#007AFF !important;border-color:#007AFF !important;color:#fff !important}',
    '#atlas-dlg-ok.danger{background:#FF3B30 !important;border-color:#FF3B30 !important}'
  ].join('');

  function injectCss() {
    if (document.getElementById('atlas-dlg-css')) return;
    var st = document.createElement('style');
    st.id = 'atlas-dlg-css';
    st.textContent = CSS;
    document.head.appendChild(st);
  }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
    });
  }

  function close() {
    var m = document.getElementById('atlas-dlg-mask');
    if (m && m.parentNode) m.parentNode.removeChild(m);
  }

  /* 共用骨架。kind: 'prompt' | 'confirm' | 'alert' */
  function open(kind, o) {
    o = o || {};
    injectCss();
    close();                                   // 同時只留一個，避免疊出兩層
    var mask = document.createElement('div');
    mask.id = 'atlas-dlg-mask';
    var isPrompt = kind === 'prompt';
    var okText = o.okText || (kind === 'alert' ? '知道了' : (isPrompt ? '建立' : '確定'));
    mask.innerHTML =
      '<div id="atlas-dlg" role="dialog" aria-modal="true">' +
        '<div id="atlas-dlg-title">' + esc(o.title || '') + '</div>' +
        '<div id="atlas-dlg-body">' +
          (o.message ? '<div id="atlas-dlg-msg">' + esc(o.message) + '</div>' : '') +
          (isPrompt
            ? '<label id="atlas-dlg-label" for="atlas-dlg-input">' + esc(o.label || '') + '</label>' +
              '<input id="atlas-dlg-input" type="text" autocomplete="off" ' +
              'placeholder="' + esc(o.placeholder || '') + '" value="' + esc(o.value || '') + '">'
            : '') +
          (o.hint ? '<div id="atlas-dlg-hint">' + esc(o.hint) + '</div>' : '') +
          '<div id="atlas-dlg-err"></div>' +
        '</div>' +
        '<div id="atlas-dlg-foot">' +
          (kind === 'alert' ? '' :
            '<button type="button" id="atlas-dlg-cancel">' + esc(o.cancelText || '取消') + '</button>') +
          '<button type="button" id="atlas-dlg-ok"' + (o.danger ? ' class="danger"' : '') + '>' +
            esc(okText) + '</button>' +
        '</div>' +
      '</div>';
    document.body.appendChild(mask);

    var inp = document.getElementById('atlas-dlg-input');
    var err = document.getElementById('atlas-dlg-err');
    if (inp) { inp.focus(); inp.select(); }
    else { document.getElementById('atlas-dlg-ok').focus(); }

    return new Promise(function (resolve) {
      function done(v) { document.removeEventListener('keydown', onKey, true); close(); resolve(v); }
      function fail(msg) { err.textContent = msg; err.style.display = 'block'; if (inp) inp.focus(); }
      function ok() {
        if (kind === 'alert') return done(undefined);
        if (!isPrompt) return done(true);
        var v = (inp.value || '').trim();
        /* ★選填欄位（allowEmpty）不擋空：擋了會把「選填」偷偷變成「必填」，
           而呼叫端看到的是一個永遠填得出值的欄位，缺陷是安靜的。 */
        if (!v && !o.allowEmpty) return fail('請輸入內容');
        if (typeof o.validate === 'function') {
          var e = o.validate(v);              // 回字串＝擋下並顯示理由；回 null/undefined＝放行
          if (e) return fail(e);
        }
        done(v);
      }
      /* ★取消不留痕：一律回 null/false，呼叫端不做任何事 */
      function cancel() { done(isPrompt ? null : (kind === 'alert' ? undefined : false)); }
      document.getElementById('atlas-dlg-ok').addEventListener('click', ok);
      var cb = document.getElementById('atlas-dlg-cancel');
      if (cb) cb.addEventListener('click', cancel);
      mask.addEventListener('mousedown', function (e) { if (e.target === mask) cancel(); });
      function onKey(e) {
        if (e.key === 'Escape') { e.preventDefault(); cancel(); }
        else if (e.key === 'Enter' && (isPrompt || kind === 'alert' || document.activeElement === document.getElementById('atlas-dlg-ok'))) {
          e.preventDefault(); ok();
        }
      }
      document.addEventListener('keydown', onKey, true);
    });
  }

  window.AtlasDialog = {
    prompt: function (o) { return open('prompt', o); },
    confirm: function (o) { return open('confirm', o); },
    alert: function (o) { return open('alert', o); },
    close: close,
    /* 供測試用：目前有沒有一個可見的頁面內對話框 */
    isOpen: function () {
      var d = document.getElementById('atlas-dlg');
      return !!(d && d.offsetParent !== null);
    }
  };
})();

/* version_banner.js — 車 1d（2026-07-21）：版本橫幅，版本號讀自 /api/health（非寫死）。
 *
 * 設計：
 *   - 頁面載入時 fetch('/api/health')，取 release_version（無則退回 version），
 *     連同 approved_branch 一起渲染成頁頂固定橫幅。
 *   - 純前端新增：不改任何既有頁面元素/事件，只在 document.body 最前插入一個 div。
 *   - fail-safe：fetch 失敗/JSON 壞掉一律靜默不顯示橫幅，不拋錯、不擋頁面其餘功能。
 *   - 快取：本檔的 <script> 標籤帶版本化 query（?v=...）＋後端對本檔回應加
 *     Cache-Control: no-cache（見 flask_backend/app.py _no_cache_static_js），
 *     兩者擇後者為主要保證（query 寫死在 HTML 裡不會隨 release 自動更新）。
 */
(function () {
  'use strict';

  function renderBanner(data) {
    var version = (data && data.release_version) || (data && data.version) || '';
    if (!version) return;
    var branch = (data && data.approved_branch) || '';
    var text = branch
      ? 'SmartPN 版本 ' + version + '（release/' + branch + '）'
      : 'SmartPN 版本 ' + version;

    var bar = document.createElement('div');
    bar.id = 'smartpn-version-banner';
    bar.textContent = text;
    bar.style.cssText = [
      'position:sticky', 'top:0', 'left:0', 'right:0', 'z-index:99999',
      'background:#1a2744', 'color:#7a9bcc', 'font-family:system-ui,Arial,sans-serif',
      'font-size:11px', 'line-height:1.6', 'padding:2px 10px', 'text-align:center',
      'white-space:nowrap', 'overflow:hidden', 'text-overflow:ellipsis'
    ].join(';');

    if (document.body.firstChild) {
      document.body.insertBefore(bar, document.body.firstChild);
    } else {
      document.body.appendChild(bar);
    }
  }

  function init() {
    try {
      fetch('/api/health', {credentials: 'same-origin'})
        .then(function (r) { return r.json(); })
        .then(renderBanner)
        .catch(function () { /* fail-safe：靜默，不擋頁面 */ });
    } catch (e) { /* fail-safe */ }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();

/* atlas_table.js — 全系統表格對齊基準(10_SPEC §47-2-A,Jim 2026-10-20 裁定;取代 規格書修正單_20261009_表格對齊基準 條 2「數字靠右」)
 *
 * 一處定義、靠 class 套用(2-27 條 10):
 *   .a-t 文字欄 → 靠左                  §47-2-A 內容 · 文字
 *   .a-n 數字欄 → 置中 + 等寬數字        §47-2-A 內容 · 數字(2-27 條 4、6、9 照舊)
 *   .a-c 操作欄 → 置中(勾選框/按鈕/序號/狀態/是否) 2-27 條 3
 * 表頭(th)一律置中,不分欄型(§47-2-A 表頭);表頭兩行時垂直置中(2-27 條 8)。
 * 「—」與空白看欄的性質不看單一格:跟著欄走(§47-2-A;2-27 條 4)。
 * 同一欄小數位數不足補零(條 5):只補純文字顯示格,只補到該欄現有最大位數,不改任何值、不改輸入框。
 * 分類看的是【這一欄畫面上的內容】,不寫死哪個表哪一欄 —— 日後新增表格直接引這支檔就套得上。
 * 純 UI 元件、不含任何資料(與 atlas_dialog.js 同一類)。
 */
(function () {
  'use strict';
  if (window.AtlasTable) return;
  var CSS = [
    '.a-t{text-align:left !important}',
    '.a-n{text-align:center !important;font-variant-numeric:tabular-nums}',
    '.a-c{text-align:center !important}',
    'th.a-t,th.a-n,th.a-c{vertical-align:middle}',
    'table:not([data-no-align]) th{text-align:center !important}',
    '.a-t input:not([type=checkbox]):not([type=radio]):not([type=hidden]),.a-t select{text-align:left}',
    '.a-n input:not([type=checkbox]):not([type=radio]):not([type=hidden]){text-align:center !important;font-variant-numeric:tabular-nums}',
    '.a-n select{text-align:center !important;text-align-last:center}',   /* 數字欄的下拉(連刀等)與輸入框一樣置中 */
    '.a-c input[type=checkbox],.a-c input[type=radio]{margin-left:auto;margin-right:auto}',
    /* 工具列按鈕(規格書修正單_20261009_工具列按鈕與更新鈕 條 1~6):字一律一行、寬度由字撐開;
       同高、同字級、同上下內距;一列放不下 ⇒ 工具列換成兩列,每顆按鈕本身永遠一行。IE、編製表、勾選表、DS-04 共用這一處。 */
    '.btn,.btn-sm,.btn-outline,.tab-btn,.unit-tab,.gtab{white-space:nowrap}',
    '.top,.topbar,.bar{flex-wrap:wrap;align-items:center}',
    '.top button,.topbar button,.topbar .btn-outline,.bar button{box-sizing:border-box;height:30px;line-height:18px;padding:5px 12px !important;font-size:12px !important;white-space:nowrap;flex:0 0 auto}',
    '.topbar label.btn-outline{box-sizing:border-box;height:30px;line-height:18px;padding:5px 12px !important;font-size:12px !important;white-space:nowrap;display:inline-flex;align-items:center}'
  ].join('\n');
  var st = document.createElement('style');
  st.setAttribute('data-atlas-table', '1');
  st.appendChild(document.createTextNode(CSS));
  (document.head || document.documentElement).appendChild(st);

  var PH = { '': 1, '—': 1, '-': 1, '–': 1, '無IE資料': 1, '(尚未掛)': 1, 'N/A': 1 };
  var NUM = /^[-+]?[\d,]*\.?\d+%?$/;
  // 欄名關鍵字:只在整欄都是佔位字、看不出內容時才用(規格條 1~3 的名單)
  var HEAD_NUM = /(人數|PPH|標時|Eff|E-PPH|Diff|編制|EOLR|訂單量|數量|CT|ST|寬放率|層數|片數|刀數|碼數|連刀|Interlock|Ghép dao|Dao liên|Labor|直工|間工|直間比|上月|本月|上期|本期|合計|小計|工作天|工時|FOB|時間|时间|速度|夾板|夹板|換梭|换梭|百分比|%|Tốc độ|Số người|Số lớp|Số miếng|Số nhát|Tỷ lệ phụ trội|Số lượng|Thời gian|Đổi gá)/i;   // ★2026-10-10 C-1373:後半是越文欄名(v2 條 4),對齊跟著欄走,切語言不得改變靠左/靠右(v2 條 6.5)
  var HEAD_ACT = /^(#|No\.?|序號|序|STT|狀態|Status|操作|選|勾選|外移|移出|鎖定|外包鞋面|是否)$/i;

  function vis(el) { return !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length); }
  function cellText(td) {
    var inp = td.querySelector('input:not([type=checkbox]):not([type=radio]):not([type=hidden]),select');
    if (inp) return (inp.value || '').trim();
    return (td.textContent || '').trim();
  }
  function isAct(td) {
    return !!td.querySelector('input[type=checkbox],input[type=radio],button,.btn') &&
           !td.querySelector('input:not([type=checkbox]):not([type=radio]):not([type=hidden]),select');
  }

  function setCls(el, k) {
    var want = 'a-' + k;
    ['a-t', 'a-n', 'a-c'].forEach(function (c) { if (c !== want && el.classList.contains(c)) el.classList.remove(c); });
    if (!el.classList.contains(want)) el.classList.add(want);
  }

  function grid(tb) {
    var rows = Array.prototype.slice.call(tb.rows), occ = [], cols = {};
    rows.forEach(function (tr, r) {
      occ[r] = occ[r] || [];
      var c = 0;
      Array.prototype.forEach.call(tr.cells, function (cell) {
        while (occ[r][c]) c++;
        var cs = cell.colSpan || 1, rs = cell.rowSpan || 1;
        for (var i = 0; i < rs; i++) for (var j = 0; j < cs; j++) { (occ[r + i] = occ[r + i] || [])[c + j] = true; }
        if (cs === 1) {
          var o = cols[c] || (cols[c] = { heads: [], body: [] });
          (cell.tagName === 'TH' ? o.heads : o.body).push(cell);
        }
        c += cs;
      });
    });
    return cols;
  }

  function classify(o) {
    var vals = [], act = 0, body = o.body;
    body.forEach(function (td) { if (isAct(td)) { act++; return; } vals.push(cellText(td)); });
    var head = (o.heads[o.heads.length - 1] || o.heads[0] || {}).textContent || '';
    head = head.trim();
    if (body.length && act >= body.length * 0.8) return { kind: 'c', head: head };
    if (HEAD_ACT.test(head)) return { kind: 'c', head: head };
    var real = vals.filter(function (v) { return !PH[v]; });
    if (real.length) return { kind: real.every(function (v) { return NUM.test(v); }) ? 'n' : 't', head: head };
    // 整欄都是佔位字:先看表頭有沒有宣告欄的性質(data-kind="n"/"t",由知道這一欄是什麼的那張表自己寫),沒有才猜表頭字
    var hint = o.heads.length ? (o.heads[o.heads.length - 1].getAttribute('data-kind') || '') : '';
    if (hint === 'n' || hint === 't') return { kind: hint, head: head, blank: true };
    return { kind: HEAD_NUM.test(head) ? 'n' : 't', head: head, blank: true };
  }

  function applyTable(tb) {
    if (tb.hasAttribute('data-no-align')) return;
    var cols = grid(tb), kinds = {}, headOf = {}, res = {};
    Object.keys(cols).forEach(function (k) {
      var o = cols[k];
      if (!o.body.length || !vis(o.body[0])) return;   // 整欄被頁簽藏起來就先不管(切過去再套)
      var r = classify(o);
      res[k] = r; kinds[k] = r.kind; headOf[k] = r.head;
    });
    // 整欄都是空的(例如還沒填的「上月」):跟同表裡同名表頭、看得出內容的那一欄走(條 4:佔位跟著欄走)
    Object.keys(kinds).forEach(function (k) {
      if (res[k] && res[k].blank) {
        var peer = Object.keys(kinds).filter(function (j) { return j !== k && headOf[j] === headOf[k] && !res[j].blank; })[0];
        if (peer !== undefined) kinds[k] = kinds[peer];
      }
    });
    Object.keys(kinds).forEach(function (k) {
      var o = cols[k], kind = kinds[k];
      o.heads.forEach(function (h) { setCls(h, kind); });
      o.body.forEach(function (td) { setCls(td, kind); });
      if (kind === 'n') padDecimals(o.body);
    });
  }

  // 條 5:同一欄小數位數不足補零(只補純文字格、只補到該欄現有最大位數)
  function padDecimals(cells) {
    var max = 0, cand = [];
    cells.forEach(function (td) {
      if (td.querySelector('input,select,button') || td.children.length) return;
      var t = (td.textContent || '').trim();
      if (!NUM.test(t) || /%$/.test(t)) return;
      var d = (t.split('.')[1] || '').length;
      cand.push([td, t, d]);
      if (d > max) max = d;
    });
    if (!max) return;
    cand.forEach(function (x) {
      if (x[2] >= max) return;
      var t = x[1], i = t.indexOf('.');
      var nt = i < 0 ? t + '.' + new Array(max + 1).join('0') : t + new Array(max - x[2] + 1).join('0');
      if (x[0].firstChild && x[0].childNodes.length === 1 && x[0].textContent.trim() === t) x[0].textContent = nt;
    });
  }

  var timer = 0;
  function run(root) {
    var list = (root || document).querySelectorAll('table');
    Array.prototype.forEach.call(list, function (tb) { if (vis(tb)) applyTable(tb); });
  }
  function schedule() {
    clearTimeout(timer);
    timer = setTimeout(function () { run(); }, 60);
  }
  window.AtlasTable = { apply: run, version: '20261020-1' };
  function boot() {
    run();
    try {
      new MutationObserver(schedule).observe(document.body, { childList: true, subtree: true, characterData: true });
    } catch (e) { /* 觀察器不可用就只套一次 */ }
    window.addEventListener('resize', schedule);
    document.addEventListener('click', schedule, true);   // 頁簽/分頁切換後只改 display,不動節點
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();

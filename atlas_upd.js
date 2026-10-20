/* atlas_upd.js —— 更新通知(每一頁 HTML 由後端自動掛上,不必逐頁改)。
 *  ① 倒數:更新前頁頂出現「系統將在 N 分鐘後更新,請先存檔」(三語)。
 *  ② 更新中:服務停掉的那段時間,畫面蓋一層「系統更新中,約 N 分鐘」(三語),不是瀏覽器的連線錯誤頁。
 *  ③ 自動恢復:服務一回來,畫面自己重新載入(session 金鑰有落檔 ⇒ 不必重新登入、不必按重新整理)。
 *  ④ 服務起不來(三層復原都失敗):只顯示三句白話「系統暫時無法使用 / 您不需要做任何處理 / 請聯繫相關人員」。
 *  ★畫面規矩:不出現例外堆疊、路徑、行程編號、英文錯誤;不叫使用者重開機、重按、清快取。
 *  只問 /api/update/notice 與 /api/health(兩個都免登入、不含任何資料)。 */
(function () {
  'use strict';
  if (window.__atlasUpd) return;
  window.__atlasUpd = true;
  var base = null, away = false, fails = 0, hint = null, bar = null, ov = null, left = 0, tickT = 0;

  function $(tag, css, html) { var e = document.createElement(tag); e.style.cssText = css; if (html != null) e.innerHTML = html; return e; }
  function health(cb) {
    fetch('/api/health', { cache: 'no-store' }).then(function (r) { return r.ok ? r.json() : null; })
      .then(cb).catch(function () { cb(null); });
  }
  health(function (j) { if (j) base = { s: j.started_at, b: j.batch }; });

  function showBar(secs, mins) {
    if (!bar) {
      bar = $('div', 'position:fixed;top:0;left:0;right:0;z-index:2147483000;background:#b45309;color:#fff;font:14px/1.5 "Microsoft JhengHei",system-ui,Arial,sans-serif;padding:6px 12px;text-align:center;box-shadow:0 2px 8px rgba(0,0,0,.25)');
      (document.body || document.documentElement).appendChild(bar);
    }
    var z, v, e;
    if (secs < 60) { z = '系統將在 ' + secs + ' 秒後更新,請先存檔'; v = 'Hệ thống sẽ cập nhật sau ' + secs + ' giây, vui lòng lưu dữ liệu'; e = 'The system will update in ' + secs + ' s. Please save your work.'; }
    else { z = '系統將在 ' + mins + ' 分鐘後更新,請先存檔'; v = 'Hệ thống sẽ cập nhật sau ' + mins + ' phút, vui lòng lưu dữ liệu'; e = 'The system will update in ' + mins + ' min. Please save your work.'; }
    bar.innerHTML = '<b>' + z + '</b> ｜ ' + v + ' ｜ ' + e;
  }
  function hideBar() { if (bar && bar.parentNode) bar.parentNode.removeChild(bar); bar = null; }

  function goAway(mode, minutes, step) {
    away = true; hideBar();
    if (minutes) hint = minutes;
    var m = minutes || hint || 3, html;
    // 2-24 條 8:更新中要看得到現在在哪一步(備援頁回的 step_label;只有步驟名稱)
    var sl = (mode !== 'down' && step) ? '<p id="updstep">目前步驟:' + String(step).replace(/[<>&]/g, '') + '</p>' : '';
    if (mode === 'down') {
      html = '<h1 style="font-size:22px;margin:0 0 14px">系統暫時無法使用</h1><p>您不需要做任何處理。</p><p>請聯繫相關人員。</p><hr><p>Hệ thống tạm thời không sử dụng được.</p><p>Bạn không cần làm gì cả.</p><p>Vui lòng liên hệ người phụ trách.</p><hr><p>The system is temporarily unavailable.</p><p>No action is needed from you.</p><p>Please contact the responsible person.</p>';
    } else {
      html = '<h1 style="font-size:22px;margin:0 0 14px">系統更新中,約 ' + m + ' 分鐘</h1>' + sl + '<p>請稍候,完成後畫面會自動恢復。</p><p style="color:#51607f">不需要重新整理,也不需要重新登入。</p><hr><p>Hệ thống đang cập nhật, khoảng ' + m + ' phút.</p><p style="color:#51607f">Vui lòng chờ, màn hình sẽ tự khôi phục.</p><hr><p>The system is being updated (about ' + m + ' minutes).</p><p style="color:#51607f">Please wait. This page will recover by itself.</p>';
    }
    if (!ov) {
      ov = $('div', 'position:fixed;inset:0;z-index:2147483001;background:rgba(244,246,250,.97);display:flex;align-items:center;justify-content:center;font:17px/1.7 "Microsoft JhengHei",system-ui,Arial,sans-serif;color:#1f2a44');
      ov.appendChild($('div', 'background:#fff;border:1px solid #d5dae3;border-radius:10px;padding:26px 32px;max-width:560px;width:calc(100% - 40px);box-shadow:0 2px 10px rgba(0,0,0,.08)', ''));
      (document.body || document.documentElement).appendChild(ov);
    }
    ov.firstChild.innerHTML = html;
  }
  function clearAway() { away = false; fails = 0; if (ov && ov.parentNode) ov.parentNode.removeChild(ov); ov = null; }

  function netFail() {
    fails++;
    if (fails >= 3) goAway(hint ? 'updating' : 'down', hint);       // 連續 3 次(約 6 秒)連不上才算服務不在
  }
  function tick() {
    fetch('/api/update/notice', { cache: 'no-store' })
      .then(function (r) { return r.json().then(function (j) { return { st: r.status, j: j }; }, function () { return { st: r.status, j: {} }; }); })
      .then(function (x) {
        var j = x.j || {};
        if (x.st === 503 || j.standby) { fails = 3; goAway(j.standby === 'down' ? 'down' : 'updating', j.minutes, j.step_label); return; }
        if (x.st !== 200) { netFail(); return; }
        if (away) {                                                   // 服務回來了
          health(function (h) {
            if (!h) return;
            if (!base || h.started_at !== base.s) location.reload(); // 新程式/重啟過 ⇒ 自己重新載入(不必重新整理、不必重新登入)
            else clearAway();
          });
          return;
        }
        fails = 0;
        if (j.mode === 'countdown') { left = j.seconds_left; hint = j.minutes; showBar(j.seconds_left, j.minutes); }
        else { hideBar(); if (j.mode === 'updating' && j.minutes) hint = j.minutes; }
      }).catch(netFail);
  }
  setInterval(tick, 2000);
  // 倒數的秒數在兩次詢問之間自己往下數,畫面才不會跳
  setInterval(function () { if (bar && left > 0) { left--; showBar(left, Math.max(1, Math.ceil(left / 60))); } }, 1000);
})();

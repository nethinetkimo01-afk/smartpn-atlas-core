/* atlas_roleui.js —— 畫面層的角色渲染(C-903 · G-106)
 *
 * ★規格:DC\1_規格\M1_IE\10_SPEC.md 15-6a-2-a(逐頁裁定)
 *   ＋ 15-6(【❌ 的定義 = 畫面上看不到,不是點了被擋】)
 *   ＋ 8-4(【viewer…只查,零可改入口,連黃底也不能填】)
 *
 * ★這是【畫面層】—— 後端 _require_manager / _require_editplus 才是真正的閘。
 *   前端不是安全邊界:它治的是「viewer 看得到一整排他按不動的鈕」那一件。
 *
 * ★兩種處置,不得混用(15-6a-2-a 三):
 *   drop()   功能入口(鈕 / 兩段式入口 / 新增用的空白格)⇒ 從 DOM 拿掉,節點數 0
 *   freeze() 資料格(裝著既有的值,viewer 要看得見那個值)⇒ 唯讀化,不是藏起來
 *
 * ★fail-closed:/api/me 讀不到 ⇒ 當成 read_only(最低權限)⇒ 寧可少給,不可多給。
 *
 * ★★C-971 / G-153:補【admin 專屬入口】那一層(規格 10_SPEC 15-6a-2-b 二)。
 *   ★為什麼原本沒有:15-6a-2-a 的母體是 viewer,它的尺是「那支端點擋不擋 read_only」——
 *   ★而 _require_admin 擋的是 manager(他不是 read_only)⇒ 那把尺對他恆不成立
 *   ⇒ 整類【admin 專屬入口】從來沒有被裁過 ⇒ manager 在 /backup-admin 看得見 31 顆還原鈕。
 */
(function () {
  var _me = null;
  var _loaded = false;

  function role() { return (_me && _me.role) || 'read_only'; }
  function canAdmin() { return role() === 'admin'; }          /* ★C-971:_require_admin 那一層 */
  function canManage() { return ['admin', 'manager'].indexOf(role()) >= 0; }
  /* ★2026-10-14 全寫入端點權限掃描:admin 看全部資料但不能改(權限總表第 6 列)。三個新門檻與後端同一份定義 */
  function canWrite() { return role() === 'manager'; }                 /* _require_manager_only:建/改/刪 Model、指派、手填/匯入類 */
  function canIeEdit() { return role() === 'data_entry'; }              /* _require_ie_editor:編輯 IE 數字(第 20 列) */
  function canArtAdd() { return ['manager', 'data_entry'].indexOf(role()) >= 0; }   /* _require_art_adder:新增 ART(F-028) */
  function canEdit() { return ['admin', 'manager', 'data_entry'].indexOf(role()) >= 0; }

  function setMe(u) { _me = u || null; _loaded = true; return _me; }

  function load() {
    if (_loaded) { return Promise.resolve(_me); }
    return fetch('/api/me', { credentials: 'same-origin' })
      .then(function (r) { return r.json(); })
      .then(function (d) { return setMe(d && d.user); })
      .catch(function () { return setMe(null); });   // ★讀不到 = read_only
  }

  function each(sels, fn) {
    var n = 0;
    (sels || []).forEach(function (s) {
      document.querySelectorAll(s).forEach(function (el) { fn(el); n++; });
    });
    return n;
  }

  function drop(sels) { return each(sels, function (el) { el.remove(); }); }

  function freeze(sels) {
    return each(sels, function (el) {
      var t = (el.tagName || '').toUpperCase();
      var ty = (el.type || '').toLowerCase();
      if (t === 'SELECT' || ty === 'checkbox' || ty === 'radio' || t === 'BUTTON') {
        el.disabled = true;
      } else {
        el.readOnly = true;
      }
      el.setAttribute('data-roleui', 'ro');
    });
  }

  /* apply({admin:{drop:[],freeze:[]}, manage:{drop:[],freeze:[]}, edit:{drop:[],freeze:[]}})
   *   admin  那一組 = 端點掛 _require_admin 的(★C-971 · 15-6a-2-b 二);
   *   manage 那一組 = 端點掛 _require_manager 的;edit 那一組 = 掛 _require_editplus 的。
   *   ★門檻不是這裡訂的,是從 app.py 那支端點讀出來的(15-6a-2-a 二)。
   *
   * ★★C-971 / 15-6a-2-b 四 ——【被 JS 重畫出來的入口】不能只靠這一支:
   *   apply() 只在頁面載入時跑一次,而那種入口是每次重畫才生出來的
   *   ⇒ 只往名單加一個 selector 會【安靜地無效】(掃的時候那些節點還不存在,而它不報錯)。
   *   ⇒ 那種入口要在【畫出來的那一刻】問角色 —— 問的仍是這裡:load() 之後 canAdmin()。 */
  function apply(spec) {
    return load().then(function () {
      var n = 0;
      spec = spec || {};
      if (!canAdmin() && spec.admin) {
        n += drop(spec.admin.drop); n += freeze(spec.admin.freeze);
      }
      if (!canManage() && spec.manage) {
        n += drop(spec.manage.drop); n += freeze(spec.manage.freeze);
      }
      if (!canWrite() && spec.write) {
        n += drop(spec.write.drop); n += freeze(spec.write.freeze);
      }
      if (!canIeEdit() && spec.ieedit) {
        n += drop(spec.ieedit.drop); n += freeze(spec.ieedit.freeze);
      }
      if (!canArtAdd() && spec.artadd) {
        n += drop(spec.artadd.drop); n += freeze(spec.artadd.freeze);
      }
      if (!canEdit() && spec.edit) {
        n += drop(spec.edit.drop); n += freeze(spec.edit.freeze);
      }
      return n;
    });
  }

  window.AtlasRoleUI = {
    load: load, setMe: setMe, role: role,
    canAdmin: canAdmin, canManage: canManage, canEdit: canEdit, canWrite: canWrite, canIeEdit: canIeEdit, canArtAdd: canArtAdd,
    drop: drop, freeze: freeze, apply: apply
  };
})();

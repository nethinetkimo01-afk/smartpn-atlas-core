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
 */
(function () {
  var _me = null;
  var _loaded = false;

  function role() { return (_me && _me.role) || 'read_only'; }
  function canManage() { return ['admin', 'manager'].indexOf(role()) >= 0; }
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

  /* apply({manage:{drop:[],freeze:[]}, edit:{drop:[],freeze:[]}})
   *   manage 那一組 = 端點掛 _require_manager 的;edit 那一組 = 掛 _require_editplus 的。
   *   ★門檻不是這裡訂的,是從 app.py 那支端點讀出來的(15-6a-2-a 二)。 */
  function apply(spec) {
    return load().then(function () {
      var n = 0;
      spec = spec || {};
      if (!canManage() && spec.manage) {
        n += drop(spec.manage.drop); n += freeze(spec.manage.freeze);
      }
      if (!canEdit() && spec.edit) {
        n += drop(spec.edit.drop); n += freeze(spec.edit.freeze);
      }
      return n;
    });
  }

  window.AtlasRoleUI = {
    load: load, setMe: setMe, role: role,
    canManage: canManage, canEdit: canEdit,
    drop: drop, freeze: freeze, apply: apply
  };
})();

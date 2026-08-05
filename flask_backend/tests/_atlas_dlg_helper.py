# -*- coding: utf-8 -*-
r"""既有 Playwright 測試的**頁面內對話框**自動回應器（測試側，**不動產品一行**）。

## 為什麼需要這支

中樞 2026-08-05 把全站 `window.prompt/confirm/alert` 換成頁面內對話框之後，
既有測試那句 `pg.on('dialog', lambda d: d.accept(...))` **結構上再也不會被觸發**
——原生對話框不存在了。後果**不是報錯，是流程停在原地**：
點了「新增鞋型」→ 對話框開著沒人按 → 後面的斷言等一個永遠不會出現的列 → 逾時。

★**實得（2026-08-05，本輪接手時機械複驗）**：`25731c1` 只換了 `ie_list.html`，
  **沒有動任何一支測試**，於是「零回歸表」上記著 20 綠/0 紅的
  `test_c2c_new_model_first_art.py` 在 HEAD 上其實是紅的，**而帳上沒有人知道**。

## 它做什麼（以及刻意不做什麼）

**做**：輪詢畫面上有沒有 `#atlas-dlg`，有就把 `window.__dlgAnswer` 填進輸入框、
**真的 click `#atlas-dlg-ok`**——走的是**產品自己的按鈕與 handler**。

**刻意不做**：不 stub `AtlasDialog`、不直接 resolve 那個 Promise、不繞過 `validate`。
*理由*：那樣就變成「測試自己演一遍」，產品的接線壞掉時它照樣綠——
正是這次要根治的病（R6：綠燈不等於證據）。

★**它比舊寫法強**：舊的 `d.accept()` 連「對話框有沒有出現」都不知道；
  本器會把每次出現的**標題**記進 `window.__dlgSeen`，測試可以據此斷言
  「**真的有一個對話框出現過，而且是我以為的那一個**」。

★**同一個對話框只回應一次**（`d.__handled`）：否則 `validate` 擋下來時會變成無限點擊。
"""

AUTO_DLG_JS = r"""
window.__dlgAuto   = true;    // 關掉它就能手動驗「取消不留痕」那類斷言
window.__dlgAnswer = null;    // prompt 要填的值；null = 不填（沿用預設值）
window.__dlgSeen   = [];      // 每次出現過的對話框標題（給測試做前提斷言）
window.__dlgCancel = false;   // true = 改按【取消】而不是【確定】
window.__dlgTimer  = setInterval(function () {
  if (!window.__dlgAuto) return;
  var d = document.getElementById('atlas-dlg');
  if (!d || d.__handled) return;
  d.__handled = true;                       // ★一個框只回一次（validate 擋下時才不會無限點）
  var t = document.getElementById('atlas-dlg-title');
  var title = t ? t.textContent : '';
  window.__dlgSeen.push(title);
  // ★同時寫進 sessionStorage：init script 每次導頁都會重跑，`window.__dlgSeen` 因此歸零。
  //   而測試要問的是「這一段動線總共開過哪些框」，跨得過 goto 才答得出來。
  //   （本輪實得：只讀 window 的那版，manager 段四個框只數到最後一個。）
  try {
    var a = JSON.parse(sessionStorage.getItem('__dlgSeenAll') || '[]');
    a.push(title);
    sessionStorage.setItem('__dlgSeenAll', JSON.stringify(a));
  } catch (e) { /* 無 sessionStorage 時退回只用 window 那份 */ }
  var inp = document.getElementById('atlas-dlg-input');
  if (inp && window.__dlgAnswer !== null && window.__dlgAnswer !== undefined) {
    inp.value = String(window.__dlgAnswer);
  }
  var btn = document.getElementById(window.__dlgCancel ? 'atlas-dlg-cancel' : 'atlas-dlg-ok');
  if (btn) btn.click();                     // ★真的點產品自己的按鈕
}, 50);
"""


class Answer(dict):
    """相容既有測試的 `ans = {'v': None}` 寫法：**設值時同步推進頁面**。

    既有測試長這樣（原封不動就能用）：
        ans = Answer(pg)          # 唯一要改的一行（原本是 {'v': None}）
        ...
        ans['v'] = 'C2C-SHOE'     # 這一行照舊 —— 會自動同步到 window.__dlgAnswer
    """

    def __init__(self, pg, **kw):
        super().__init__(v=None, **kw)
        self._pg = pg
        self._push('v', None)

    def _push(self, k, val):
        if k != 'v':
            return
        # ★空字串／None 一律推 null ＝「本次不指定答案，沿用對話框自己的預設值」。
        #   推 '' 會把輸入框清成空的，而元件擋空值 → 框留在畫面上不關，
        #   後面每一個 click 都會被那層遮罩擋掉 —— 症狀是逾時，看起來像被測物壞了。
        #   （舊寫法 `d.accept('')` 沒有這個問題，因為原生 prompt 不擋空。）
        try:
            self._pg.evaluate('v => { window.__dlgAnswer = v; }',
                              None if val in (None, '') else val)
        except Exception:
            pass          # 頁面還沒 goto 時忽略；下一次設值會補上

    def __setitem__(self, k, val):
        super().__setitem__(k, val)
        self._push(k, val)


def install(target):
    """把回應器裝進 BrowserContext（建議）或單一 Page。

    裝在 context 上會**自動套用到之後開的每一個分頁**（多角色測試常開第二個 context）。
    """
    target.add_init_script(AUTO_DLG_JS)


def seen(pg):
    """回**這個分頁自開始以來**出現過的對話框標題清單（跨 goto 累積；前提斷言用）。"""
    return pg.evaluate(
        '() => { try { return JSON.parse(sessionStorage.getItem("__dlgSeenAll") || "[]"); }'
        '       catch (e) { return window.__dlgSeen || []; } }')


def reset(pg):
    pg.evaluate('() => { window.__dlgSeen = [];'
                '        try { sessionStorage.removeItem("__dlgSeenAll"); } catch (e) {} }')


def set_cancel(pg, on=True):
    """切成「一律按取消」——驗『取消不留痕』時用。"""
    pg.evaluate('v => { window.__dlgCancel = v; }', bool(on))


def set_auto(pg, on=True):
    """關掉自動回應，改由測試自己驅動 #atlas-dlg（做嚴格 DOM 斷言時用）。"""
    pg.evaluate('v => { window.__dlgAuto = v; }', bool(on))
